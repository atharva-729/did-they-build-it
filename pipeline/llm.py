"""One model call, text or text plus photos (OpenAI chat format). Cached, with each real call's cost logged."""
import base64
import datetime as dt
import json
import os
import time
from pathlib import Path

import requests

from .common import CACHE, cached, env


class CallFailed(RuntimeError):
    pass


def ask(prompt, photos=(), model=None, max_tokens=800, timeout=60):
    model = model or env("VISION_MODEL" if photos else "TEXT_MODEL")
    content = [{"type": "text", "text": prompt}]
    for p in photos:
        kind = "png" if str(p).lower().endswith(".png") else "jpeg"
        data = base64.b64encode(Path(p).read_bytes()).decode()
        content.append({"type": "image_url", "image_url": {"url": f"data:image/{kind};base64,{data}"}})
    body = {"model": model, "messages": [{"role": "user", "content": content}], "max_completion_tokens": max_tokens}
    return cached("llm", body, lambda: _post(body, timeout))


def _post(body, timeout):
    base = env("LLM_API_BASE").rstrip("/")
    token = env("LLM_API_TOKEN") or os.environ.get(env("LLM_API_TOKEN_ENV") or "-", "")
    if not (base and token and body["model"]):
        raise CallFailed("set LLM_API_BASE, a token and the model names in .env")
    t0 = time.perf_counter()
    for wait in (2, 5, None):
        r = requests.post(base + "/chat/completions", json=body, timeout=timeout,
                          headers={"Authorization": f"Bearer {token}"})
        if r.ok:
            break
        if wait is None or r.status_code not in (408, 429, 500, 502, 503, 504):
            try:
                code = r.json()["error"].get("code")  # the full body can hold personal details
            except (ValueError, KeyError, TypeError, AttributeError):
                code = ""
            raise CallFailed(f"HTTP {r.status_code} {code}")
        time.sleep(wait)
    d = r.json()
    tin, tout = d["usage"]["prompt_tokens"], d["usage"]["completion_tokens"]
    pin, pout = env("PRICE_IN"), env("PRICE_OUT")  # US dollars per million tokens
    usd = (tin * float(pin) + tout * float(pout)) / 1e6 if pin and pout else None
    out = {"text": d["choices"][0]["message"].get("content") or "", "model": d.get("model"), "input": tin,
           "output": tout, "usd": usd, "seconds": round(time.perf_counter() - t0, 1)}
    CACHE.mkdir(exist_ok=True)
    with open(CACHE / "spend.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps({"at": dt.datetime.now().isoformat(timespec="seconds"),
                            **{k: v for k, v in out.items() if k != "text"}}) + "\n")
    return out
