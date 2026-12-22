"""Turn what the photos show each year into a verdict, with plain rules. The model only names the stages."""
import re

STAGES = ["untouched", "cleared", "being built", "roofs on"]  # plus "can't tell"


def promised_year(text):
    """The last year named in a promise such as 'second-half 2023' or 'by 2025-26'. None if there isn't one."""
    found = re.findall(r"\b(20[1-4]\d)(?:\s*[-–/]\s*(\d{2})\b(?!\d))?", text or "")
    return max(int(a[:2] + b) if b and int(b) > int(a[2:]) else int(a) for a, b in found) if found else None


def steady(stages):
    """Sites don't un-build. A single year that dips below both its neighbours is a misread, so lift it."""
    years = sorted(y for y in stages if stages[y] in STAGES)
    out = dict(stages)
    for a, b, c in zip(years, years[1:], years[2:]):
        low = min(STAGES.index(stages[a]), STAGES.index(stages[c]))
        if STAGES.index(stages[b]) < low:
            out[b] = STAGES[low]
    return out


def verdict(stages, promised=None, located=True):
    """stages: {year: stage}. Returns {verdict, why, first year of each stage}."""
    if not located:
        return {"verdict": "can't tell", "why": "The site could not be found with enough certainty.", "first": {}}
    s = steady({int(y): v for y, v in stages.items()})
    last = max(s)
    first = {}
    for y in sorted(s):
        for i, name in enumerate(STAGES[1:], 1):
            if s[y] in STAGES and STAGES.index(s[y]) >= i:
                first.setdefault(name, y)
    now, due = s[last], promised_year(promised)
    late = due is not None and last > due
    if now not in STAGES:
        return {"verdict": "can't tell", "why": f"The {last} photo isn't clear enough to say.", "first": first}
    if now == "roofs on":
        v, why = "built", f"Large roofs are visible by {first['roofs on']}. Photos can't show whether it is running."
    elif now == "untouched":
        v, why = "nothing visible yet", f"No change to the ground is visible in {last}."
    else:
        v = "late" if late else "being built"
        why = {"cleared": f"Ground cleared, no large roofs in {last}.",
               "being built": f"Building work is visible in {last}, not finished."}[now]
    if late and now != "roofs on":
        why += f" It was promised for {due}."
    return {"verdict": v, "why": why, "first": first, "promised": due}


if __name__ == "__main__":
    assert promised_year("second-half 2023") == 2023 and promised_year("by 2025-26") == 2026 and promised_year("soon") is None
    assert promised_year("within 2022 and 2024") == 2024
    assert verdict({2020: "untouched", 2024: "roofs on"}, "2022")["verdict"] == "built"
    assert verdict({2020: "untouched", 2026: "cleared"}, "2024")["verdict"] == "late"
    assert verdict({2020: "untouched", 2026: "cleared"}, "2028")["verdict"] == "being built"
    assert verdict({2020: "untouched", 2026: "untouched"}, "2022")["verdict"] == "nothing visible yet"
    assert verdict({2020: "untouched", 2026: "can't tell"})["verdict"] == "can't tell"
    assert verdict({2026: "roofs on"}, located=False)["verdict"] == "can't tell"
    r = verdict({2020: "untouched", 2021: "being built", 2022: "untouched", 2023: "being built", 2026: "roofs on"})
    assert r["first"]["being built"] == 2021
    print("verdict rules ok")
