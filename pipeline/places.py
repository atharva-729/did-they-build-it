"""Place-name lookup (OpenStreetMap Nominatim). One request every 1.5 seconds across all processes; every answer cached.

python -m pipeline.places "Doddagollahalli, Devanahalli, Karnataka"
"""
import json
import os
import sys
import time

import requests

from .common import AGENT, CACHE, cached


def _wait_turn(gap=1.5):
    """A lock file shared by every process, so parallel runs still queue politely."""
    CACHE.mkdir(exist_ok=True)
    lock, last = CACHE / "places.lock", CACHE / "places.last"
    while True:
        try:
            os.close(os.open(lock, os.O_CREAT | os.O_EXCL))
            break
        except (FileExistsError, PermissionError):
            try:
                if time.time() - lock.stat().st_mtime > 60:  # left behind by a crash
                    lock.unlink()
            except OSError:
                pass
            time.sleep(.2)
    try:
        if last.exists():
            time.sleep(max(0, min(gap, gap - (time.time() - last.stat().st_mtime))))
        last.write_text("x")
    finally:
        lock.unlink()


def lookup(query, n=8):
    """Several matches, each with its full address, so the district and state can be checked."""
    params = {"q": query, "format": "jsonv2", "addressdetails": 1, "limit": n, "accept-language": "en"}

    def get():
        _wait_turn()
        r = requests.get("https://nominatim.openstreetmap.org/search", params=params, timeout=30,
                         headers={"User-Agent": AGENT})
        r.raise_for_status()
        return [{"name": p["display_name"], "kind": f"{p['category']}/{p['type']}", "lat": float(p["lat"]),
                 "lon": float(p["lon"]), "box": [float(b) for b in p["boundingbox"]],  # south, north, west, east
                 "osm": f"{p.get('osm_type')}/{p.get('osm_id')}", "address": p.get("address", {})} for p in r.json()]
    return cached("places", params, get)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    for p in lookup(" ".join(sys.argv[1:])):
        print(json.dumps({k: v for k, v in p.items() if k != "address"}, ensure_ascii=False))
