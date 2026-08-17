"""
Build a candidate list of CABA kioscos/despensas via Outscraper's Google Maps
Business Search, tiled by barrio (a single city-wide query caps around ~60
results, so this searches each barrio separately).

Usage:
    python 01_search_kioscos.py                          # all 48 barrios
    python 01_search_kioscos.py --barrios "Recoleta,Almagro"   # pilot run
"""
import argparse
import csv
import os
import time

from dotenv import load_dotenv
from outscraper import OutscraperClient

from barrios_caba import BARRIOS_CABA

CATEGORIES = ["kiosco", "maxikiosco", "quiosco", "despensa"]
RESULTS_PER_QUERY = 40  # near Maps' practical cap per single-area query
OUT_PATH = "runs/kioscos.csv"
FIELDNAMES = [
    "place_id", "name", "full_address", "latitude", "longitude",
    "phone", "rating", "reviews_count", "category", "barrio", "google_maps_url",
]


def first(d, *keys, default=""):
    for k in keys:
        if d.get(k) not in (None, ""):
            return d[k]
    return default


def load_seen(path):
    if not os.path.exists(path):
        return {}
    with open(path, newline="", encoding="utf-8") as f:
        return {row["place_id"]: row for row in csv.DictReader(f) if row.get("place_id")}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--barrios", help="Comma-separated subset of barrios (default: all 48)")
    args = parser.parse_args()

    barrios = [b.strip() for b in args.barrios.split(",")] if args.barrios else BARRIOS_CABA

    load_dotenv()
    api_key = os.environ.get("OUTSCRAPER_API_KEY")
    if not api_key:
        raise SystemExit("Set OUTSCRAPER_API_KEY in .env first (see .env.example).")
    client = OutscraperClient(api_key=api_key)

    os.makedirs("runs", exist_ok=True)
    seen = load_seen(OUT_PATH)
    write_header = not os.path.exists(OUT_PATH)

    with open(OUT_PATH, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        if write_header:
            writer.writeheader()

        for barrio in barrios:
            for category in CATEGORIES:
                query = f"{category}, {barrio}, CABA, Argentina"
                print(f"searching: {query}")
                try:
                    results = client.google_maps_search(
                        query, limit=RESULTS_PER_QUERY, language="es", region="AR"
                    )
                except Exception as e:
                    print(f"  FAILED ({e}) — skipping, rerun later to retry")
                    continue

                # google_maps_search returns a list of result-lists, one per input query
                places = results[0] if results else []
                new_count = 0
                for p in places:
                    place_id = first(p, "place_id", "google_id")
                    if not place_id or place_id in seen:
                        continue
                    row = {
                        "place_id": place_id,
                        "name": first(p, "name"),
                        "full_address": first(p, "full_address", "address"),
                        "latitude": first(p, "latitude"),
                        "longitude": first(p, "longitude"),
                        "phone": first(p, "phone"),
                        "rating": first(p, "rating"),
                        "reviews_count": first(p, "reviews", "reviews_count"),
                        "category": category,
                        "barrio": barrio,
                        "google_maps_url": f"https://www.google.com/maps/place/?q=place_id:{place_id}",
                    }
                    writer.writerow(row)
                    seen[place_id] = row
                    new_count += 1
                f.flush()
                print(f"  +{new_count} new (of {len(places)} returned)")
                time.sleep(1)  # be polite to the API

    print(f"\nDone. {len(seen)} unique candidate places in {OUT_PATH}")


if __name__ == "__main__":
    main()
