"""Mark the finder's picks against the locked answers.  python -m pipeline.mark

A hit is inside the true site's box, or within 500 m of the true point (further only
when a document gives a bigger site area and no outline). "Can't tell" is never a hit and never a
confident wrong answer. The finder must not read truth.json; this script is the only thing that does.
"""
import json
import math

from .common import ROOT

D = ROOT / "data" / "test2"
MODES = {"town": "Town only", "news": "With news", "osm": "News + map names"}


def load(name):
    f = D / name
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else None


def km(a, b, c, d):
    return math.hypot((c - a) * 111.2, (d - b) * 111.3 * math.cos(math.radians(a)))


def mark(pick, truth):
    if not pick or pick.get("lat") is None:
        return "can't tell", None
    far = km(truth["lat"], truth["lon"], pick["lat"], pick["lon"])
    s, n, w, e = truth.get("site_box") or (1, 0, 1, 0)
    hit = far <= truth.get("radius_km", .5) or (s <= pick["lat"] <= n and w <= pick["lon"] <= e)
    return ("hit" if hit else "wrong, sure" if pick.get("confidence") == "high" else "wrong, unsure"), round(far, 1)


def verdict(hits, india, sure_wrong):
    if hits >= 14 and india >= 6 and sure_wrong <= 2:
        return "Go"
    return "Stop" if hits < 10 else "One round of fixes, then a new set of 10"


def main():
    cases, truth = load("cases.json"), load("truth.json")
    out = {"rows": [], "scores": {}}
    marks = {}
    for m in MODES:
        picks = load(f"picks_{m}.json")
        if picks is None:
            continue
        got = {c["id"]: mark(picks.get(c["id"]), truth[c["id"]]) for c in cases}
        marks[m] = got
        n = lambda want, only=None: sum(got[c["id"]][0] == want for c in cases if only in (None, c["country"]))
        out["scores"][m] = {"hits": n("hit"), "of": len(cases), "india": n("hit", "India"),
                            "india_of": sum(c["country"] == "India" for c in cases), "sure_wrong": n("wrong, sure"),
                            "unsure_wrong": n("wrong, unsure"), "cant_tell": n("can't tell")}
    for c in cases:
        out["rows"].append({"id": c["id"], "country": c["country"], "outcome": truth[c["id"]]["outcome"],
                            **{m: {"mark": g[c["id"]][0], "km": g[c["id"]][1]} for m, g in marks.items()}})
        print(f"{c['id'][:30]:31}{c['country'][:12]:13}{truth[c['id']]['outcome']:13}" + "".join(
            f"{g[c['id']][0]:14}{'' if g[c['id']][1] is None else g[c['id']][1]:<8}" for g in marks.values()))
    for m, s in out["scores"].items():
        print(f"{MODES[m]:18} {s}")
    if "news" in out["scores"]:
        s = out["scores"]["news"]
        out["decision"] = verdict(s["hits"], s["india"], s["sure_wrong"])
        print("Decision (with news):", out["decision"])
    (D / "marks.json").write_text(json.dumps(out, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
