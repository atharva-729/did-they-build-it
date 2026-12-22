# The second test: 20 little-known announcements

`truth.json` was committed before the finder ran on any of them. The finder never reads it; `pipeline/mark.py` does.

- 10 in India, 10 elsewhere. Seven where little or nothing was built.
- Every true position comes from a source that states it: a clearance or permit document, or the company's name on OpenStreetMap.
- **A bias to know about:** we could only include sites whose position is documented somewhere, so this may be easier than a random pick.
- Dropped before the test: Maruti Kharkhoda (too famous), Adani Mundra PVC (three separate plots), Indosol (location uncertain), Salcomp (reused an old factory), Glo-Djigbe (a whole zone), AESC Douai (inside an existing plant), Anovion (weak status source).
- A hit is inside the site's box, or within 500 m of the point. Where a document gives only a point and an area, the circle of that area counts as the site.
