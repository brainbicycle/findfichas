# Archived: Google review mining (Track 2)

**Abandoned 2026-08-15.** Superseded by Lavaya's official vendor list
(`../../COMERCIOS.csv`, ~220 locations), obtained by just asking them
directly per `../../outreach_message.md` (Track 1) — turned out to work,
same as forum reports suggested it might.

## Why this track was abandoned, not just "done"

This pipeline used Outscraper to pull full Google review histories per
kiosco and keyword-match for "lavaya"/"ficha" mentions, because Google's
own Places API only exposes 5 "most relevant" reviews per place with no
text search.

A pilot run on 3 barrios (Recoleta, San Nicolás, Almagro) cost ~$60. That
was priced per-review across full review histories, not per-place, so cost
scaled with how chatty each kiosco's reviewers were, not with how many
candidate kioscos existed. Extrapolating to all 48 CABA barrios (several
thousand candidate kioscos) put the full run at ~$400 — real money for a
hobby project whose entire purpose is finding places to buy laundry tokens.

The expense is structural, not a pricing quirk of Outscraper specifically:
Google Maps reviews are JS-rendered with infinite scroll (no static HTML
to parse), and Google actively blocks bots at volume (rate limits,
fingerprinting, CAPTCHAs), so any provider doing this at scale is paying
for residential proxy rotation + CAPTCHA solving and passing that cost
through per result.

## Disposition

Kept here for reference in case Track 1's list goes stale (per its known
caveat about listing closed kioscos) and mining reviews again looks
worthwhile for a *small*, targeted set of addresses rather than a full
city-wide sweep — that's a much cheaper, lower-risk shape for this
approach than what was attempted here.

Contents: `01_search_kioscos.py`, `02_scrape_reviews.py`, `barrios_caba.py`,
`requirements.txt` (outscraper, python-dotenv), `.env` / `.env.example`,
and `runs/` (the pilot's actual output — `kioscos.csv`, `lavaya_matches.csv`,
`reviews_checkpoint.txt`).
