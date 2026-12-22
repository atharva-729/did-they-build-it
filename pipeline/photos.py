"""One clear Sentinel-2 picture per year for a place.

python -m pipeline.photos LAT LON WIDTH_KM OUT_DIR --years 2018 2025 --months 1 4
Each picture is the median of up to 5 clear days in the same season. Only the needed window is read.
"""
import argparse
import json
import random
import time
import warnings
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import rasterio
import requests
from PIL import Image
from rasterio.enums import Resampling
from rasterio.transform import from_origin
from rasterio.vrt import WarpedVRT
from rasterio.warp import transform

from .common import AGENT, CACHE, cached, digest

API = "https://earth-search.aws.element84.com/v1/search"
BAD = [0, 1, 3, 8, 9, 10]  # scene classes: no data, defective, cloud shadow, cloud (medium, high), thin cirrus
GDAL = dict(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif",
            GDAL_HTTP_TIMEOUT="30", GDAL_HTTP_MAX_RETRY="2", GDAL_HTTP_RETRY_DELAY="1", VSI_CACHE="TRUE",
            GDAL_INGESTED_BYTES_AT_OPEN="32768", GDAL_HTTP_MERGE_CONSECUTIVE_RANGES="YES")


def scenes(lat, lon, year, months):
    a, b = months
    body = {"collections": ["sentinel-2-l2a"], "intersects": {"type": "Point", "coordinates": [lon, lat]},
            "datetime": f"{year}-{a:02d}-01T00:00:00Z/{year}-{b:02d}-28T23:59:59Z", "limit": 100,
            "query": {"eo:cloud_cover": {"lt": 60}}}

    def get():
        r = requests.post(API, json=body, timeout=40, headers={"User-Agent": AGENT})
        r.raise_for_status()
        return [{"id": f["id"], "date": f["properties"]["datetime"][:10], "cloud": f["properties"]["eo:cloud_cover"],
                 "bands": [f["assets"][b]["href"] for b in ("red", "green", "blue")],
                 "nir": f["assets"]["nir"]["href"],
                 "offset": 0 if f["properties"].get("earthsearch:boa_offset_applied", True)
                 or f["properties"].get("s2:processing_baseline", "0") < "04.00" else -1000,
                 "scl": f["assets"]["scl"]["href"], "outline": f["geometry"]["coordinates"][0]}
                for f in r.json()["features"]]
    # some entries point at a pay-to-read bucket; their free twins are listed separately
    free = [s for s in cached("scenes2", body, get) if all(u.startswith("https") for u in [s["scl"], *s["bands"]])]
    return sorted(free, key=lambda s: s["cloud"])


def grid(lat, lon, km, px, aspect):
    """A north-up grid in metres, centred on the place."""
    crs = f"+proj=tmerc +lat_0={lat} +lon_0={lon} +datum=WGS84 +units=m"
    h, res = round(px / aspect), km * 1000 / px
    return {"crs": crs, "transform": from_origin(-km * 500, res * h / 2, res, res), "width": px, "height": h}


def inside(x, y, ring):
    hit = False
    for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            hit = not hit
    return hit


def covers(ring, g):
    """Does the scene hold all four corners of the view?"""
    w, h = g["width"], g["height"]
    pts = [g["transform"] * c for c in ((0, 0), (w, 0), (0, h), (w, h))]
    lons, lats = transform(g["crs"], "EPSG:4326", [p[0] for p in pts], [p[1] for p in pts])
    return all(inside(x, y, ring) for x, y in zip(lons, lats))


def read(url, g, how, scale=1):
    w, h = g["width"] // scale, g["height"] // scale
    t = g["transform"] * rasterio.Affine.scale(g["width"] / w, g["height"] / h)
    native = 20 if "SCL" in url else 10
    level = int(np.log2(max(1, t.a / native)) + .01) - 1  # use the file's own smaller copy for wide views
    with rasterio.open(url, **({"overview_level": min(level, 3)} if level >= 0 else {})) as src, WarpedVRT(src, crs=g["crs"], transform=t, width=w, height=h, resampling=how) as v:
        return v.read()


class DownloadFailed(RuntimeError):
    """The files could not be read. This says nothing about the weather or the site."""


def fetch(url, g, how, scale=1, tries=4):
    for i in range(tries):
        try:
            with rasterio.Env(**GDAL):
                return read(url, g, how, scale)[0]
        except rasterio.errors.RasterioError:
            if i < tries - 1:
                time.sleep(2 ** i + random.random())
    raise DownloadFailed(url)


def offset(s, g):
    """Files from 2022 on carry +1000, usually already removed. The catalogue's flag for this is often wrong, so for
    flagged scenes look at the pixels: real ground always has some blue-dark spots below 0.1."""
    if not s["offset"]:
        return 0
    blue = fetch(s["bands"][2], g, Resampling.nearest, max(1, g["width"] // 150))
    blue = blue[blue > 0]
    return -1000 if blue.size and np.percentile(blue, 1) > 1000 else 0


def tone(refl):
    """Ground reflectance (0 to 1) to screen brightness. Bright roofs are eased off, not clipped to white."""
    x = np.clip(refl - .006, 0, None)
    y = (1 - np.exp(-5.2 * x)) / (1 - np.exp(-5.2 * .75))
    y = y + .10 * np.sin(2 * np.pi * (y.clip(0, 1) - .5)) / np.pi  # gentle S-curve
    grey = y.mean(0, keepdims=True)
    return ((grey + (y - grey) * 1.2).clip(0, 1) * 255).astype("uint8").transpose(1, 2, 0)


def year_photo(lat, lon, km, year, months, px=1500, aspect=15 / 8, days=5, look=24):
    """(reflectance array, record), or (None, record) when no day is clear. Raises DownloadFailed on failed reads."""
    g = grid(lat, lon, km, px, aspect)
    todo = sorted(scenes(lat, lon, year, months), key=lambda s: not covers(s["outline"], g))[:look]  # whole views first
    checked = []
    with ThreadPoolExecutor(6) as pool:
        while todo and len({s["date"] for s, _, c in checked if c >= .98}) < days:  # stop once enough days are clear
            now, todo = todo[:6], todo[6:]
            for s, scl in zip(now, pool.map(lambda s: fetch(s["scl"], g, Resampling.nearest, 4), now)):
                checked.append((s, scl, float(np.isin(scl, BAD, invert=True).mean())))
        seen, good = set(), []
        for s, scl, clear in sorted(checked, key=lambda r: -r[2]):
            if clear >= .9 and s["date"] not in seen and len(good) < days:
                seen.add(s["date"])
                good.append((s, scl, clear))
        rec = {"year": year, "scenes_checked": len(checked),
               "days": [{"date": s["date"], "id": s["id"], "clear": round(c, 3)} for s, _, c in good]}
        if not good:
            return None, rec
        bands = list(pool.map(lambda u: fetch(u, g, Resampling.cubic), [u for s, _, _ in good for u in s["bands"]]))
        shifts = list(pool.map(lambda j: offset(j[0], g), good))
    stack = []
    for k, (s, scl, _) in enumerate(good):
        a = np.stack(bands[k * 3:k * 3 + 3]).astype("float32")
        a[:, (a == 0).all(0)] = np.nan
        bad = Image.fromarray(np.isin(scl, BAD).astype("uint8")).resize((g["width"], g["height"]), 0)
        stack.append(((a + shifts[k]) / 10000, np.array(bad).astype(bool)))
    everything = np.stack([a for a, _ in stack])
    clear_only = np.stack([np.where(bad, np.nan, a) for a, bad in stack])
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # all-empty pixels are filled on the next line
        out = np.nanmedian(clear_only, axis=0)
        # a white roof can be marked as cloud on every day: use the plain median there
        out = np.where(np.isnan(out), np.nanmedian(everything, axis=0), out)
    return np.nan_to_num(out), rec


def make(lat, lon, km, years, out, months=(1, 12), name="", px=1500):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)

    def one(y):
        saved = CACHE / "years" / f"{digest([lat, lon, km, y, months, px])}.npz"
        if saved.exists():
            z = np.load(saved)
            refl, rec = z["refl"] / 10000, json.loads(str(z["rec"]))
        else:
            refl, rec = year_photo(lat, lon, km, y, months, px)
            if refl is not None:
                saved.parent.mkdir(parents=True, exist_ok=True)
                np.savez_compressed(saved, refl=(refl.clip(0, 6) * 10000).astype("uint16"), rec=json.dumps(rec))
        if refl is not None:
            Image.fromarray(tone(refl)).save(out / f"{name}{y}.jpg", quality=88)
        print(name, y, [d["date"] for d in rec["days"]] or "no clear day", flush=True)
        return rec
    recs = [one(y) for y in years]
    info = {"lat": lat, "lon": lon, "km": km, "months": months, "years": recs,
            "credit": f"Contains modified Copernicus Sentinel data {min(years)} to {max(years)}"}
    (out / f"{name}photos.json").write_text(json.dumps(info, indent=1), encoding="utf-8")
    return info


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("lat", type=float), a.add_argument("lon", type=float), a.add_argument("km", type=float)
    a.add_argument("out")
    a.add_argument("--years", type=int, nargs="+", default=[2018, 2025])
    a.add_argument("--months", type=int, nargs=2, default=[1, 12])
    a.add_argument("--name", default="")
    a = a.parse_args()
    make(a.lat, a.lon, a.km, a.years, a.out, a.months, a.name)
