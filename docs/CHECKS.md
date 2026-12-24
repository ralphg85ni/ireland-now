# Monthly accuracy check

Every month Ireland Now's figures are compared with the official ones, and the result is published at
`/checks/`. This file is the brief for the scheduled Claude task that does the reading, and for anyone
doing it by hand.

## Who does what

- **Claude reads.** It finds the official monthly figures and records each one in
  `data/checks/claims/<YYYY-MM>.json`, with where it came from.
- **Code checks.** `python tools/checks/verify.py <YYYY-MM>` confirms each quoted figure appears in its
  quote, works out our figure from `data/climate/months/<YYYY-MM>.json`, and gives the verdict.
- **A person signs off.** The task opens a pull request; Ralph reviews it (including every figure read
  from a chart) and merges. The task never merges.

## When

On the 4th of each month (Met Éireann's summary is usually out on the 2nd, the Met Office's figures on
the 1st), for the month just ended. Our own month file must exist: it's built by the
`Last month vs normal` workflow in the first days of the month. If it doesn't exist yet, stop and say so.

## Sources

1. **Met Éireann monthly weather summary** (PDF):
   `https://clidata.met.ie/cli/bulletin/data/<YYYY>/<MM>/sum_<MM><YYYY>.pdf`
   - Page 1 text: extreme values and ranges, with station names, millimetres, hours and % of LTA.
   - Page 2 chart: rain as % of the 1991–2020 average and temperature difference from average, for
     every main station. Render it (`pdftoppm -f 2 -l 2 -r 110 -png`) and read the bar labels.
2. **Met Office** monthly figures for Northern Ireland as a whole: the provisional table in the
   month's news release or the "weather stats: a regional breakdown" blog on metoffice.gov.uk
   (mean temperature, anomaly, rainfall mm and %, sunshine hours and %, 1991–2020).

## What to record

Only like-for-like figures get a verdict:
- each of our main stations (see `data/climate/stations.json`, "main") that appears in the
  bulletin chart: `station.rain_pct` and `station.temp_diff`;
- any of our main stations named in the bulletin text with a value: `station.rain_mm`, `station.rain_pct`,
  `station.temp_mean`, `station.temp_diff`, `station.sun_hours`, `station.sun_pct`;
- Northern Ireland as a whole: `ni.temp_mean`, `ni.temp_diff`, `ni.rain_mm`, `ni.rain_pct`,
  `ni.sun_hours`, `ni.sun_pct`.

The bulletin abbreviates names: Cork Apt = Cork Airport, Dublin Apt = Dublin Airport,
Shannon Apt = Shannon Airport, Knock Apt = Knock Airport, Malin Hd = Malin Head,
Valentia Obs = Valentia Observatory. Use our names in the claims file.

National statements (Met Éireann's "cooler and drier than average overall") go in `context`: they
use all stations, so they're never scored against our nine.

Each claim:
```json
{"measure": "station.rain_pct", "station": "Cork Airport", "official": 111, "unit": "%",
 "source": {"publisher": "Met Éireann", "title": "Monthly weather summary, November 2026 (issued 2 December 2026)", "url": "…"},
 "read_from": "text", "quote": "111% (140.5 mm) at Cork Airport, Co Cork"}
```
- `read_from` is `text` (give the `quote`, copied exactly, short), `table`, or `chart, page 2`.
- Units: `%`, `°C`, `mm`, `hours`.
- Never round, estimate or fill in a figure the source doesn't show. If a bar label can't be read
  with confidence, leave that station out and say so in `notes`.
- Copy `data/checks/claims/2026-11.json` for the shape.

## Then

1. Run `python tools/checks/verify.py <YYYY-MM>`. A non-zero exit means a quote didn't contain its
   figure: fix the claim (or drop it), don't change the checker.
2. If anything is `close` or `differs`, look for the reason (a provisional figure revised; a station
   missing days; a normal worked out differently) and add a short `note` to that claim. If our data is
   wrong, say so plainly in the pull request: don't fix pipelines in this task.
3. Open a pull request titled `Accuracy check: <Month YYYY>` with: the counts, every figure read from a
   chart (so Ralph can check it against the image), and anything that differs and why.

---

# Extending the checks to other pages (plan, December 2026)

The climate check works because Met Éireann and the Met Office publish the same measure we show. Most
other pages don't have an exact twin, so each check below is one of two kinds:

- **Exact:** the official figure measures the same thing from the same underlying data. Verdicts use
  tolerances, as now (`matches`, `close`, `differs`).
- **Consistency:** the official figure is defined differently (another threshold, another point of
  measurement). We recompute ours the official way where we can; otherwise we check ranking and
  direction (is the worst route ours too, did it get better or worse), and never call a difference
  an error without explaining the definitions.

Same division of labour as now: Claude reads the publication and records each figure with its quote
or table reference in `data/checks/claims/`, code computes our side and the verdict, Ralph merges.
Two checks need no Claude at all, because the official file is machine-readable (marked *automatic*).

| Page | Official figure | Publisher, how often | Kind | Our side (to build) | Tolerance / test |
|---|---|---|---|---|---|
| Carbon now / Wasted wind (live) | Wind's share of electricity used, Ireland, per month | EirGrid monthly news release ("X% of electricity used"), early the next month; provisional SCADA | Exact | `wind_share_pct` in `data/wasted-wind/wind-monthly.json` (total wind MWh ÷ total demand MWh), only when `complete` | ±2 points |
| Wasted wind (monthly) | Dispatch-down by month, IE / NI / all-island | EirGrid and SONI workbook, monthly | Exact, *automatic* | Already read from that workbook: reconcile every published month after each update | Must equal |
| Trains now | Punctuality by route: DART and commuter within 5 min, InterCity within 10 min | Irish Rail, every 4 weeks (13 periods a year), about a month after | Consistency | Recompute from our per-train-per-day record with the same thresholds and the same 4-week periods, by route group | Same worst and best routes; level within 10 points, otherwise explain |
| Buses now | Low-frequency punctuality (early, late, on time), lost kilometres, by operator | NTA PSO bus performance dashboard and quarterly operator reports | Consistency | Quarterly share late and early per operator; cancelled trips per operator | Same ranking of operators and same direction quarter on quarter |
| EV chargers now | Public charging points (EVSEs) by county, fast share; end of December | CSO "Public Charging Infrastructure for EVs", yearly (2025 edition: 3,416 points, 55% fast); same TII source | Exact | Our count on 31 December by county (from `ev-now/history/areas-*.csv`) | Total ±5%, each county ±10% (operators joining the platform during the year explain gaps) |
| Storms, Warnings history | Counties under orange and red for each named storm | Met Éireann storm reports, after each named storm | Exact | Our counts in `storms/history.json` | Must equal |
| Warnings now (our log) | Every Met Éireann warning issued | Met Éireann archive on data.gov.ie, when it's next updated | Exact, *automatic* | Our live log for the same period | Every archived warning found in our log, or a reason (issued and withdrawn within 15 minutes) |
| Fewer children | Pupil numbers by year | Department of Education (NI) and Department of Education (Ireland) | Exact, *automatic* | Already read from their files: reconcile after each release | Must equal |
| Air now | No like-for-like official index (the EPA and Defra each use their own) | n/a | Completeness | Stations reporting each month against EPA's and UK-AIR's station lists | Flag stations silent for a week |
| Rivers now | OPW is the source; no separate published figure | n/a | Completeness | Gauges reporting against OPW's list; gaps per gauge | Flag gauges silent for a day |

## Order of work

1. **Done (24 Dec 2026):** the monthly wind log (`data/wasted-wind/history/wind-YYYY-MM.csv`, summary in
   `wind-monthly.json`) keeps every 15-minute wind and demand reading, IE and NI, and fills gaps a few
   days per run, so December 2026 is complete and can be checked against EirGrid's release in early January. Keep a 31 December snapshot of EV
   chargers by county for the CSO's 2026 edition.
2. **February (checking January):** add EirGrid wind share to the monthly task, and the *automatic*
   wasted wind reconciliation.
3. **March:** trains against Irish Rail's Period 01 2027 (1 to 25 January): the first full period
   our record covers.
4. **When published:** buses against the NTA's quarterly reports (Q1 2027 onwards); EV chargers against
   the CSO's 2026 edition; storms against each Met Éireann storm report.
5. **Northern Ireland:** when Translink's data is added, check it against the Department for
   Infrastructure's Northern Ireland transport statistics (punctuality, published quarterly).

## Things to keep in mind

- Provisional figures move: EirGrid's monthly release is provisional, and its next month's release
  can restate it. Record which version was read.
- Thresholds differ by service (5 or 10 minutes for trains), and the official measurement point may
  be the final stop, while ours is the worst reading seen. A consistency check that "differs" is
  expected; the note must say why, and the page's "how it's measured" text should stay accurate.
- Each new check gets the same treatment as the climate one: a claims file with quotes, a test of the
  verifier, and a row on the `/checks/` page.
