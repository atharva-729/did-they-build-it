"""List the biggest new built-looking patches in a wide view.

python -m pipeline.changes OUT_DIR LAT LON KM BEFORE_YEAR

Farmland turns green at some point in a year, even if it is bare when a photo is taken. Buildings, roads and cleared
sites never do. So a patch counts as new when it was green (or plain dark ground) before, and is not green at any
time in BOTH of the last two years. Writes view.jpg (before and now, numbered) and one before/now close-up each.
"""
import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from rasterio.enums import Resampling
from rasterio.warp import transform
from scipy import ndimage as nd

from .common import CACHE, digest
from .photos import BAD, covers, fetch, grid, offset, scenes, tone, year_photo

NOW = (2025, 2026)
RES = 20  # metres per pixel in the wide view


def year_layers(lat, lon, km, year, buckets=6):
    """(highest greenness in the year, typical brightness), from the clearest scene in each two-month slot."""
    saved = CACHE / "layers" / f"{digest([lat, lon, km, year])}.npz"
    if saved.exists():
        z = np.load(saved)
        return z["green"], z["bright"]
    g = grid(lat, lon, km, round(km * 1000 / RES), 1)
    picks = []
    for b in range(buckets):
        s = scenes(lat, lon, year, (b * 2 + 1, b * 2 + 2))
        s = [x for x in s if x["cloud"] < 50]
        picks += sorted(s, key=lambda x: (not covers(x["outline"], g), x["cloud"]))[:1]
    if not picks:
        raise RuntimeError(f"no usable scenes in {year}")
    with ThreadPoolExecutor(6) as pool:
        got = list(pool.map(lambda s: [fetch(s["scl"], g, Resampling.nearest)] +
                            [fetch(u, g, Resampling.average) for u in (s["bands"][0], s["nir"])], picks))
        shifts = list(pool.map(lambda s: offset(s, g), picks))
    ndvi, bright = [], []
    for shift, (scl, red, nir) in zip(shifts, got):
        bad = np.isin(scl, BAD) | (red == 0)
        red, nir = [np.where(bad, np.nan, (a.astype("float32") + shift) / 10000) for a in (red, nir)]
        ndvi.append((nir - red) / np.maximum(nir + red, .02))
        bright.append(red)
    with np.errstate(all="ignore"):
        green, light = np.nanmax(ndvi, axis=0), np.nanmedian(bright, axis=0)
    saved.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(saved, green=green.astype("float32"), bright=light.astype("float32"))
    return green, light


def candidates(lat, lon, km, before, top=5, min_ha=4):
    with ThreadPoolExecutor(3) as pool:
        (g0, b0), (g1, b1), (g2, b2) = pool.map(lambda y: year_layers(lat, lon, km, y), (before, *NOW))
    lost = np.nan_to_num(g0 - np.maximum(g1, g2))
    lighter = np.nan_to_num(np.minimum(b1, b2) - b0)
    bare_now = np.nan_to_num(np.maximum(g1, g2), nan=1) < .5
    score = np.clip(lost, 0, .6) + 1.5 * np.clip(lighter, 0, .3)
    score = nd.gaussian_filter(np.where(bare_now, score, 0), 1)
    mask = nd.binary_opening(score > .2, iterations=1)  # drops roads and specks
    joined = nd.binary_closing(np.pad(mask, 6), iterations=5)[6:-6, 6:-6]  # one site, several buildings
    labels, n = nd.label(joined)
    out = []
    for i, box in enumerate(nd.find_objects(labels), 1):
        inside = (labels[box] == i) & mask[box]
        ha = inside.sum() * RES ** 2 / 1e4
        if ha >= min_ha:
            fill = inside.sum() / inside.size  # compact sites beat scattered sprawl
            cy, cx = nd.center_of_mass(inside)
            out.append({"ha": round(float(ha), 1), "rank": float((score[box] * inside).sum() * (.3 + fill)),
                        "px": [box[1].start, box[0].start, box[1].stop, box[0].stop],
                        "cx": box[1].start + cx, "cy": box[0].start + cy})
    out.sort(key=lambda c: -c["rank"])
    g = grid(lat, lon, km, round(km * 1000 / RES), 1)
    for k, c in enumerate(out[:top], 1):
        x, y = g["transform"] * (c.pop("cx"), c.pop("cy"))
        (lo,), (la,) = transform(g["crs"], "EPSG:4326", [x], [y])
        x0, y0, x1, y1 = c["px"]
        c.update(n=k, lat=round(la, 5), lon=round(lo, 5), size_km=[round((x1 - x0) * RES / 1000, 2),
                 round((y1 - y0) * RES / 1000, 2)], km_from_centre=round(float(np.hypot(x, y)) / 1000, 1))
        c.pop("rank")
    return out[:top]


def _font(n):
    try:
        return ImageFont.truetype("arialbd.ttf", n)
    except OSError:
        return ImageFont.load_default(n)


def _pair(a, b, labels):
    w, h = a.size
    im = Image.new("RGB", (w * 2 + 8, h + 34), "#111")
    im.paste(a, (0, 34)), im.paste(b, (w + 8, 34))
    d = ImageDraw.Draw(im)
    d.text((8, 5), labels[0], fill="white", font=_font(22)), d.text((w + 16, 5), labels[1], fill="white", font=_font(22))
    return im


def picture(lat, lon, km, year, px, aspect=1, days=2):
    """A colour picture for one year. Tries the whole year; None if no day is clear."""
    saved = CACHE / "pictures" / f"{digest([lat, lon, km, year, px, aspect])}.png"
    if not saved.exists():
        refl, _ = year_photo(lat, lon, km, year, (1, 12), px=px, aspect=aspect, days=days, look=12)
        if refl is None:
            return None
        saved.parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray(tone(refl)).save(saved)
    return Image.open(saved).convert("RGB")


def view(out, lat, lon, km, before):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    full = round(km * 100)  # 10 m per pixel, the sharpest this satellite gives
    with ThreadPoolExecutor(3) as pool:
        jobs = [pool.submit(candidates, lat, lon, km, before)]
        jobs += [pool.submit(picture, lat, lon, km, y, full) for y in (before, NOW[1])]
        found, big_a, big_b = [j.result() for j in jobs]
    if big_a is None or big_b is None:
        raise RuntimeError("no clear picture for one of the years")
    px = 1000
    a, b = big_a.resize((px, px)), big_b.resize((px, px))
    k = px * RES / (km * 1000)
    for im in (a, b):
        d = ImageDraw.Draw(im)
        for c in found:
            x0, y0, x1, y1 = [v * k for v in c["px"]]
            d.rectangle((x0 - 5, y0 - 5, x1 + 5, y1 + 5), outline="#ffe14a", width=2)
            d.text((x0 - 3, max(0, y0 - 30)), str(c["n"]), fill="#ffe14a", font=_font(24), stroke_width=2, stroke_fill="black")
    _pair(a, b, (f"{before}, {km:g} km across", str(NOW[1]))).save(out / "view.jpg", quality=88)
    for c in found:
        wide = round(min(8, max(2.5, 2 * max(c["size_km"]))), 1)
        x0, y0, x1, y1 = [v * RES / 10 for v in c.pop("px")]
        cx, cy, h = (x0 + x1) / 2, (y0 + y1) / 2, wide * 50
        cut = [im.crop((int(cx - h), int(cy - h), int(cx + h), int(cy + h))).resize((600, 600), 3) for im in (big_a, big_b)]
        _pair(*cut, (f"{c['n']}: {before}, {wide} km across", str(NOW[1]))).save(out / f"close{c['n']}.jpg", quality=88)
    info = {"lat": lat, "lon": lon, "km": km, "before": before, "now": NOW[1], "candidates": found}
    (out / "view.json").write_text(json.dumps(info, indent=1), encoding="utf-8")
    return info


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("out"), a.add_argument("lat", type=float), a.add_argument("lon", type=float)
    a.add_argument("km", type=float), a.add_argument("before", type=int)
    a = a.parse_args()
    print(json.dumps(view(a.out, a.lat, a.lon, a.km, a.before), indent=1))
