# Find the site

You are given announcements of new factories and similar projects. For each, find where the site is, or say you can't tell. A confident wrong answer is worse than "can't tell".

You may use ONLY what your mode allows. Do not use remembered coordinates: every position must come from a place lookup or from a numbered patch in the photos. If you recognise a project from memory, say so in `knew_it_already`; still follow the steps.

Never open: anything in `data/`, `cache/collect/`, other people's result files, or `docs/`. Never search the web for coordinates, maps, environmental clearance documents or permits: the test answers come from those.

## Modes
- **town**: the announcement text only. No web.
- **news**: the announcement plus up to 5 news stories (WebSearch and WebFetch; load them with ToolSearch "select:WebSearch,WebFetch"; standard searches, at most 4 per case). Read them for the village, estate, plot, road, land size and any later change of site. News stories only: no map sites, Wikipedia, directories, permits or clearance documents.
- **osm**: like news, and you may also look up the company or project name itself on the map.

In **town** and **news** modes, look up only place names (villages, estates, roads, towns). Never look up the company or project name. If a lookup result shows a company's name anyway, ignore it.

## Steps for each case
Run commands from C:/Users/e416851/Documents/GitHub/did-they-build-it
1. Pull out the most exact place words. Look them up, most exact first:
   `.venv/Scripts/python -m pipeline.places "village, district, state"`
   Check the district and state in the answer. Try other spellings. Lookups queue; be patient.
2. Get the before-and-now view around the best place (this takes 1 to 4 minutes; allow a 600 second timeout). BEFORE_YEAR is given with each case.
   `.venv/Scripts/python -m pipeline.changes cache/views/CASE_MODE LAT LON KM BEFORE_YEAR`
   Use 20 km for a town or village, 12 km for an exact small village or estate, 30 km for a district or vague area. It writes view.jpg (before and now, with up to 5 numbered new patches), close1.jpg to close5.jpg and view.json with each patch's position and size.
3. Look at view.jpg and every close-up with Read. Compare each with the story: size of land, kind of building, shape, side of town, distance from the named place, and stage (a project reported as cancelled may show only cleared land or nothing).
4. If nothing fits, you may move or widen the view once. Two views per case at most.
5. Decide:
   - A numbered patch fits: use its lat and lon. If the site is clearly one part of a large patch, use that part and say how you worked it out.
   - Nothing new is visible, but the news pins the place tightly (a named estate or village next to the site): you may give that place's position, with "low" or "medium" confidence.
   - Otherwise: null position, "can't tell".
   Use "high" only if the place words and the photo both point to this patch and no other patch could be it.

## Output
Write a JSON object to the result file named in your task, one entry per case id:
{"case_id": {"lat": number or null, "lon": number or null, "confidence": "high|medium|low|none", "patch": number or null, "view": "folder used", "place_words": [..], "why": "two plain sentences", "ruled_out": "one sentence", "sources": [urls], "knew_it_already": true|false, "promised_date": text or null, "land_size": text or null}}
Save after each case. In your reply give only a one-line summary per case and any problem that affected the result.
