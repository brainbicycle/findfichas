# findfichas — searchable map of where LavaYa fichas are sold

LavaYa (laundromat chain) sells fichas/tokens for its machines through a
network of kioscos rather than publishing a vendor list. Neither Google Maps
search nor a general web search surfaces these locations.

**Live map:** https://brainbicycle.github.io/findfichas/

## How the data got here

Asked LavaYa directly (`outreach_message.md`), and they sent over their
internal vendor list — `COMERCIOS.csv`, 219 locations across Buenos Aires
(address + neighborhood, no coordinates). Known caveat from forum reports:
this kind of list can go stale (closed kioscos still listed), so treat it as
strong-but-unverified, not ground truth.

`geocode_comercios.py` batch-geocodes that list via Nominatim (OpenStreetMap,
free) into `docs/comercios.json`, which the frontend loads directly. A
handful of addresses Nominatim couldn't confidently place (business names
with no street address, intersections, a couple of unmapped streets) are
filled in manually via `geocode_overrides.json` - see comments in the script
for the format.

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python geocode_comercios.py
```

## Running the map locally

```bash
cd docs && python3 -m http.server 8765
```

Then open http://localhost:8765.

## Archive

`archive/google-reviews-scraping/` — an earlier approach that mined Google
Maps reviews for kiosco mentions of "lavaya"/"ficha", abandoned once the
official list above made it unnecessary. See the NOTE.md in there for why
it was also expensive enough ($60 for a 3-barrio pilot, ~$400 projected
full run) that killing it was the right call independent of the official
list — it's a hobby project, not something worth spending real money on.
