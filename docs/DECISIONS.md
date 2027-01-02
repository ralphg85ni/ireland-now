# Decision log

Short records of product and technical choices, newest first.

## 2026-12-24 · Hardening: self-hosted counter, recovery run, secrets list, branch first
**Decision:** (1) GoatCounter's count.js is self-hosted (`assets/vendor/goatcounter/`, pinned to a commit of its ISC-licensed source), so no page runs a script from another site and every page's CSP is `script-src 'self'`. (2) A restore drill against a fake live site (gone, broken, damaged) confirmed the restore step never builds on bad data; the gap was that a persistently broken site stopped every run, so nothing could republish it. A manual **skip_restore** run now rebuilds from git (RUNBOOK). (3) The runbook lists each secret's name, purpose, location and expiry, never values: the names are already public in the workflows. (4) Code changes go to a `work/` branch, Checks run there, and they reach `main` only when green; the refresh's data commits still go straight to `main`.

## 2026-12-24 · "What stands out" on every page
**Context:** Pages explained how things are measured but rarely said what matters today; a visitor had to work it out.
**Decision:** One line under each page title (`pipelines/unusual.py` → `data/unusual.json`, shown by `assets/unusual.js`), comparing now with that page's own normal only: carbon and air against their past week, wasted wind against the same month each year since 2018, rivers against each gauge's time of year, warnings and storms against Met Éireann's archive and past seasons by the same date, last month's records. Labelled "Out of the ordinary" only when something is outside its usual range, otherwise "What stands out", with the comparison it rests on underneath. Where a page's record is too short (trains, EV, buses: under 7 days), the line says what stands out today and when "normal" will start. Code writes every line; no model.

## 2026-12-23 · Buses now: punctuality and cancellations by county, from the NTA feed
**Context:** Journey planners and bout. show the next bus. Nobody publishes how late buses are across the country, or keeps a public punctuality and cancellation record by county.
**Decision:** One call to the NTA's GTFS-Realtime TripUpdates per run (the key allows one a minute; we use one every 15). A bus is running when its trip has started (scheduled start in the last 4 hours) and isn't cancelled; its lateness is the predicted delay at its next stop: late 5+ minutes, very late 10+, early 2+ minutes ahead. It's counted in the county of that stop. Cancelled trips are kept for the service day (`data/buses-now/today.json`) and count once, against every county the route serves. The timetable (120 MB zip) is read only when its feed_version changes, checked daily with range requests (a few KB), to map stops and routes to areas. Buses only: rail and Luas are left out.
**Revised 24 Dec:** the first night's figures looked too high (a third of buses late at 1–2am). The feed gives a bus that hasn't left its first stop a "delay" equal to the time since it was due to leave, growing with the clock (13 of 64 very late buses at 08:00 matched that exactly). Those are now counted as "due but not yet left", not as running late; they may leave shortly, or not run.
**Limits:** Dublin Bus, Go-Ahead Ireland and Bus Éireann only; TFI Local Link and private operators aren't in the live feed. Delays are the NTA's predictions. Translink is added when its API access arrives.

## 2026-12-23 · EV chargers now: the network and its reliability, not a charger finder
**Context:** Charge point "lookups" were scored out (12) because apps cover them. Then TII's Data Exchange Platform turned out to publish the live status of every public charger in Ireland (about 4,100 across 13 operators), open, no key, CC BY 4.0, because AFIR obliges operators to report status changes within a minute.
**Decision:** Read the status feed every 15 minutes (0.7 MB) and the site list once a day (3.5 MB). Show the whole network at once, by county and by operator, with a map, the last 48 hours, and the sites where nothing works. Keep the record nobody publishes: each county's share out of order, day by day, and how long chargers stay broken. A full card on every Irish county page; a note on NI council pages.
**How long a charger has been broken is our own record**, from the first refresh that saw it out of order (`data/ev-now/out-since.json`), because the feed's own timestamps jump whenever an operator re-sends its data (thousands share 19:00 on 22 Dec). A charger leaves the record when it's free or in use again; an "unknown" spell doesn't reset it. Long-out counts are only meaningful from 30 Dec 2026, a week after the record began.
**Limits:** Ireland only: NI chargers report under UK rules, operator by operator, with no single feed (Weev's sites are labelled GB in the feed but are in Ireland; we place every site by its coordinates). About a quarter of chargers have no power rating, so "fast" (50 kW+) undercounts. Operators' own status reporting is taken as given. The operator table is framed as a snapshot, not a ranking.

## 2026-12-23 · Record each storm as it happens
**Context:** Storms are when the site is most useful, but its live picture (how high rivers rose, how much wind, how late the trains) disappeared once the storm passed: only warnings could be compared afterwards.
**Decision:** While an orange/amber or red warning is in force anywhere, and for six hours after, every refresh snapshots what the site already measures: counties under orange+ and red on both sides, OPW gauges high / very high / exceptional for the time of year and the highest ones, wind generation and share both sides, and the share of trains late. Each storm keeps its peaks with when they happened. One small file (`data/storms/as-it-happened.json`, restored from the live site and archived daily); nothing is recorded between storms. Storms are named when Met Éireann's warnings name them, otherwise by start date. New sources (gusts, buoys, power cuts) are added as fields, not new pages.

## 2026-12-23 · A status page, and a check from outside
**Context:** The health check runs inside the refresh, so if the refresh stops entirely, nothing complains; and there was no single place to see whether each source is current.
**Decision:** `/status/` shows each live source's newest reading against its limit, using the health check's own rules (`pipelines/status.py` writes `data/status.json` every run), plus a live check of the warnings API from the visitor's browser and the latest weekly, monthly and accuracy-check issues. The refresh-timer Worker now also reads that file, the homepage and the warnings API every 15 minutes and emails through Cloudflare Email Routing: once when the site passes 75 minutes without updating and once a day after, and at most every three hours while the homepage or API doesn't answer. Stateless timing rules instead of storage; no third-party monitor.

## 2026-12-23 · Catch problems before visitors do
**Context:** Code reached `main` with no automatic checks (an invisible toggle and script slips were caught only by eye), and only two pipelines rejected implausible data.
**Decision:** Three layers, plus a runbook (`docs/RUNBOOK.md`).
- **Sanity limits** (`pipelines/sanity.py`): each run snapshots every source's folder after restoring the live data; new files are checked against loose limits (values in range, time not going backwards, stations not collapsing). A source that fails gets its folder back, so the site keeps its last good data and any bad history rows are undone; the health check reports it. Limits catch broken feeds, not unusual days: air allows small negative readings, which monitors report around zero. The climate pipeline leaves out implausible station values.
- **Checks on every push and pull request** (`.github/workflows/checks.yml`): Python compiles, scripts parse, page rules (`tools/qa/pages.py`: security policy, credits, GoatCounter, scripts only from this site and the counter, local links), 23 unit tests (`tests/`, including regressions for the archive flag bug, November's accuracy check and the narrative guard), then a local build of the whole site loaded page by page in a browser (`tests/browser.cjs`). It doesn't block publishing; red means fix.
- **One side failing doesn't empty the other** (added the same day): from about midday on 23 Dec the EEA's download service answered 403 to our requests for Ireland's air data, and the page quietly fell to Northern Ireland's 7 stations. Air now keeps each side's last good stations, shown as having no recent reading, records which side is unavailable and since when, and says so on the page; the health check watches each side separately; the sanity rule rejects stations vanishing from the list, not stations going stale.
- **Live smoke test** (`.github/workflows/smoke.yml`): the same browser test against irelandnow.org, stricter (no page stuck loading, key tables filled, live tiles showing a line), after any refresh that publishes new code and every four hours.

## 2026-12-23 · A Cloudflare timer starts the refresh
**Context:** GitHub runs scheduled workflows on a best-effort basis. On 22–23 December the "every 15 minutes" refresh ran about once an hour at random minutes, and Air now went eight hours without updating (it only fetched after :35 past).
**Decision:** A small Cloudflare Worker (`irelandnow-refresh-timer`, cron `7,22,37,52 * * * *`) starts the refresh through GitHub's API; its first run started eight seconds after its slot. Its token is fine-grained, for this repository only, with Actions read and write and nothing else, stored as a Worker secret; it expires after a year. GitHub's own schedule is now an hourly fallback at :44. Air also now fetches whenever it has fallen behind, not only after :35.

## 2026-12-22 · Claude reads and finds; code checks; a person publishes
**Context:** The aim is for AI to add real value without becoming a chatbot on a dashboard or a source of unchecked claims.
**Decision:** Two uses, both with the same guard rails as the weekly narrative.
- **Monthly accuracy check** (`/checks/`, `docs/CHECKS.md`): a scheduled Claude task reads Met Éireann's monthly summary (text and the station chart) and the Met Office's Northern Ireland figures and records each official figure with its source and exact quote. `tools/checks/verify.py` (code, not a model) rejects any figure not in its quote, computes ours from the published month file, and scores like-for-like comparisons only: match within 1.5 points / 0.15°C / 1%, close within 5 / 0.3 / 3%. National averages are context, never scored. Ralph merges the pull request. First check, November 2026: 28 of 28 match; raw millimetres and hours identical, percentages within a point (normals worked out slightly differently, and preliminary data).
- **Story finder** (`pipelines/leads.py`): code, every refresh, ranks candidate leads: the same place at the extremes of related datasets, records, north/south contrasts, weekly highs and lows, recent storms, live notable tiles. Not published. The weekly Claude task picks three as pitch ideas in its pull request, with audience, link and a caution.
- The About page now says where Claude is used and where it isn't.

## 2026-12-22 · Last month vs normal: two layers, no invented national figure
**Context:** The roadmap had "this month vs normal". Checking the sources: Met Éireann's daily station files (CC BY 4.0) update monthly; its main stations are complete in the first days of the month, but its rain gauges report four to six weeks later. The Met Office's open station data in NI is only Armagh and Ballypatrick Forest, plus Northern Ireland as a whole from its climate grid (OGL v3).
**Decision:** It's "last month", not "this month". Main stations (Met Éireann's 9 with at least 24 of 30 years in 1991–2020) and the NI files give a first look early in the month; up to three long-record rain gauges per county (69 in 25 counties; none in Longford) fill in the county map over the following weeks, and a county counts as in only when all its gauges are. Each station is compared with its own normal and its own record ("wettest November since 1993"). For Ireland we show counts of stations above or below normal, not an average: nine stations aren't a national figure, and Met Éireann publishes one. Checked for November 2026: NI as a whole matches the Met Office's published 6.0°C (−0.7), 100.5 mm (82%), 60.6 h (111%); Cork Airport 110% vs Met Éireann's 111%; our main-station temperatures track Met Éireann's national anomalies for September and October within 0.1°C.

## 2026-12-22 · A "now" line on each live tile
**Context:** The homepage only described each live page; you had to open it to see what was happening.
**Decision:** Each live tile (Carbon now, Trains now, Air now, Rivers now, Warnings now, plus Wasted wind and, in storm mode, Storms) shows one line on what's happening now, with its time. Calm by default: a grey dot normally, orange when something is worth a look (a river high for the time of year beyond 10% of gauges or any very high; poor air somewhere; a third of trains late), red when it's unusual (an exceptional river, very poor air at three or more stations, half the trains late, a red warning; one very poor station is common on winter evenings, so it's orange). A source that hasn't updated in its normal window says "Out of date" and when it last did, rather than showing old figures as current. Lines come from one small file (`data/hub/status.json`, `pipelines/hub_status.py`) written every 15 minutes; warnings come straight from the live feed.

## 2026-12-22 · Storms: rank every named storm by its warnings
**Context:** When a storm arrives the first question after "how bad?" is "worse than the last one?". Nobody answers it for the island.
**Decision:** A storms page (`/tiles/storms/`) measures every named storm since 2015 the same way: counties in Ireland under red, under orange or red, and under any Met Éireann warning, ranked in that order (ties to the longer storm). A warning belongs to a storm when its text names the storm, or, naming none, when it's a wind or rain warning in force on the storm's impact dates (names and dates from the Met Office's UK Storm Centre). While orange/amber or red warnings are in force anywhere, the page switches to storm mode and the homepage shows a banner. NI counts only from our own log. Carbon intensity is left out: in a storm it is predictably low and not news; wind generated and turned away is the energy story.
**Correction (same day):** Met Éireann's yearly archive files (2021 onward) set their "Ireland" column, and sometimes county columns, when a message merely mentions a place ("track over Ireland"). Reading those as coverage made some county warnings national. The builder now trusts flags only on lines that state coverage, skips advisories, and reads counties from the region line when a warning has no flags. County totals on the warnings-history card fell by up to 10 a year (mostly 2021–2023); Storm Eunice's red warning now covers Clare, Cork, Kerry and Waterford, as issued, not all 26 counties.

## 2026-12-22 · Area pages lead with what's local
**Context:** Some area cards were the same for a whole jurisdiction (electricity) or borrowed from a station 30 km away (air), which made the pages read as thin.
**Decision:** A module can return a one-line note (`note: true`) instead of a card. Electricity is always a note ("island context"); air is a card only where the area has its own station. New: a warnings-history card from Met Éireann's archive (warnings covering each county per year, 2013–2025, ranked among the 26 counties and set against the county's own typical year). The Met Office has no usable archive, so NI shows a note counting our own log until it holds a year. Area pages stay low-key until each has at least four local cards.
**Counting:** a warning covers a county when the county, its province or all of Ireland is named; flag rows are counted as Met Éireann's own totals count them (our county totals match theirs plus province-wide and national warnings). Built by `tools/warnings_history/build.py`, run by hand when a new year is published.

## 2026-12-22 · Cookie-free page counts on every page
**Decision:** GoatCounter (no cookies, no personal data) on every page, including all 37 area pages, using the counter that Rivers now already had (irelandrivers.goatcounter.com); each page's Content Security Policy allows only gc.zgo.at for the script and that counter for the count. Gives the "which pages are used" measure the roadmap needs. The counter's name is historical; switching to a new one is a find-and-replace of the address.

## 2026-12-21 · Written narrative with Claude: facts in, checked, approved
**Context:** The weekly summary reads like a template. A short written read on the week would be more useful, but generated text must not undermine trust in the numbers.
**Decision:** A weekly Claude scheduled task (on Ralph's Claude plan, so no API cost) reads the week's computed facts and `docs/NARRATIVE.md`, writes two to four paragraphs, and runs `tools/narrative/check.py`: every number must appear in the facts, length and tone rules apply, and causes, predictions, opinions and politics are ruled out. A draft that passes is opened as a pull request; it's published only when Ralph merges it. The page labels it as written with Claude, checked and reviewed. If drafting or checking fails, the plain summary stands.
**Later:** the same pattern for each area's "This week in…" paragraph and for Storm file write-ups; move to the Claude API in GitHub Actions if it becomes a fixture.

## 2026-12-21 · Your area now: one page per county and council, built from cards
**Context:** The roadmap's top idea. It has to take new datasets easily, or it becomes a set of one-off pages.
**Decision:** 37 areas: Ireland's 26 counties and Northern Ireland's 11 councils (councils match the schools, births and roads data; each council lists the traditional counties it lies in, which is how weather warnings apply). A registry (`data/areas/registry.json`) with populations (CSO Census 2022; NISRA mid-2024) and simplified outlines to place gauges and stations: Ireland's counties from Tailte Éireann (OSi) national statutory boundaries (CC BY 4.0); NI's councils from OSNI's Local Government Districts 2012 (© OSNI, Open Government Licence). Each dataset is a card module with one shared format (`docs/AREAS.md`); `pipelines/areas.py` assembles them into a JSON file and a page per area every 15 minutes, into the built site only, so the repo doesn't churn. First cards: weather warnings (live, in the browser), rivers, air, electricity, children starting school.
**Rules:** both sides always get a card; where data isn't open for an area, the card says so and links to data gaps. Borrowed figures (nearest air station, whole-of-NI electricity) are labelled, and a neighbour's reading never raises an area's severity to high.
**Narrative:** a slot for a short written summary per area is in place but hidden until the Claude narrative workflow (facts in, prose out, number-checked, approved before publishing) is built.

## 2026-12-21 · Warnings log, the first piece of a shared events record
**Context:** The warnings API only knows what's in force now, so expired warnings were lost. Several tiles record "something notable happened here, then" (warnings, high rivers, poor air, record wind), and a common record keyed by county would let them be read together (e.g. a storm file).
**Decision:** `pipelines/warnings_log.py` runs every 15 minutes, reads the same Worker as the page (so log and page agree) and keeps one row per warning in `data/warnings-log/warnings-YYYY.csv`: level and upgrade path, type, counties, times, first and last seen. Met Éireann rows keep the headline (CC BY 4.0); Met Office rows keep facts only, not wording, since its licence is about live redistribution. Restored from the live site like the other histories, and summarised in the weekly page. Logging started 21 Dec 2026 20:31 UTC.
**Next:** backfill Met Éireann's archive (April 2012 to 2025); then a shared events table (warnings, rivers, air, wind) with county as the key and an NI county-to-council lookup.

## 2026-12-21 · Warnings now, served live by a Cloudflare Worker
**Context:** The Met Office lets anyone republish its warnings (NSWWS Open Licence) but only near real time: on average under 5 minutes behind, never more than 10. The site's 15-minute GitHub refresh can't meet that, and every route to NI warnings (NI Direct, MeteoAlarm, the Met Office API) carries the same licence.
**Decision:** A Cloudflare Worker on the free plan at `api.irelandnow.org/warnings` (`workers/warnings/`) reads Met Éireann's JSON and the Met Office's Northern Ireland RSS at most once a minute; the page fetches it in the visitor's browser and refreshes every two minutes. If a source fails, its last good copy is used for up to 7 minutes and then reported unavailable, so nothing older than the licence allows is shown. The main site stays on GitHub Pages with DNS-only records; only the `api` subdomain goes through Cloudflare.
**Display:** a tile map of all 32 counties coloured by the highest warning, each service's own words and colours (Met Éireann's orange, the Met Office's amber), issue times, required credits and links. Met Office warnings name the NI counties affected; when they don't, all six are shown.

## 2026-12-21 · This week on the island
**Context:** The live pages each keep their own record, but nobody comes back every day. A weekly digest gives a reason to return and something to share.
**Decision:** `pipelines/weekly.py` runs inside the 15-minute workflow; the first run after 06:00 Irish time on Monday writes last Monday-to-Sunday as `data/weekly/<year>-W<week>.json` (electricity, trains, air, rivers), and that run commits it with the daily archive. Plain sentences written from fixed templates, no AI text, so every number traces back to a tile's record. A section is left out (and named as left out) when its record holds fewer than four days of the week. Shown as a page with past weeks and as a strip at the top of the home page.

## 2026-12-21 · Fewer children: school intake against births
**Context:** Ralph's earlier one-off page on falling Northern Ireland primary enrolment used hand-copied numbers. The all-island version needs a pipeline, and Ireland publishes the same kind of data.
**Decision:** A "bigger picture" tile. `pipelines/fewer_children.py` reads every Department of Education (NI) school-level census file since 2009/10 and NISRA's births by council, and builds P1 intake, year groups, school sizes, approved vs actual places, and an outlook from births already registered (two birth years per class, scaled by each area's recent intake-to-births ratio). Runs monthly; the files change once a year. Schools that closed before 2014 are mapped from the old 26 councils to the 11 new ones.
**Ireland:** national figures from the CSO (Junior Infants and every class since 1999/2000, schools by size, births final to the latest year plus the newest provisional year) in `pipelines/fewer_children_ie.py`. Junior Infants is best predicted by the same two birth years as NI's P1 (checked against 2005-2025). Counties come from the Department of Education's per-school files, which break enrolment down by class only from 2020/21. gov.ie's website refuses automated requests (CloudFront 403), so the files' assets.gov.ie addresses are listed in `DE_FILES` in `pipelines/fewer_children_ie.py` and each new year's link is added by hand. Those files changed how they count classes in 2025/26 (special-class pupils spread across classes, +4.6% Junior Infants), so each county's figures are its share of the per-school total scaled to the CSO national figure for that year. The cross-area comparison uses the same window for everyone: change since 2020/21, then the outlook.
**Empty places:** approved enrolment minus actual enrolment, because DE's own available-places column is suppressed for between 25 and 324 schools depending on the year, so its totals can't be compared over time. This gives about 32,300 empty places in 2025/26 (1 in 6), not the 1 in 9 in the earlier one-off page.

## 2026-12-21 · Naming: "... now" for live views, plain names for stories
**Context:** Most tiles are called "X now", but Wasted wind and Data gaps aren't. Renaming Wasted wind would hide its finding (Northern Ireland turns away nearly twice Ireland's share of wind) and break shared links.
**Decision:** Tiles that refresh through the day are named "X now" (Carbon, Trains, Air, Rivers). Stories and analysis built on history get a short descriptive name (Wasted wind, Data gaps). The home page groups them as "Right now" and "The bigger picture". The live wind share moved from Wasted wind to Carbon now, so Wasted wind is purely monthly history; its data still lives in `data/wasted-wind/live.json`, written by the same pipeline.

## 2026-12-21 · The live site stores the data between runs; one archive commit a day
**Context:** Committing every 15-minute snapshot made about 100 commits a day, growing the repo by 1-3 MB a day (heading for GitHub's recommended 1 GB in a year or two). Hosting and Actions are free for a public repo either way; size was the only risk.
**Decision:** Each run reads the last published data back from irelandnow.org (`pipelines/state.py restore`), refreshes it, stamps it, and publishes. Git gets one `data: daily archive` commit a day, plus a safety commit whenever a run can't publish. Whichever copy (live or repo) has the newer stamp wins, so a safety commit is never overwritten. If the live site can't be read, the run stops without publishing. Air quality moved into the same workflow (fetched once an hour from :35) and its separate workflow was removed.
**Trade-off:** Git history now holds daily rather than 15-minute versions of the live files; the CSV history files themselves still keep every reading. If GitHub Pages loses the site and the repo is a day old, up to a day of readings could be lost.

## 2026-12-21 · Carbon now: how clean the electricity is, north and south
**Context:** Carbon intensity apps for these islands (e.g. the GB Carbon Intensity API) cover Great Britain only. Northern Ireland is on the all-island grid, so GB figures are wrong for NI. EirGrid's Smart Grid Dashboard publishes CO2 intensity for Ireland, NI and all-island, but only shows today.
**Decision:** Every 15 minutes, read CO2 intensity for each region from the dashboard's chart endpoint, keep it in monthly CSVs, and show: now, how it ranks against the past week, today's line north vs south, and the hours that have usually been greenest over the past week. If the dashboard's wind and demand forecasts are available, show the coming hours' expected wind share as a hint of what's ahead.
**Limits:** Unofficial endpoint, so best-effort. The "greenest hours" are past patterns, not a forecast; the page says so.

## 2026-12-21 · Rivers moved in; site published by GitHub Actions
**Context:** Rivers now lived in its own repo with its own look. It keeps a ~2 MB rolling history and ~380 RSS feeds that change every 15 minutes, which would bloat git if committed (~50 MB a day).
**Decision:** Move the rivers page to `/tiles/rivers-now/`, restyled to the site's fonts, colours, light/dark modes and security policy (GoatCounter analytics kept for this page). Switch Pages to deploy from GitHub Actions: one 15-minute workflow refreshes wind, trains and rivers, commits the small data files, restores the rivers rolling history from the live site, and publishes the whole site. The site is only published after a successful river refresh, so the rivers history is never lost.
**Trade-off:** Air quality and monthly dispatch-down data go live with the next 15-minute run rather than instantly. Fewer, larger deploys instead of one per data commit.

## 2026-12-21 · Air now: one map, one index, both sides of the border
**Context:** Ireland (EPA AQIH) and Northern Ireland (UK DAQI) each publish air quality on their own sites with different indexes. EPA's open API refuses automated requests from GitHub, and airquality.ie loads data through internal scripts with an embedded key, which isn't a published API.
**Decision:** Ireland's readings come from the European Environment Agency's up-to-date download service (EPA data, CC BY 4.0); NI's from the UK-AIR Sensor Observation Service API (OGL). Every station is rated on the European Air Quality Index (hourly PM2.5, PM10, NO2, O3, SO2; worst pollutant sets the band), designed for cross-border comparison. Hourly run; only the latest block of each EEA file is fetched using HTTP range requests (~100 KB instead of ~460 KB per file).
**Colours:** a single-hue purple ramp (ordinal, validated light and dark), avoiding the blue/orange used for Ireland/NI.
**Limits:** NI coverage is the 7 national-network stations; DAERA's council sites aren't in an open live feed. EEA doesn't document the timezone of its timestamps; treated as UTC, which matches UK-AIR's times for the same hour.

## 2026-12-21 · Security hardening
**Context:** Static site, no backend, logins or user data, so the main risks are account takeover, supply chain, and untrusted text from upstream feeds.
**Decision:**
- Content-Security-Policy on every page: scripts only from this site, data only from this site, map tiles only from OpenStreetMap, fonts only from Google Fonts. Inline scripts moved into files so `script-src 'self'` holds.
- Leaflet self-hosted in `assets/vendor/leaflet/` (BSD-2 licence included) instead of a CDN.
- GitHub Actions pinned to commit SHAs; `openpyxl` pinned; Dependabot proposes monthly action updates.
- Feed text (train names, stations) is escaped before display.
**Owner actions:** 2FA (passkey) on GitHub, Cloudflare and the registrar; registrar lock and auto-renew; DNSSEC; branch protection on `main` (block force-push and deletion).

## 2026-12-21 · Custom domain irelandnow.org
**Context:** irelandnow.ie was taken; .org was available and suits a non-commercial open-data site. (.eu needs EU citizenship or residence.)
**Decision:** Serve the site at irelandnow.org via GitHub Pages, DNS on Cloudflare set to DNS only so GitHub can issue the HTTPS certificate. Pages carry canonical and social preview tags.

## 2026-12-21 · Refresh every 15 minutes
**Context:** 30-minute snapshots miss short delays, and EirGrid's data is in 15-minute steps.
**Decision:** Run the live refresh at :07, :22, :37 and :52. GitHub's scheduler can start runs late at busy times, so pages say "roughly".
**Trade-off:** About 96 data commits a day. If repo size becomes a problem, move the history files to a separate data branch.

## 2026-12-21 · Filter ghost trains; OpenStreetMap tiles
**Context:** Irish Rail's feed listed some trains as running before their scheduled departure, with phantom positions and lateness of 5-8 hours (e.g. the 07:50 Waterford shown 497 min late at 06:28). Separately, CARTO basemaps started requiring an API key.
**Decision:** Drop any "running" train scheduled to depart more than 15 minutes later today, and any lateness over 240 minutes; excluded trains are listed in `live.json` under `excluded` for transparency. Switch the map to OpenStreetMap's standard tiles, greyed out (and inverted in dark mode) so the markers stand out.
**Note:** Ghost trains on the morning of 21 Dec slightly inflate that day's late counts in the snapshot history.

## 2026-12-21 · Live wind moved to the dashboard's current endpoint
**Context:** The older Smart Grid Dashboard endpoint now returns 503, so live wind had never loaded. The dashboard's current chart endpoint publishes wind and demand per region, but total generation only all-island.
**Decision:** Show live wind as a share of demand, as EirGrid's dashboard does. Each run writes `data/wasted-wind/live-status.json` so feed failures are visible without the Action logs.

## 2026-12-21 · Trains: a punctuality record, not a departures board
**Context:** Departure boards already exist (Irish Rail, Translink, Train Times NI). The NI Railways feed on OpenDataNI returned 503 errors on every check, and Translink's fallback host is a private web app with no documented data.
**Decision:** Snapshot every running Irish Rail train every 30 minutes; show who is late now on a map, and build a day-by-day punctuality record that isn't published anywhere else. NI is shown as a gap, with a daily automatic check that records when the feed returns.
**Why:** The history is the unique asset, and it fits the scheduled, static architecture. "Late" is 5+ minutes, stated on the page.
**Limits:** Snapshots every 30 minutes can miss short delays; Irish Rail's lateness is its own estimate, and Dundalk–Belfast often shows scheduled times only.

## 2026-12-20 · Monthly history from SONI's workbook, not hand-curated figures
**Context:** The first version showed one hand-typed annual figure. EirGrid and SONI publish a monthly dispatch-down workbook (wind and solar, IE/NI/all-island, constraints vs curtailment) from 2018.
**Decision:** A monthly GitHub Action downloads the workbook, archives it in `data/raw/`, and parses the "DD Summary" sheet into `monthly.json`. The page leads with this year's figures and a constraints-vs-curtailment split.
**Why:** No manual updates, full provenance, and the split explains *why* NI loses more (local network constraints), which is the story.

## 2026-12-20 · Blue for Ireland, orange for Northern Ireland
**Context:** The original green/orange pair failed a colour-blindness check (protan ΔE 4.9).
**Decision:** Blue and orange, validated in light and dark mode, plus direct line labels so colour is never the only cue.

## 2026-12-20 · Lead with Wasted Wind, not a generic grid dashboard
**Context:** Live grid views already exist (EirGrid's own dashboard, Electricity Maps, hobby apps). GB carbon apps don't cover Northern Ireland.
**Decision:** Make the first tile about dispatch-down, where Northern Ireland's share is nearly double Ireland's.
**Why:** A story nobody else tells plainly beats a copy of an official dashboard.

## 2026-12-20 · All-island framing
**Context:** Most open data products stop at the border.
**Decision:** Every tile shows Ireland and Northern Ireland side by side where data allows, and gaps are published rather than hidden.
**Why:** It's the differentiator, and the gaps are content in their own right.

## 2026-12-20 · Static site, data committed to git
**Context:** Need near-zero cost and no servers.
**Decision:** GitHub Actions fetch data on a schedule and commit small JSON files; GitHub Pages serves static pages.
**Why:** Free, transparent, and git history doubles as a data archive.

## 24 December 2026: trains on the area pages

**Decision:** each county and council page has a Trains card: station stops today (yesterday until
today has ten) that were 5 or more minutes late, with the worst-affected station.
**Why:** area pages are the front door (PRODUCT.md) and had no trains. The live feed gives a train's
position only, so `pipelines/train_stops.py` follows each train through Irish Rail's train movements
and places each station in its area by its coordinates. One row per station per day is kept.
**Limits:** Northern Ireland has only the Enterprise (NI Railways has no open live feed we can use).
A journey that starts and ends between two runs is missed. No cancellations.

## 1 January 2027: Bikes now, launched with a short record

**Decision:** a live page for Dublin and Belfast bike share stations, saying plainly that its record is new.
Rankings and the hour-of-day chart stay hidden until there are 7 days of readings.
**Why:** apps show where a bike is now; the record of which stations run empty or full is the part they don't.
**Not used:** the TFI Bikes app's private service (Cork, Galway, Limerick, Waterford): it needs a key we were not given.

- 2 January 2027: availability per source on /status/: share of 15-minute checks with data inside the status page's age limit, outages counted from the last reading, our own missed runs left out, buses per operator, from 1 January (1 to 2 January filled from the run logs). See pipelines/availability.py.
