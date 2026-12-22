"""Last month vs normal: the area's own rain gauges (and main station, if it has one) against 1991–2020.

Ireland's counties: a card for the latest month the county's rain gauges are in (usually four to six
weeks after the month ends), with temperature where a main station sits in the county.
Northern Ireland: a note. The Met Office's open station data has only Armagh and Ballypatrick Forest,
so councils get Northern Ireland as a whole plus the nearer of the two.
Data: data/climate/ (pipelines/climate_month.py).
"""
import json
import math

LINK = "tiles/last-month/"
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
WORDS = {"rain": ("wettest", "driest"), "temp": ("warmest", "coldest")}


def deg(d):
    return "about normal" if abs(d) < 0.05 else f"{abs(d):.1f}°C {'warmer' if d > 0 else 'colder'} than normal"


def notable(name, c, kind, year, month):
    w = WORDS[kind][0 if c["direction"] == "above" else 1]
    if c["since"] is None and c["years_of_record"] >= 30:
        return f"{name}: {w} {month} in its record, back to {c['record_from']}."
    if c["since"] is not None and year - c["since"] >= 10:
        return f"{name}: {w} {month} since {c['since']}."
    return None


def build(ctx):
    base = ctx.data / "climate"
    index = json.loads((base / "index.json").read_text())["months"]
    docs = [json.loads((base / "months" / f"{m['month']}.json").read_text()) for m in index]   # newest first
    out = {}
    for area in ctx.registry:
        if area["jurisdiction"] == "NI":
            d = next((d for d in docs if d["northern_ireland"]["region"]), None)
            if not d:
                out[area["id"]] = {"missing": "The Met Office hasn't published recent months yet.", "link": LINK}
                continue
            r = d["northern_ireland"]["region"]
            month = d["label"].split()[0]
            lon0, lat0, lon1, lat1 = area["bbox"]
            cx, cy = (lon0 + lon1) / 2, (lat0 + lat1) / 2
            near = min(d["northern_ireland"]["stations"], key=lambda s: math.hypot((s["lon"] - cx) * math.cos(math.radians(cy)), s["lat"] - cy),
                       default=None)
            bits = []
            if r.get("rain"):
                bits.append(f"{r['rain']['pct']}% of normal rain")
            if r.get("temp"):
                bits.append(deg(r["temp"]["diff"]))
            line = f"{d['label']} in Northern Ireland as a whole: {' and '.join(bits)}."
            if near and near.get("rain"):
                line += f" Nearest long-record station: {near['name']}, {near['rain']['pct']}% of normal rain."
            out[area["id"]] = {"note": True, "severity": "none", "headline": line, "link": f"{LINK}?m={d['month']}",
                               "facts": {"month": d["month"], "ni_rain_pct": r.get("rain", {}).get("pct"),
                                         "ni_temp_diff": r.get("temp", {}).get("diff"),
                                         "nearest_station": near["name"] if near else None}}
            continue
        county = area["counties"][0]
        # the latest month all of the county's gauges are in; failing that, the latest with any
        d = next((d for d in docs if county in d["counties"] and d["counties"][county].get("complete")), None) \
            or next((d for d in docs if county in d["counties"]), None)
        if not d:
            why = ("No Met Éireann rain gauge in Longford has a long enough record to compare with the 1991–2020 normal."
                   if county == "Longford" else f"{county}'s rain gauges haven't reported for recent months yet.")
            out[area["id"]] = {"missing": why, "link": LINK}
            continue
        y, m = map(int, d["month"].split("-"))
        month = MONTHS[m - 1]
        c = d["counties"][county]
        pct = c["rain_pct"]
        word = "wetter than" if pct > 110 else "drier than" if pct < 90 else "close to"
        detail = [" · ".join(f"{s['name']} {s['pct']}%" for s in c["stations"]) + "."]
        main = [s for s in d["ireland"]["stations"] if s["county"] == county and "temp" in s]
        for s in main[:1]:
            detail.append(f"{s['name']}: {deg(s['temp']['diff'])}.")
        notes = [n for s in c["stations"] if (n := notable(s["name"], s, "rain", y, month))]
        notes += [n for s in main if (n := notable(s["name"], s["temp"], "temp", y, month))]
        detail += notes[:2]
        newer = [x for x in docs if x["month"] > d["month"]]
        if newer:
            detail.append(f"{newer[-1]['label'].split()[0]}'s rain gauges aren't in yet; they usually report four to six weeks after the month ends.")
        out[area["id"]] = {
            "headline": f"{d['label']} in {county} was {word} normal: {pct}% of its usual rain.",
            "value": f"{pct}%", "unit": f"of normal rain, {month}", "severity": "none", "detail": detail,
            "link": f"{LINK}?m={d['month']}",
            "facts": {"month": d["month"], "rain_pct": pct, "gauges": [{"name": s["name"], "pct": s["pct"]} for s in c["stations"]],
                      "main_station_temp_diff": main[0]["temp"]["diff"] if main else None, "normal": "1991–2020"},
        }
    return out
