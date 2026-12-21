# Ireland Now

**Live at [irelandnow.org](https://irelandnow.org)**

Live public data for the whole island of Ireland, north and south, side by side and easy to read.

Each tile is a small, self-contained page built on the same pattern:

```
public source  →  GitHub Action (pipelines/*)  →  data/*.json  →  GitHub Pages (tiles/*)
```

The site is published by the **Refresh and deploy** workflow every 15 minutes (Pages source: GitHub Actions). It reads the last published data back from the live site (`pipelines/state.py`), refreshes wind, trains, carbon, air (hourly) and rivers, writes the weekly summary on Monday mornings (`pipelines/weekly.py`), and deploys. Git gets one daily archive commit of `data/` (plus a safety commit if a run can't publish). Dispatch down commits its own data monthly, which goes live with the next run.

## Structure

```
index.html              Hub page. Renders cards from tiles.json.
tiles.json              The product catalogue: one entry per tile.
assets/site.css         Shared design (light and dark).
tiles/<id>/index.html   One folder per tile page.
data/<id>/*.json        Tidy output each page reads. Archived to git once a day.
pipelines/<id>.py       One fetch-and-tidy script per tile (stdlib only).
.github/workflows/      Scheduled refreshes.
docs/                   Roadmap and decision log.
```

## Adding a tile

1. Write `pipelines/<id>.py` that writes `data/<id>/live.json`.
2. Add a step to `.github/workflows/refresh.yml`, and list any files it builds on in `pipelines/state.py`.
3. Copy `tiles/wasted-wind/` to `tiles/<id>/` and change the fetch and copy.
4. Add an entry to `tiles.json`.
5. Log the why in `docs/DECISIONS.md`.

## Setup

1. Create a public repo called `ireland-now` and push this folder.
2. Settings → Pages → deploy from branch `main`, root folder.
3. Settings → Actions → General → allow read and write permissions for workflows.
4. Actions → Refresh data → Run workflow, to fill the first live reading.
4b. Settings → Pages → Source: **GitHub Actions**.
5. Custom domain: `CNAME` holds `irelandnow.org`. DNS is on Cloudflare, with A records for `@` pointing to GitHub Pages and a `www` CNAME to `ralphg85ni.github.io`, all set to DNS only.

## Data and licences

- Grid: EirGrid and SONI Smart Grid Dashboard. No documented API; the pipeline uses the endpoint the dashboard itself calls, so treat it as best-effort.
- Monthly dispatch-down: EirGrid and SONI Historical Monthly & Quarterly Dispatch Down Summary Report (xlsx), downloaded on the 22nd of each month by `pipelines/dispatch_down.py`. The raw workbook is kept in `data/raw/` so git history archives every version.
- NI open data on OpenDataNI is under the Open Government Licence.

- Trains: Irish Rail real-time API (no key; provided "as is"). Snapshots roughly every 15 minutes, history kept in `data/trains-now/history/`.

- Carbon: EirGrid Smart Grid Dashboard CO2 intensity for Ireland, NI and all-island (same unofficial endpoint as wind). Every 15 minutes, `pipelines/carbon_now.py`, history in `data/carbon-now/history/`.

- Schools: Department of Education (NI) school-level census data and NISRA births by council (both OGL v3.0); CSO pupils by class, schools by size and births (CC BY 4.0); Department of Education (Ireland) per-school enrolment files from 2020/21, whose links are listed by hand in `pipelines/fewer_children_ie.py`. Monthly check, `pipelines/fewer_children.py`.

- Warnings: Met Éireann (open data licence: CC BY 4.0, shown unaltered and kept current) and Met Office Weather Warnings (NSWWS Open Licence, near real time), served by the Cloudflare Worker in `workers/warnings/`. Every warning is also logged from 21 Dec 2026 in `data/warnings-log/` by `pipelines/warnings_log.py`.

- Air: EPA Ireland via the European Environment Agency download service (CC BY 4.0) and UK-AIR (OGL v3.0); rated on the European Air Quality Index. Hourly, `pipelines/air_now.py`.

- Rivers: OPW waterlevel.ie and Hydro-Data (CC BY 4.0; gauges 00001 to 41000 only, bulk downloads no more often than every 15 minutes, and OPW asks automated users to email waterlevel@opw.ie with the use and site URL). Met Éireann rainfall (CC BY 4.0), forecasts, and warnings (open data licence: shown unaltered and kept up to date). Baselines in `data/rivers-now/baseline.json`, rebuilt yearly with `python3 pipelines/rivers/baseline.py data/rivers-now`.

Check each source's terms before adding it, and credit it on the page.
