"""
Pull review history for each candidate place from runs/kioscos.csv and keep
only reviews that plausibly mention LavaYa fichas.

This is the expensive step (Outscraper bills per review fetched), so it:
  - checkpoints processed place_ids to runs/reviews_checkpoint.txt so a
    rerun after a crash/interrupt doesn't re-fetch (and re-bill) places
    already done
  - defaults reviews-limit to 0 (Outscraper's "all reviews" value) since a
    positive-control test turned up a real hit from 2023 — capping at
    e.g. 100 recent reviews would risk missing exactly this kind of mention
    at scale

Matching is intentionally two-tiered because "ficha" alone is too generic
(SUBE top-ups, arcade tokens, etc. all use the word) — see match_type in
the output:
  - "lavaya": text contains "lavaya" / "lava ya" / "lava-ya" directly
  - "ficha+laundry": text contains "ficha(s)" AND a laundry-related stem.
    Real examples that only match this tier, not the "lavaya" one:
    "fichas for the laundry" and "fichas ... para lavar ropa" — genuine
    mentions rarely name the brand, so this tier is doing most of the work.

Usage:
    python 02_scrape_reviews.py
    python 02_scrape_reviews.py --reviews-limit 300
"""
import argparse
import csv
import os
import re
import unicodedata

from dotenv import load_dotenv
from outscraper import OutscraperClient

KIOSCOS_PATH = "runs/kioscos.csv"
OUT_PATH = "runs/lavaya_matches.csv"
CHECKPOINT_PATH = "runs/reviews_checkpoint.txt"
BATCH_SIZE = 20
OUT_FIELDNAMES = [
    "name", "full_address", "google_maps_url", "match_type",
    "review_text", "review_rating", "review_date", "review_link",
]

# substrings, not whole words, so "lavar ropa" / "lavado" / "lavarropa" /
# "lavandería" and English "laundry"/"washing" are all covered
LAUNDRY_STEMS = ["lava", "laundr", "wash"]


def normalize(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode("ascii")
    return s.lower()


def match_type(text):
    t = normalize(text)
    if re.search(r"lava\s*-?\s*ya", t):
        return "lavaya"
    if "ficha" in t and any(w in t for w in LAUNDRY_STEMS):
        return "ficha+laundry"
    return None


def find_review_text(review_dict):
    """Outscraper's exact key name for review text has shifted across API
    versions, so scan all string values rather than hardcode one key."""
    for k, v in review_dict.items():
        if isinstance(v, str) and match_type(v):
            return v
    return None


def first(d, *keys, default=""):
    for k in keys:
        if d.get(k) not in (None, ""):
            return d[k]
    return default


def load_checkpoint():
    if not os.path.exists(CHECKPOINT_PATH):
        return set()
    with open(CHECKPOINT_PATH, encoding="utf-8") as f:
        return {line.strip() for line in f if line.strip()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--reviews-limit", type=int, default=0, help="0 = all reviews")
    parser.add_argument("--batch-size", type=int, default=BATCH_SIZE)
    args = parser.parse_args()

    load_dotenv()
    api_key = os.environ.get("OUTSCRAPER_API_KEY")
    if not api_key:
        raise SystemExit("Set OUTSCRAPER_API_KEY in .env first (see .env.example).")
    client = OutscraperClient(api_key=api_key)

    if not os.path.exists(KIOSCOS_PATH):
        raise SystemExit(f"{KIOSCOS_PATH} not found — run 01_search_kioscos.py first.")
    with open(KIOSCOS_PATH, newline="", encoding="utf-8") as f:
        kioscos = {row["place_id"]: row for row in csv.DictReader(f) if row.get("place_id")}

    done = load_checkpoint()
    todo = [pid for pid in kioscos if pid not in done]
    print(f"{len(kioscos)} candidate places, {len(done)} already processed, {len(todo)} to go")

    os.makedirs("runs", exist_ok=True)
    write_header = not os.path.exists(OUT_PATH)
    out_f = open(OUT_PATH, "a", newline="", encoding="utf-8")
    writer = csv.DictWriter(out_f, fieldnames=OUT_FIELDNAMES)
    if write_header:
        writer.writeheader()
    checkpoint_f = open(CHECKPOINT_PATH, "a", encoding="utf-8")

    for i in range(0, len(todo), args.batch_size):
        batch = todo[i : i + args.batch_size]
        print(f"batch {i // args.batch_size + 1}: {len(batch)} places")
        try:
            results = client.google_maps_reviews(
                batch, reviews_limit=args.reviews_limit, language="es", sort="newest"
            )
        except Exception as e:
            print(f"  FAILED ({e}) — leaving this batch un-checkpointed, rerun to retry")
            continue

        for place_result in results:
            place_id = first(place_result, "place_id", "google_id")
            kiosco = kioscos.get(place_id, {})
            reviews = place_result.get("reviews_data") or place_result.get("reviews") or []
            hits = 0
            for review in reviews:
                if not isinstance(review, dict):
                    continue
                text = find_review_text(review)
                if not text:
                    continue
                writer.writerow({
                    "name": kiosco.get("name") or first(place_result, "name"),
                    "full_address": kiosco.get("full_address") or first(place_result, "full_address"),
                    "google_maps_url": kiosco.get("google_maps_url", ""),
                    "match_type": match_type(text),
                    "review_text": text,
                    "review_rating": first(review, "review_rating", "rating"),
                    "review_date": first(review, "review_datetime_utc", "review_date", "date"),
                    "review_link": first(review, "review_link", "link"),
                })
                hits += 1
            if hits:
                print(f"  {kiosco.get('name', place_id)}: {hits} matching review(s)")
            if place_id:
                checkpoint_f.write(place_id + "\n")
        out_f.flush()
        checkpoint_f.flush()

    out_f.close()
    checkpoint_f.close()
    print(f"\nDone. Matches written to {OUT_PATH}")


if __name__ == "__main__":
    main()
