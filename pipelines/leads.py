"""Story finder: candidate leads from everything Ireland Now holds, for a person to judge.

  python pipelines/leads.py _site

Writes data/leads/latest.json (archived with the daily data, so the weekly Claude task can read it)
and _site/data/leads/latest.json. Not linked from the site: leads are a pitch list, not a page.

Code finds the candidates; nothing here is written by a model. Each lead is a plain fact with its
numbers and the data files behind it, scored so the strongest come first:
  across   the same place at the top or bottom of two or more related measures (the "connection" test)
  profile  the same place standing out in unrelated measures (weaker: coincidence, not a story)
  extreme  a place first or last among its peers in one dataset
  record   a station record or a "since" of 20+ years, from Last month vs normal
  contrast north and south moving in opposite directions in the same month
  trend    this week against the weeks we hold (rivers peak, electricity)
  storm    a named storm in the past fortnight, and where it ranks
  now      a live tile that is notable or alert right now
The weekly Claude task (docs/NARRATIVE.md) picks the best three as pitch ideas.
"""
from __future__ import annotations

import json
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
TOP = 3


def load(p: Path):
    try:
        return json.loads(p.read_text())
    except Exception:
        return None


def ordinal(n):
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def area_facts(site: Path):
    """{area id: {"name", "jurisdiction", "cards": {module id: card}}} from the built area files."""
    out = {}
    for f in sorted((site / "data" / "areas" / "a").glob("*.json")):
        d = load(f)
        if not d:
            continue
        a = d["area"]
        cards = {c["id"]: c for g in d["groups"] for c in g["cards"]}
        out[a["id"]] = {"name": a["name"], "jurisdiction": a["jurisdiction"], "cards": cards}
    return out


def measures(areas):
    """Comparable numbers per area: (label, higher-is-what, unit, source path, {area: value}, peer group)."""
    m = []
    def collect(module, fn):
        vals = {}
        for aid, a in areas.items():
            c = a["cards"].get(module)
            if c and not c.get("missing") and not c.get("note") and c.get("facts"):
                try:
                    v = fn(c["facts"])
                except (KeyError, TypeError, ZeroDivisionError):
                    v = None
                if v is not None:
                    vals[aid] = v
        return vals
    # Rain last month: only areas on the same month are comparable.
    rain = collect("climate_month", lambda f: (f["month"], f["rain_pct"]))
    if rain:
        month = max({v[0] for v in rain.values()}, key=lambda mo: sum(1 for v in rain.values() if v[0] == mo))
        y, mo = map(int, month.split("-"))
        m.append({"id": "rain", "theme": "weather", "hi": "wettest", "lo": "driest", "min": lambda v, side: v >= 110 if side == "hi" else v <= 90,
                  "say": lambda v: f"in {MONTHS[mo - 1]} {y} ({v}% of normal rain)",
                  "unit": "%", "source": f"data/climate/months/{month}.json", "audience": "weather, regional press",
                  "vals": {k: v[1] for k, v in rain.items() if v[0] == month}})
    w = collect("warnings_history", lambda f: f["warnings"])
    if w:
        yr = next(a["cards"]["warnings_history"]["facts"]["year"] for a in areas.values() if a["cards"].get("warnings_history", {}).get("facts", {}).get("year"))
        m.append({"id": "warnings", "theme": "weather", "hi": "most warned", "lo": "least warned", "min": lambda v, side: True,
                  "say": lambda v, yr=yr: f"in {yr} ({v} weather warnings)",
                  "unit": "", "source": "data/warnings-history/ie-counties.json", "audience": "weather, regional press", "vals": w})
    wd = collect("warnings_history", lambda f: f["warnings"] - f["typical"])
    if wd:
        m.append({"id": "warnings_vs_typical", "theme": "weather", "hi": "furthest above its typical year for warnings",
                  "lo": "furthest below its typical year for warnings", "min": lambda v, side: abs(v) >= 10 and (v > 0) == (side == "hi"),
                  "say": lambda v: f"({v:+d} warnings against its typical year)", "unit": "", "source": "data/warnings-history/ie-counties.json",
                  "audience": "weather, regional press", "vals": wd})
    sch = collect("schools", lambda f: round((f["intake"] - f["first_intake"]) / f["first_intake"] * 100, 1))
    if sch:
        m.append({"id": "intake_change", "theme": "schools", "hi": "strongest", "lo": "weakest", "min": lambda v, side: True,
                  "say": lambda v: f"for school intake since 2020/21 ({'up' if v > 0 else 'down'} {abs(v):g}%)", "unit": "%", "source": "data/fewer-children/", "audience": "education press, councillors", "vals": sch})
    out = collect("schools", lambda f: round((f["outlook_intake"] - f["intake"]) / f["intake"] * 100, 1) if f.get("outlook_intake") else None)
    if out:
        m.append({"id": "intake_outlook", "theme": "schools", "hi": "strongest", "lo": "weakest", "min": lambda v, side: True,
                  "say": lambda v: f"for expected intake to 2029/30 ({'up' if v > 0 else 'down'} {abs(v):g}%)", "unit": "%", "source": "data/fewer-children/", "audience": "education press, councillors", "vals": out})
    return m


def extremes(areas, ms):
    """Per area, the datasets where it's in the top or bottom TOP among its own jurisdiction's peers."""
    hits = {}
    for mm in ms:
        for jur in ("IE", "NI"):
            peers = {k: v for k, v in mm["vals"].items() if areas[k]["jurisdiction"] == jur}
            if len(peers) < 6:
                continue
            order = sorted(peers, key=lambda k: -peers[k])
            n = len(order)
            for k in order:
                v = peers[k]
                rank_hi = 1 + sum(1 for x in peers.values() if x > v)
                rank_lo = 1 + sum(1 for x in peers.values() if x < v)
                tied = sum(1 for x in peers.values() if x == v) > 1
                if rank_hi <= TOP or rank_lo <= TOP:
                    side = "hi" if rank_hi <= TOP else "lo"
                    if not mm["min"](peers[k], side):
                        continue
                    hits.setdefault(k, []).append({"measure": mm, "side": side, "rank": rank_hi if side == "hi" else rank_lo,
                                                   "of": n, "value": peers[k], "tied": tied})
    return hits


def phrase(h, jur):
    mm = h["measure"]
    word = mm[h["side"]]
    peers = "counties" if jur == "IE" else "council areas"
    joint = "joint " if h.get("tied") else ""
    pos = f"the {joint}{word}" if h["rank"] == 1 else f"the {joint}{ordinal(h['rank'])} {word}"
    return f"{pos} of {h['of']} {peers} {mm['say'](h['value'])}"


def main(site: Path):
    leads = []
    areas = area_facts(site)
    ms = measures(areas)
    hits = extremes(areas, ms)
    for aid, hs in hits.items():
        name = areas[aid]["name"]
        firsts = [h for h in hs if h["rank"] == 1]
        jur = areas[aid]["jurisdiction"]
        by_theme = {}
        for h in hs:
            by_theme.setdefault(h["measure"]["theme"], []).append(h)
        for theme, th in by_theme.items():
            if len(th) < 2:
                continue
            th = sorted(th, key=lambda h: h["rank"])
            leads.append({"kind": "across", "score": 60 + 10 * len(th) - 3 * sum(h["rank"] for h in th),
                          "fact": f"{name}: " + "; ".join(phrase(h, jur) for h in th) + ".",
                          "areas": [aid], "sources": sorted({h["measure"]["source"] for h in th}),
                          "audience": "; ".join(sorted({h["measure"]["audience"] for h in th})),
                          "numbers": {h["measure"]["id"]: h["value"] for h in th}})
        if len(by_theme) >= 2:
            hs = sorted(hs, key=lambda h: h["rank"])
            leads.append({"kind": "profile", "score": 25 + 3 * len(hs),
                          "fact": f"{name}: " + "; ".join(phrase(h, jur) for h in hs) + ".",
                          "areas": [aid], "sources": sorted({h["measure"]["source"] for h in hs}),
                          "audience": "; ".join(sorted({h["measure"]["audience"] for h in hs})),
                          "numbers": {h["measure"]["id"]: h["value"] for h in hs}})
        for h in firsts:
            leads.append({"kind": "extreme", "score": 40, "fact": f"{name}: {phrase(h, jur)}.", "areas": [aid],
                          "sources": [h["measure"]["source"]], "audience": h["measure"]["audience"],
                          "numbers": {h["measure"]["id"]: h["value"]}})

    # Last month vs normal: records, and north/south contrasts
    ix = load(DATA / "climate" / "index.json")
    if ix and ix["months"]:
        latest = ix["months"][0]["month"]
        d = load(DATA / "climate" / "months" / f"{latest}.json")
        for s in d.get("standouts", []):
            rec = "in its record" in s
            leads.append({"kind": "record", "score": 70 if rec else 45, "fact": s.rstrip(".") + f" ({d['label']}).",
                          "areas": [], "sources": [f"data/climate/months/{latest}.json"], "audience": "weather, regional press", "numbers": {}})
        ni, ie = (d["northern_ireland"].get("region") or {}), d["ireland"]["summary"]
        if ni.get("rain") and ie["stations"]:
            if ni["rain"]["pct"] > 110 and ie["drier"] >= ie["stations"] / 2 or ni["rain"]["pct"] < 90 and ie["wetter"] >= ie["stations"] / 2:
                leads.append({"kind": "contrast", "score": 55,
                              "fact": f"{d['label']}: Northern Ireland had {ni['rain']['pct']}% of its normal rain, while "
                                      f"{max(ie['drier'], ie['wetter'])} of Ireland's {ie['stations']} main stations were "
                                      f"{'drier' if ie['drier'] > ie['wetter'] else 'wetter'} than normal.",
                              "areas": [], "sources": [f"data/climate/months/{latest}.json"], "audience": "weather, all-island angle", "numbers": {}})

    # This week against the weeks we hold
    wix = sorted((DATA / "weekly").glob("20??-W??.json"))
    weeks = [load(p) for p in wix]
    weeks = [w for w in weeks if w]
    if len(weeks) >= 4:
        cur, past = weeks[-1], weeks[:-1]
        def stat(w, sec, key):
            s = next((x for x in w["sections"] if x["id"] == sec), None)
            return s["stats"].get(key) if s else None
        for sec, key, label, hi in (("rivers", "peak_high", "gauges high at the week's river peak", True),
                                    ("carbon", "avg_all", "average carbon intensity (g/kWh)", False)):
            v = stat(cur, sec, key)
            prev = [x for x in (stat(w, sec, key) for w in past) if x is not None]
            if v is None or len(prev) < 3:
                continue
            beaten = [x for x in prev if (x >= v if hi else x <= v)]
            if not beaten:
                leads.append({"kind": "trend", "score": 50, "fact": f"Week {cur['title']}: {v} {label}, the "
                              f"{'highest' if hi else 'lowest'} of the {len(prev) + 1} weeks Ireland Now has recorded.",
                              "areas": [], "sources": [f"data/weekly/{cur['week']}.json"], "audience": "energy" if sec == "carbon" else "weather",
                              "numbers": {key: v}})

    # A named storm in the past fortnight
    st = load(DATA / "storms" / "history.json")
    if st:
        cutoff = (date.today() - timedelta(days=14)).isoformat()
        for s in st["storms"]:
            if s["end"] >= cutoff and s.get("rank"):
                ie = s["ie"]
                leads.append({"kind": "storm", "score": 80, "fact": f"Storm {s['name']} ranks {ordinal(s['rank'])} of {st['measured']} named storms since 2015 "
                              f"on Met Éireann's warnings: red for {ie['counties_red']} counties, orange or red for {ie['counties_orange_or_red']}.",
                              "areas": [], "sources": ["data/storms/history.json"], "audience": "weather, national and regional press", "numbers": ie})

    # Live tiles that are notable now
    hs = load(site / "data" / "hub" / "status.json")
    if hs:
        for tid, v in hs.get("tiles", {}).items():
            if v.get("tone") in ("notable", "alert"):
                leads.append({"kind": "now", "score": 30 if v["tone"] == "notable" else 45, "fact": f"Now ({v['at']}): {v['line']}",
                              "areas": [], "sources": [f"data/hub/status.json#{tid}"], "audience": "social, same day", "numbers": {}})

    leads.sort(key=lambda x: -x["score"])
    for i, l in enumerate(leads, 1):
        l["rank"] = i
    doc = {"about": "Candidate leads found by code across Ireland Now's data, strongest first. A person judges them; "
                    "nothing here is published or written by a model. See pipelines/leads.py.",
           "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "count": len(leads), "leads": leads[:25]}
    for dest in (DATA / "leads" / "latest.json", site / "data" / "leads" / "latest.json"):
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(json.dumps(doc, ensure_ascii=False, indent=1))
    print(f"Leads: {len(leads)} found")
    for l in leads[:8]:
        print(f"  [{l['kind']}] {l['score']}: {l['fact']}")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT)
