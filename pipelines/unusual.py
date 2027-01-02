"""What stands out: one line per page saying what's unusual right now, compared with that page's own normal.

  python pipelines/unusual.py _site

Writes _site/data/unusual.json:
  {"generated_utc": …, "pages": {"<tile id>": {"line": "…", "level": "notable|none|building", "basis": "…"}}}
assets/unusual.js shows the line under each page's title.

Rules, kept honest:
  - Compare with the page's own history only (the past week, the same month in earlier years, the
    record kept since a page began). Never with a figure from somewhere else.
  - Where the record is too short to say what's normal, say what stands out today instead, and say
    when the comparison will start ("building").
  - "notable" only when something is genuinely outside its usual range; most of the time it isn't, and
    the line says so plainly.
  - Code writes every line from the numbers; no model is involved.
A page whose rule fails gets no line (the page simply doesn't show one).
"""
from __future__ import annotations

import csv
import json
import os
import statistics
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
import health  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
TZ = ZoneInfo("Europe/Dublin")
NOW = datetime.fromisoformat(os.environ["UNUSUAL_NOW"]) if os.environ.get("UNUSUAL_NOW") else datetime.now(timezone.utc)  # testing
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
MIN_DAYS = 7


def load(*paths):
    for p in paths:
        if p.exists():
            return json.loads(p.read_text())
    raise FileNotFoundError(paths[0])


def pct(a, b):
    return round(a / b * 100) if b else 0


def ordinal(n):
    return {1: "", 2: "2nd ", 3: "3rd "}.get(n, f"{n}th ")


def out(line, level="none", basis=""):
    return {"line": line, "level": level, "basis": basis}


# ---------- one rule per page ----------
def carbon(site):
    r = load(DATA / "carbon-now/live.json")["regions"]
    sides = [(n, r[k]) for n, k in (("Ireland", "IE"), ("Northern Ireland", "NI")) if r.get(k) and r[k].get("greener_than_pct_of_week") is not None]
    # the side furthest from its own middle of the week is the story
    name, x = max(sides, key=lambda s: abs(s[1]["greener_than_pct_of_week"] - 50))
    p = x["greener_than_pct_of_week"]
    basis = "each side's own readings over the past 7 days"
    if p >= 90:
        return out(f"{name}'s electricity is cleaner now than {p}% of the past week ({x['gco2_kwh']} g CO₂ per kWh, against a week's average of {x['week_avg']} g). A good time to charge or run the washing machine.", "notable", basis)
    if p <= 10:
        return out(f"{name}'s electricity is dirtier now than {100 - p}% of the past week ({x['gco2_kwh']} g CO₂ per kWh, against a week's average of {x['week_avg']} g).", "notable", basis)
    other = [f"{n} {s['gco2_kwh']} g (week's average {s['week_avg']} g)" for n, s in sides]
    return out("Nothing unusual: both sides are within their normal range for the past week. Now: " + "; ".join(other) + ".", "none", basis)


def wasted_wind(site):
    d = load(DATA / "wasted-wind/monthly.json")
    months = d["months"]
    last = months[-1]
    m = last["month"]
    same = [x for x in months if x["month"][5:] == m[5:]]
    label = f"{MONTHS[int(m[5:]) - 1]} {m[:4]}"
    best = None
    for side, name in (("NI", "Northern Ireland"), ("IE", "Ireland")):
        vals = sorted(((x["wind"][side]["dd"], x["month"][:4]) for x in same if x["wind"].get(side)), reverse=True)
        v = last["wind"][side]["dd"]
        rank = [y for _, y in vals].index(m[:4]) + 1
        n = len(vals)
        if best is None or min(rank, n + 1 - rank) < best[0]:
            best = (min(rank, n + 1 - rank), side, name, v, rank, n)
    _, side, name, v, rank, n = best
    first = same[0]["month"][:4]
    basis = f"the same month in each year since {first}"
    if rank == 1:
        return out(f"In {label}, {name} turned away {v:.1f}% of its wind power: the highest for {MONTHS[int(m[5:]) - 1]} since records began in {first}.", "notable", basis)
    if rank == n:
        return out(f"In {label}, {name} turned away {v:.1f}% of its wind power: the lowest for {MONTHS[int(m[5:]) - 1]} since records began in {first}.", "notable", basis)
    ni, ie = last["wind"]["NI"]["dd"], last["wind"]["IE"]["dd"]
    return out(f"In {label}, the latest month published, Northern Ireland turned away {ni:.1f}% of its wind and Ireland {ie:.1f}%: "
               f"{'within the usual range' if 2 < rank < n - 1 else 'near the top' if rank <= 2 else 'near the bottom'} for that month since {first}.", "none", basis)


def trains(site):
    d = load(DATA / "trains-now/summary.json")
    days = [x for x in d.get("daily", []) if x["ALL"]["trains"] >= 100]
    if not days:
        return None
    y = days[-1]
    when = datetime.fromisoformat(y["date"]).strftime("%A")
    TYPES = {"D": "DART", "S": "Commuter", "M": "InterCity", "X": "Enterprise"}
    worst = max((k for k in TYPES if y.get(k, {}).get("trains", 0) >= 20), key=lambda k: y[k]["late_pct"], default=None)
    earlier = [x["ALL"]["late_pct"] for x in days[:-1]]
    if len(earlier) >= MIN_DAYS:
        med = statistics.median(earlier)
        hi = sorted(earlier)[int(len(earlier) * .9)]
        basis = f"each full day in the record ({len(earlier)} days before it)"
        if y["ALL"]["late_pct"] >= hi and y["ALL"]["late_pct"] > med + 5:
            return out(f"{when} was a bad day: {y['ALL']['late_pct']:.0f}% of trains were late at some point, against a typical {med:.0f}%."
                       + (f" {TYPES[worst]} was worst at {y[worst]['late_pct']:.0f}%." if worst else ""), "notable", basis)
        return out(f"{when} was a normal day: {y['ALL']['late_pct']:.0f}% of trains were late at some point (typical: {med:.0f}%).", "none", basis)
    line = f"On {when}, {y['ALL']['late_pct']:.0f}% of trains were 5 or more minutes late at some point"
    line += f"; {TYPES[worst]} was worst at {y[worst]['late_pct']:.0f}%." if worst else "."
    return out(line + f" What's normal will show once the record holds {MIN_DAYS} full days ({len(days)} so far).", "building", "")


def air(site):
    d = load(DATA / "air-now/history.json")
    live = load(DATA / "air-now/live.json")
    lines, notable, down = [], False, False
    for r, name in (("IE", "Ireland"), ("NI", "Northern Ireland")):
        pts = [p for p in d["points"] if p["region"] == r and p.get("reporting")]
        if (live.get("unavailable") or {}).get(r) or not pts:
            lines.append(f"{name}'s readings can't be fetched at the moment")
            down = True
            continue
        now, avg = pts[-1]["good_or_fair_pct"], statistics.mean(p["good_or_fair_pct"] for p in pts)
        if now < avg - 20:
            notable = True
            lines.append(f"in {name}, {now:.0f}% of stations read good or fair, well below the past week's average of {avg:.0f}%")
        else:
            lines.append(f"in {name}, {now:.0f}% of stations read good or fair (past week's average: {avg:.0f}%)")
    text = "; ".join(lines)
    text = text[0].upper() + text[1:] + "."
    return out(("Worse than usual. " if notable else "" if down else "Nothing unusual. ") + text, "notable" if notable else "none",
               "each side's own hourly readings over the past 7 days")


def rivers(site):
    d = load(site / "tiles/rivers-now/data.json", DATA / "rivers-now/data.json")
    gs = [g for g in d["gauges"] if not g.get("stale") and g.get("band") is not None]
    high = [g for g in gs if g["band"] >= 3]
    vhigh = [g for g in gs if g["band"] >= 4]
    month = MONTHS[NOW.astimezone(TZ).month - 1]
    basis = "each gauge's own readings for this time of year"
    t = health.river_time(d)
    if not gs or (NOW - t).total_seconds() > health.RIVER_HOURS * 3600:     # never an all-clear without readings
        t = t.astimezone(TZ)
        since = t.strftime("%H:%M" if t.date() == NOW.astimezone(TZ).date() else "%a %H:%M")
        return out(f"No current river readings since {since}, so we can't say what's unusual.")
    if vhigh:
        names = ", ".join(g.get("name") or g.get("station") or "" for g in sorted(vhigh, key=lambda g: -g["band"])[:3]).strip(", ")
        return out(f"{len(vhigh)} river gauge{'s are' if len(vhigh) != 1 else ' is'} very high or above for {month}" + (f", including {names}." if names else "."), "notable", basis)
    if len(high) >= max(5, len(gs) * .1):
        return out(f"Rivers are running high: {len(high)} of {len(gs)} gauges are above their usual range for {month}.", "notable", basis)
    return out(f"Nothing unusual: {len(high)} of {len(gs)} gauges are above their usual range for {month}.", "none", basis)


def warnings(site):
    t = NOW.astimezone(TZ)
    if not (DATA / "warnings-log" / "started.txt").exists():
        return None                       # without our log we can't say what's in force
    # the log only writes a year's file once it has seen a warning: no file means none seen
    rows = []
    for y in (t.year, t.year - 1):
        p = DATA / "warnings-log" / f"warnings-{y}.csv"
        if p.exists():
            rows += list(csv.DictReader(p.open()))
    def in_force(r):
        try:
            seen = datetime.fromisoformat(r["last_seen_utc"].replace("Z", "+00:00"))
            exp = datetime.fromisoformat(r["expiry"].replace("Z", "+00:00")) if r.get("expiry") else None
        except ValueError:
            return False
        return NOW - seen < timedelta(minutes=45) and (exp is None or (exp if exp.tzinfo else exp.replace(tzinfo=TZ)) > NOW)
    now_rows = [r for r in rows if in_force(r)]
    # history: share of days in this month, 2016–2025, with at least one Met Éireann warning in force
    hist = list(csv.DictReader((DATA / "warnings-history/ie-warnings.csv").open()))
    years = range(2016, 2026)
    days_with = total = 0
    for y in years:
        d0 = date(y, t.month, 1)
        d1 = date(y + (t.month == 12), t.month % 12 + 1, 1)
        spans = [(r["onset"][:10], r["expiry"][:10]) for r in hist if r["onset"][:4] in (str(y), str(y - 1)) and r["level"] != "advisory"]
        d = d0
        while d < d1:
            s = d.isoformat()
            days_with += any(a <= s <= b for a, b in spans)
            total += 1
            d += timedelta(days=1)
    share = pct(days_with, total)
    month = MONTHS[t.month - 1]
    basis = f"Met Éireann's archive, {years[0]}–{years[-1]}"
    levels = {r["level"] for r in now_rows}
    if "red" in levels or "orange" in levels or "amber" in levels:
        lvl = "red" if "red" in levels else "orange or amber"
        return out(f"{lvl.capitalize()} warnings are in force: rarer than yellow ones, which make up most warnings. "
                   f"In {month}s {years[0]}–{years[-1]}, at least one Met Éireann warning was in force on {share}% of days.", "notable", basis)
    if now_rows:
        return out(f"{len(now_rows)} yellow warning{'s are' if len(now_rows) != 1 else ' is'} in force. That's common in {month}: "
                   f"over {years[0]}–{years[-1]}, at least one Met Éireann warning was in force on {share}% of {month} days.", "none", basis)
    return out(f"No warnings in force. Over {years[0]}–{years[-1]}, at least one Met Éireann warning was in force on {share}% of {month} days.", "none", basis)


def storms(site):
    # the hand-kept list, plus any storm our warnings log has picked up since (storms/history.json)
    d = load(DATA / "storms/named.json")
    try:
        known = {(x["season"], x["name"]) for x in d["storms"]}
        d["storms"] += [x for x in load(DATA / "storms/history.json")["storms"]
                        if x.get("start") and x.get("season") and (x["season"], x["name"]) not in known]
    except Exception:
        pass
    t = NOW.astimezone(TZ).date()
    season_start = date(t.year if t.month >= 9 else t.year - 1, 9, 1)
    season = f"{season_start.year}/{str(season_start.year + 1)[2:]}"
    offset = (t - season_start).days
    by = {}
    for s in d["storms"]:
        by.setdefault(s["season"], []).append(s)
    def so_far(name, ss):
        y = int(name[:4])
        return [s for s in ss if (date.fromisoformat(s["start"]) - date(y, 9, 1)).days <= offset]
    mine = so_far(season, by.get(season, []))
    past = [len(so_far(n, ss)) for n, ss in by.items() if n != season]
    med = statistics.median(past)
    names = ", ".join(s["name"] for s in mine)
    when = f"{t.day} {MONTHS[t.month - 1]}"
    basis = f"named storms by the same date in each season since {min(by)}"
    lo, hi = min(past), max(past)
    level = "notable" if len(mine) >= hi or (len(mine) <= lo and offset > 60) else "none"
    verdict = ("the most of any season by this date" if len(mine) >= hi else "the fewest of any season by this date" if len(mine) <= lo
               else "more than usual" if len(mine) > med else "fewer than usual" if len(mine) < med else "about usual")
    return out(f"{len(mine)} named storm{'s' if len(mine) != 1 else ''} so far this season{f' ({names})' if names else ''}: {verdict}. "
               f"By {when}, a typical season had had {med:g} (between {lo} and {hi}).", level, basis)


def last_month(site):
    idx = load(DATA / "climate/index.json")["months"]
    m = load(DATA / "climate/months" / f"{idx[0]['month']}.json")
    st = m.get("standouts") or []
    basis = "each station's own 1991–2020 normal and full record"
    if st:
        return out(f"In {m['label']}, the standout: " + " ".join(st[:2]), "notable", basis)
    return out(f"{m['label']} was close to normal at every main station: no record or long-standing high or low.", "none", basis)


def ev(site):
    d = load(DATA / "ev-now/live.json")
    try:
        hist = load(DATA / "ev-now/summary.json")["last_30_days"]
    except Exception:
        hist = {}
    i = d["island"]
    nat = i["out"] / i["total"] * 100
    h = hist.get("island")
    worst = max((a for a in d["areas"].values() if a["total"] >= 30), key=lambda a: a["out"] / a["total"])
    wp = worst["out"] / worst["total"] * 100
    if h and h["days"] >= MIN_DAYS:
        basis = f"every 15-minute check over the last {h['days']} days"
        if nat >= h["out_pct"] * 1.5 and nat - h["out_pct"] >= 2:
            return out(f"More chargers out of order than usual: {nat:.1f}% now, against an average of {h['out_pct']:.1f}% over the last {h['days']} days.", "notable", basis)
        return out(f"Nothing unusual: {nat:.1f}% of chargers out of order (average over the last {h['days']} days: {h['out_pct']:.1f}%). "
                   f"Highest now: {worst['name']}, {wp:.0f}%.", "none", basis)
    line = f"{worst['name']} has the highest share of chargers out of order right now: {wp:.0f}%, against {nat:.0f}% across Ireland."
    days = h["days"] if h else 0
    return out(line + f" What's normal will show once the record holds {MIN_DAYS} days ({days} so far).", "building", "")


def buses(site):
    d = load(DATA / "buses-now/live.json")
    a = d["all"]
    try:
        hist = load(DATA / "buses-now/summary.json")["last_30_days"]
    except Exception:
        hist = {}
    h = hist.get("all")
    if d.get("missing"):
        return out(f"{' and '.join(d['missing'])} live data is largely missing, so there's no island-wide comparison right now.", "none", "")
    if a["running"] < 30:
        return out(f"Few buses running at this hour. {a['cancelled_today']} trips cancelled so far today.", "none", "")
    late = a["late"] / a["running"] * 100
    if h and h["days"] >= MIN_DAYS and h.get("late_pct") is not None:
        basis = f"every 15-minute check over the last {h['days']} days"
        daily_c = [x["cancelled"] for x in h["daily"][:-1]]
        med_c = statistics.median(daily_c) if daily_c else None
        if late >= h["late_pct"] + 10:
            return out(f"Buses are running later than usual: {late:.0f}% late now, against {h['late_pct']:.0f}% on average over the last {h['days']} days.", "notable", basis)
        tail = f" {a['cancelled_today']} trips cancelled so far today (a typical full day: {med_c:g})." if med_c is not None else ""
        return out(f"Nothing unusual: {late:.0f}% of buses late (average: {h['late_pct']:.0f}%).{tail}", "none", basis)
    ops = [(k, v) for k, v in d["operators"].items() if v["running"] >= 30]
    line = f"{late:.0f}% of buses running are 5 or more minutes late"
    if len(ops) > 1:
        k, v = max(ops, key=lambda kv: kv[1]["late"] / kv[1]["running"])
        line += f"; {k} has the highest share at {v['late'] / v['running'] * 100:.0f}%"
    days = h["days"] if h else 0
    return out(line + f". What's normal will show once the record holds {MIN_DAYS} days ({days} so far).", "building", "")


def bikes(site):
    d = load(DATA / "bikes-now/summary.json")
    days = max((c["days"] for c in d["cities"].values()), default=0)
    return out(f"This record is new. What's normal for these stations will show once it holds {MIN_DAYS} days "
               f"({days} so far).", "building", "") if days < MIN_DAYS else None


PAGES = {"carbon-now": carbon, "wasted-wind": wasted_wind, "trains-now": trains, "air-now": air, "rivers": rivers,
         "warnings-now": warnings, "storms": storms, "last-month": last_month, "ev-now": ev, "buses-now": buses, "bikes-now": bikes}


def main(site: Path) -> int:
    pages = {}
    for pid, fn in PAGES.items():
        try:
            r = fn(site)
            if r:
                pages[pid] = r
                print(f"  {pid} [{r['level']}] {r['line']}")
        except Exception as e:                   # one page failing never blocks the others
            print(f"  {pid}: no line ({type(e).__name__}: {e})")
    dest = site / "data" / "unusual.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps({"generated_utc": NOW.isoformat(timespec="seconds"), "pages": pages}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT))
