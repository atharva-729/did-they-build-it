# Did they build it?

**Paste in an announcement. It finds the site, looks at satellite photos from each year, and says what's really there.**

"X will build a factory in Y by 2027" gets a headline. Nobody goes back to check. This does.

| In | Out |
|---|---|
| A news link, or one line of text | The plot on a map, a photo for each year, a verdict, and the sources |

**Verdicts:** built, being built, late, nothing visible yet, can't tell. Never "fake".

**Who it's for:** anyone with money riding on the answer, such as banks, investors, suppliers, and governments that gave tax breaks. The scroll page is the shop window. The product is running this on a client's own list of sites.

**Is it new?** Not the concept. SpaceKnow, Planet and Satellize sell satellite checks on sites. What we haven't seen, after a quick search, is something that starts from any plain announcement and finds the site itself. Say it that way.

## Where it stands

- `docs/index.html`: the scroll page, six sites, made by hand. Open it in a browser.
- First test: from only a company and a town, AI found **14 of 20** plots. India was weak: 2 of 6. These were famous sites the AI already roughly knew, so it isn't a fair score yet. See `HANDOFF.md`, and `BRIEF.md` for who this is for.

---

# The plan

For Claude Code: read `CLAUDE.md` and `HANDOFF.md`. Work **one phase at a time**. At each **CHECKPOINT**, stop, show what it asks for, and wait for a go-ahead.

**Do**
- Keep "can't tell" as a real answer everywhere. A confident wrong plot is worse than no plot.
- Save the photo, the source link and the reason behind every verdict.
- Cache every download and every model call on disk.
- Take model names from `.env`. Models run through whichever API `LLM_API_BASE` points to.
- Log what each run costs.

**Don't**
- Don't ask Atharva to mark places on a map or label photos.
- Don't use Google Maps or Google Earth pictures. Linking to them is fine.
- Don't claim a factory is running because there's a roof. Photos show roofs, roads and bare ground.
- Don't add a database, a login or an agent framework. Python scripts, JSON files and static pages are enough.
- Don't move to the next phase because the last one "nearly" passed.

## Phase 0: Set up

1. Create the repo, a Python environment and `.env.example`. Push, turn on Pages for `/docs`, and check the page on a phone.
2. Test the models: one text call and one call with two photos.
3. Find a way to search the news. Try a model's built-in web search first, then the free GDELT DOC API. If neither works, the tool takes news links that a person pastes in.

**CHECKPOINT 0.** Show the live page, one working photo call with its cost, and which news route works.

## Phase 1: Photos you're allowed to use

The current photos are non-commercial. Replace them with ESA's Sentinel-2 originals, which are free to use with credit.

1. Search `https://earth-search.aws.element84.com/v1`, collection `sentinel-2-l2a`. No key needed. Use the `visual` file for the picture and `scl` to spot clouds.
2. Read only the small window you need, with `rasterio`. Don't download whole scenes, they're huge.
3. For each year, choose 3 to 5 clear days in the same season and blend them (median).
4. Write `pipeline/photos.py`: latitude, longitude, width in km and years in, one picture per year out.
5. Rebuild the six sites and compare with the current page.
6. Change the credit line to "Contains modified Copernicus Sentinel data [years]".

**CHECKPOINT 1.** Show old and new photos side by side for Foxconn Wisconsin, Jewar and Abilene. If the new ones look worse, fix that before going on.

## Phase 2: Can it find the plot? (go or no-go)

This decides whether there's a project. The first test used famous names. This one shouldn't.

**Make the test**
1. Collect 20 announcements from 2019 to 2024 that most people haven't heard of. **10 in India.** At least 5 where little or nothing was built. Save the text and the link of each.
2. For each, find the true position from a source that states it: an environmental clearance document with coordinates, an official plot map, or a company name on OpenStreetMap. No such source, no place in the test.
3. Save the answers in `data/test2/truth.json` and commit them **before** the finder runs. The finder must never read that file.

**Build the finder** (`pipeline/find.py`)
1. Read the announcement and up to 5 news stories. Pull out the village, estate, plot, road, size and promised date.
2. Look up the most exact place name. Ask for several results and check that the district and state match.
3. Fetch a 20 km view from before the announcement and from now. Zoom out if the place is vague.
4. List the 5 biggest new things in the view. A vision model compares each with the story, then picks one or says "can't tell".

**Mark it** with a script: a hit is inside the site, or within 500 m of the true point. Run it three ways: town only, with news, and with news plus OpenStreetMap names. The middle one is the score that counts.

| Result, with news | What to do |
|---|---|
| 14+ of 20, 6+ of 10 in India, at most 2 confident wrong answers | Go |
| 10 to 13, or India under 6 | One round of fixes, then a **new** set of 10 to confirm |
| Under 10 | Stop. Write up what was learned |

**CHECKPOINT 2.** Show the table for all 20, the three scores, and every wrong answer with its photos. Say go or stop.

## Phase 3: Can it read the photos?

1. For each year, a vision model picks one stage: untouched, cleared, being built, or roofs on. It sees the photo and the outline, not the company or the dates.
2. Turn the stages into a verdict with plain rules in code, using the promised date from the news. The model doesn't choose the verdict.
3. Test on the 6 page sites plus the sites from Phase 2. Compare with reported dates for groundbreaking and opening. Allow one year either way, because one photo stands for a whole year.

**CHECKPOINT 3.** Show how often the stage was right, and the worst mistakes. Aim for 80%. Below that, use fewer stages before trying a bigger model.

## Phase 4: One command, one report

`python -m pipeline.check "Foxconn to build a phone factory in Devanahalli"`

It writes a folder with the photos, the verdict, the reasons, the sources and how sure it is. Every date links to where it came from.

**CHECKPOINT 4.** Run it live on 3 announcements Atharva picks on the spot. Show the time and cost of each.

## Phase 5: The page, made by the machine

1. Make `docs/` from the Phase 4 output. Same scroll, no hand-written captions.
2. Add 10 to 15 sites, at least half in India. Keep a few that failed or can't be told.
3. Add a short "how it works, and when it's wrong" section with the real scores.

**CHECKPOINT 5.** Show the page on a phone and a laptop. Then show it to someone who hasn't seen it.

## Phase 6: The client version

1. A CSV of announcements in, a table out: site, promised, what's there now, last change, link to the photos. Sort by "needs a look".
2. Run it on 50 public announcements from one industry.
3. Price it: cost and minutes per site.

**CHECKPOINT 6.** Show the table, the cost per site, and the 5 rows a client would ask about first.

## Later, only if someone asks
- Re-check every month and flag what changed.
- Sharper paid photos for the "can't tell" pile.
- Radar photos for places that are always cloudy.
