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
