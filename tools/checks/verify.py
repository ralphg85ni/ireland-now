"""Accuracy check: compare Ireland Now's figures with the official ones, and publish the result.

  python tools/checks/verify.py [YYYY-MM ...]     (default: every month with a claims file)

Reads  data/checks/claims/<month>.json   official figures, each with its source and how it was read
Writes data/checks/results/<month>.json and data/checks/index.json (shown at /checks/)

Who does what:
  - Claude (a monthly scheduled task, see docs/CHECKS.md) reads the official statements and records
    each figure, with the sentence it came from where there is one;
  - this script, not a model, checks that each quoted figure really appears in its quote, works out
    our matching figure from our own published data, and decides match / close / differs;
  - a person reviews and merges the pull request before anything is published.
Only like-for-like comparisons get a verdict (the same station, or the same Northern Ireland series).

Verdicts, by unit:  %: match within 1.5 points, close within 5   °C: match within 0.15, close within 0.3
                    mm and hours: match within 1%, close within 3%
"""
from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CHECKS = ROOT / "data" / "checks"
TOL = {"%": (1.5, 5), "°C": (0.15, 0.3)}
REL = {"mm": (0.01, 0.03), "hours": (0.01, 0.03)}


def month_doc(month):
    return json.loads((ROOT / "data" / "climate" / "months" / f"{month}.json").read_text())


def ours(claim, doc):
    """Our figure for a claim, from the same file the site shows."""
    m = claim["measure"]
    if m.startswith("station."):
        st = next((s for s in doc["ireland"]["stations"] + doc["northern_ireland"]["stations"] if s["name"] == claim.get("station")), None)
        if not st:
            return None, "station not in our data"
        field = {"rain_mm": ("rain", "value"), "rain_pct": ("rain", "pct"), "temp_diff": ("temp", "diff"),
                 "temp_mean": ("temp", "value"), "sun_hours": ("sun", "value"), "sun_pct": ("sun", "pct")}[m.split(".")[1]]
        v = (st.get(field[0]) or {}).get(field[1])
        return v, f"data/climate/months/{doc['month']}.json"
    if m.startswith("ni."):
        r = doc["northern_ireland"].get("region") or {}
        field = {"rain_mm": ("rain", "value"), "rain_pct": ("rain", "pct"), "temp_diff": ("temp", "diff"),
                 "temp_mean": ("temp", "value"), "sun_hours": ("sun", "value"), "sun_pct": ("sun", "pct")}[m.split(".")[1]]
        return (r.get(field[0]) or {}).get(field[1]), f"data/climate/months/{doc['month']}.json"
    return None, f"unknown measure {m}"


def in_quote(value, quote):
    """Does the official figure appear in the quoted sentence? (−/- and trailing .0 are tolerated)"""
    nums = [float(x) for x in re.findall(r"-?\d+(?:\.\d+)?", quote.replace("−", "-"))]
    return any(abs(abs(n) - abs(value)) < 1e-9 for n in nums)


def verdict(official, our, unit):
    if our is None:
        return "not compared", None
    diff = round(our - official, 2)
    if unit in TOL:
        a, b = TOL[unit]
        d = abs(diff)
    else:
        a, b = REL.get(unit, (0.01, 0.03))
        d = abs(diff) / abs(official) if official else abs(diff)
    return ("match" if d <= a + 1e-9 else "close" if d <= b + 1e-9 else "differs"), diff


def check(month):
    claims = json.loads((CHECKS / "claims" / f"{month}.json").read_text())
    doc = month_doc(month)
    rows = []
    for c in claims["claims"]:
        r = {k: c[k] for k in ("measure", "station", "official", "unit", "read_from", "quote", "note") if k in c}
        r["source"] = c["source"]
        if "quote" in c and not in_quote(c["official"], c["quote"]):
            r["verdict"], r["problem"] = "rejected", "the official figure isn't in the quoted sentence"
            rows.append(r)
            continue
        our, where = ours(c, doc)
        r["ours"], r["our_source"] = our, where
        r["verdict"], r["difference"] = verdict(c["official"], our, c["unit"])
        rows.append(r)
    counts = {v: sum(1 for r in rows if r["verdict"] == v) for v in ("match", "close", "differs", "rejected", "not compared")}
    out = {"month": month, "label": doc["label"], "checked_by": claims.get("checked_by"),
           "verified_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "counts": counts, "context": claims.get("context", []), "rows": rows, "notes": claims.get("notes", [])}
    (CHECKS / "results").mkdir(parents=True, exist_ok=True)
    (CHECKS / "results" / f"{month}.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
    print(f"{doc['label']}: " + ", ".join(f"{k} {v}" for k, v in counts.items() if v))
    for r in rows:
        if r["verdict"] not in ("match",):
            print(f"  {r['verdict']}: {r['measure']} {r.get('station', '')} official {r['official']} ours {r.get('ours')} {r.get('problem', '')}")
    return out


def main(months):
    months = months or sorted(p.stem for p in (CHECKS / "claims").glob("*.json"))
    for m in months:
        check(m)
    index = []
    for p in sorted((CHECKS / "results").glob("*.json"), reverse=True):
        d = json.loads(p.read_text())
        index.append({"month": d["month"], "label": d["label"], "counts": d["counts"]})
    (CHECKS / "index.json").write_text(json.dumps({"months": index}, ensure_ascii=False, indent=1))
    bad = sum(d["counts"]["rejected"] for d in index)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
