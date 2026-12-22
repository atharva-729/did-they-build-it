# Name the stage in each photo

Each file is one satellite photo of the same place in a different year, 10 metres per pixel, with a white outline around the site. Judge only the area inside the outline, and only from what you can see. Do not guess the place or the project, search, or open anything else. If you recognise the place, say so, but still judge only the photo.

For each year pick exactly one:
- **untouched**: fields, forest, desert or the buildings that were always there; no new earthwork.
- **cleared**: soil stripped, levelled, trenched or fenced plots, new site roads; no new large structures.
- **being built**: some new structures, but large parts still open ground or unfinished.
- **roofs on**: one or more large finished-looking buildings (or, for an airport, a finished runway and terminal) fill most of what was cleared.
- **can't tell**: haze, blur, or the change could just as well be farming or something else.

Ploughed fields look like cleared ground: look for straight-edged bare shapes that stay for more than one year. Look at the years in order before you answer.

Give JSON per site: {"site": {"stages": {"2018": "...", ...}, "why": "one plain sentence", "recognised": name or null}}
