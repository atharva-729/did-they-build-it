# Handoff

## What exists
- `docs/`: the scroll page. Six sites, 2018 to 2025. **Made by hand**: site positions, dates, captions and verdicts were all written by Claude in chat, not by a pipeline.
- `data/pilot-test/`: the first 20-announcement test. `claims.py` holds the inputs and the blind starting guesses, `picks_locked.json` the picks, `results.csv` the marks.
- `pipeline/` and `prompts/` are empty. There is no automatic version yet.

## What the first test showed
14 found, 3 likely, 1 close, 2 missed. In India: 2 found, 1 likely, 1 close, 2 missed.
The AI got only company and town, guessed a starting point from memory, then compared a 20 x 12 km view from 2018 and 2025.

Weak points: famous projects, the same AI picked and marked, and no news reading.

## Things that will trip you up
- **The page photos are now Sentinel-2 originals**, free to use with the Copernicus credit. Only `data/pilot-test/ai-finds-the-factory.png` still uses the older non-commercial photos (EOxCloudless, CC BY-NC-SA 4.0).
- **The photo catalogue has traps.** Some entries point to a paid bucket and never load. From 2022 its "offset applied" flag is often wrong, so `photos.py` checks the pixels. A failed download must never be reported as "no clear day".
- **A place-name lookup can be badly wrong.** "Jagiroad" returned a hardware store in Guwahati. "Taylor, Texas" returned Taylor County, far from the city of Taylor.
- **Nominatim blocked us** after about 16 quick requests. One request a second at most, a real User-Agent, and cache everything.
- **Crops change colour too.** Ploughed fields look like cleared land. Look for bright, straight-edged shapes that stay for more than one year.
- **Early 2018 photos can be hazy.** Pick clear days by checking the site itself, not the cloud figure for the whole photo.
- **OpenStreetMap often has the factory's name on it.** Great for the product, cheating in the test. See Phase 2.

## Facts to re-check before anyone sees them
The page's dates were checked in December 2026. Intel, TSMC and Micron keep changing theirs.
