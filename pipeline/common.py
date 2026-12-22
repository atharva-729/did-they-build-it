"""Settings and the on-disk cache shared by every step."""
import hashlib
import json
import os
from pathlib import Path

import truststore

truststore.inject_into_ssl()  # use the operating system's certificates
ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "cache"
AGENT = "did-they-build-it/0.1"


def env(name, default=""):
    if os.environ.get(name):
        return os.environ[name]
    f = ROOT / ".env"
    for line in f.read_text(encoding="utf-8").splitlines() if f.exists() else []:
        k, _, v = line.partition("=")
        if k.strip() == name and v.strip():
            return v.strip()
    return default


def digest(key):
    return hashlib.sha256(json.dumps(key, sort_keys=True).encode()).hexdigest()[:32]


def cached(kind, key, make):
    """Return the saved JSON for `key`, or run make() and save it. Failures raise, so they are never saved."""
    f = CACHE / kind / (digest(key) + ".json")
    if f.exists():
        return json.loads(f.read_text(encoding="utf-8"))
    out = make()
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    return out
