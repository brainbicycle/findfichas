"""Geocode COMERCIOS.csv addresses via Nominatim (OpenStreetMap), free/no key.

Respects Nominatim's usage policy: 1 request/sec, identifying User-Agent.
https://operations.osmfoundation.org/policies/nominatim/

Writes docs/comercios.json. Rows Nominatim can't confidently place are kept
in the output with lat/lng: null and needs_review: true for manual fixing.
"""
import csv
import json
import re
import sys
import time

import requests

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
USER_AGENT = "lavaya-ficha-map/0.1 (hobby project, contact: brian.beckerle@gmail.com)"
INPUT_CSV = "COMERCIOS.csv"
OUTPUT_JSON = "docs/comercios.json"
OVERRIDES_JSON = "geocode_overrides.json"

# Trailing notes like "(Pto de Diarios)" / "(puesto de diarios)" describe the
# business (it's a newsstand), not the address - pure noise for geocoding.
PARENTHETICAL_RE = re.compile(r"\s*\([^)]*\)")
# Unit/suite suffixes like "- local 1" that Nominatim doesn't expect.
UNIT_SUFFIX_RE = re.compile(r"\s*-\s*local\s*\d+", re.IGNORECASE)

# Abbreviations Nominatim doesn't reliably expand itself. Matched at the
# start of the (already parenthetical-stripped) address.
ABBREV_EXPANSIONS = [
    (re.compile(r"^Bdo\.?\b", re.IGNORECASE), "Bernardo"),
    (re.compile(r"^Pte\.?\b", re.IGNORECASE), "Presidente"),
]


def clean_address(address: str) -> str:
    cleaned = PARENTHETICAL_RE.sub("", address)
    cleaned = UNIT_SUFFIX_RE.sub("", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def expand_abbrev(address: str) -> str:
    for pattern, repl in ABBREV_EXPANSIONS:
        if pattern.match(address):
            return pattern.sub(repl, address, count=1)
    return address


def query_variants(address: str, barrio: str) -> list[str]:
    """Query strings to try in order: as-given, then progressively cleaned
    up (parentheticals/unit suffixes stripped, abbreviations expanded).
    Barrio is always kept in the query - dropping it to retry city-wide
    was tried and reverted: without it to disambiguate, a plain address
    can match a same-named street in a totally different partido (e.g.
    "Delia 914" sought in San Miguel matched a street in Florencio Varela,
    ~40km away). Better to under-match and flag for manual review than
    silently place a pin in the wrong place."""
    cleaned = clean_address(address)
    expanded = expand_abbrev(cleaned)

    addresses = list(dict.fromkeys([address, cleaned, expanded]))  # dedupe, keep order
    locality = f"{barrio}, Buenos Aires, Argentina"

    variants = []
    for addr in addresses:
        q = f"{addr}, {locality}"
        if q not in variants:
            variants.append(q)
    return variants


# left,top,right,bottom - generously covers every barrio/partido in the CSV
# (CABA + Greater Buenos Aires out to Zarate/Campana in the north, Lomas/
# Banfield/Temperley in the south, Pilar/Ituzaingo in the west). Strictly
# enforced (bounded=1) so a same-named street/business elsewhere in
# Argentina can never be silently mismatched - e.g. without this, "Irish
# Town" (Nordelta) matched an unrelated Irish pub in Neuquen, ~1000km away.
BUENOS_AIRES_BBOX = "-59.3,-33.8,-57.9,-35.4"


def geocode(query: str) -> dict | None:
    params = {
        "q": query,
        "format": "jsonv2",
        "limit": 1,
        "countrycodes": "ar",
        "viewbox": BUENOS_AIRES_BBOX,
        "bounded": 1,
    }
    resp = requests.get(
        NOMINATIM_URL,
        params=params,
        headers={"User-Agent": USER_AGENT},
        timeout=10,
    )
    resp.raise_for_status()
    results = resp.json()
    if not results:
        return None
    return results[0]


def load_overrides() -> dict:
    try:
        with open(OVERRIDES_JSON, encoding="utf-8") as f:
            return {(o["address"], o["barrio"]): o for o in json.load(f)}
    except FileNotFoundError:
        return {}


def main():
    with open(INPUT_CSV, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        rows = [r for r in reader if r.get("COMERCIO", "").strip()]

    overrides = load_overrides()

    out = []
    total = len(rows)
    still_unresolved = []
    for i, row in enumerate(rows, 1):
        address = row["COMERCIO"].strip()
        barrio = row["LOCALIDAD"].strip()

        entry = {
            "address": address,
            "barrio": barrio,
            "lat": None,
            "lng": None,
            "display_name": None,
            "needs_review": True,
            "precision": None,
        }

        override = overrides.get((address, barrio))
        if override:
            print(f"[{i}/{total}] {address}, {barrio}  (manual override)", file=sys.stderr)
            entry["lat"] = override["lat"]
            entry["lng"] = override["lng"]
            entry["display_name"] = override.get("note", "manually placed")
            entry["needs_review"] = False
            entry["precision"] = "manual"
            out.append(entry)
            continue

        print(f"[{i}/{total}] {address}, {barrio}", file=sys.stderr)

        result = None
        for query in query_variants(address, barrio):
            try:
                result = geocode(query)
            except requests.RequestException as e:
                print(f"  ERROR: {e}", file=sys.stderr)
                result = None
            time.sleep(1.1)  # stay under Nominatim's 1 req/sec limit
            if result:
                print(f"  matched via: {query}", file=sys.stderr)
                break

        if result:
            entry["lat"] = float(result["lat"])
            entry["lng"] = float(result["lon"])
            entry["display_name"] = result.get("display_name")
            # place_rank ~30 = exact house/POI match. ~26-27 = matched the
            # street but not the house number (pin lands somewhere on the
            # street, not the exact address). Lower = matched a bigger area
            # (barrio/city) meaning the address itself didn't resolve at
            # all - needs a human look, pin location is unreliable.
            place_rank = result.get("place_rank", 0)
            entry["needs_review"] = place_rank < 26
            entry["precision"] = "house" if place_rank >= 28 else "street" if place_rank >= 26 else "area"
        else:
            print("  NO MATCH (all variants exhausted)", file=sys.stderr)
            still_unresolved.append(f"{address}, {barrio}")

        out.append(entry)

    with open(OUTPUT_JSON, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)

    flagged = sum(1 for e in out if e["needs_review"] or e["lat"] is None)
    print(f"\nWrote {len(out)} entries to {OUTPUT_JSON}", file=sys.stderr)
    print(f"{flagged} flagged for manual review (needs_review=true or lat=null)", file=sys.stderr)
    if still_unresolved:
        print(f"\n{len(still_unresolved)} still unresolved after all query variants "
              f"(add to {OVERRIDES_JSON} to fix manually):", file=sys.stderr)
        for a in still_unresolved:
            print(f"  - {a}", file=sys.stderr)


if __name__ == "__main__":
    main()
