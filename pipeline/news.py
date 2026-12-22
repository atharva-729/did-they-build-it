"""Search the news with the free GDELT DOC API. At most one request every 5 seconds."""
import sys
import time

import requests

from .common import AGENT, cached


def search(query, start="20170101000000", end=None, n=10):
    params = {"query": query, "mode": "artlist", "format": "json", "maxrecords": n, "sort": "hybridrel",
              "startdatetime": start, "enddatetime": end or time.strftime("%Y%m%d000000")}

    def get():
        for wait in (6, 10, None):
            r = requests.get("https://api.gdeltproject.org/api/v2/doc/doc", params=params, timeout=45,
                             headers={"User-Agent": AGENT})
            if r.status_code != 429 or wait is None:
                break
            time.sleep(wait)
        r.raise_for_status()
        try:
            return r.json().get("articles", [])
        except ValueError:
            raise RuntimeError("GDELT said: " + r.text[:200])  # it reports bad queries as plain text
    return cached("news", params, get)


if __name__ == "__main__":
    for a in search(" ".join(sys.argv[1:])):
        print(a["seendate"][:8], a["domain"], "|", a["title"], "|", a["url"])
