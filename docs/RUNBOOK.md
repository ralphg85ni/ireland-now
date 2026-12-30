# Runbook: what to do when something breaks

For the person (or Claude session) keeping Ireland Now running. Each entry: what you see, what to
check, what to do. Why things are built this way is in DECISIONS.md.

## How it runs, in one paragraph

A Cloudflare Worker (`irelandnow-refresh-timer`) starts **Refresh and deploy** every 15 minutes
(GitHub's own schedule is an hourly fallback at :44). Each run reads the last published data back from
the live site, refreshes each source (a source that fails keeps its last good data), checks the new
data against sanity limits, rebuilds rivers and the area pages, and publishes to GitHub Pages only if
rivers refreshed. Data is archived to git once a day. Live warnings come from a second Worker
(`irelandnow-api`, api.irelandnow.org). Monthly and weekly jobs: **Last month vs normal**, **Dispatch
down**, **Fewer children**, and two Claude scheduled tasks (weekly narrative, monthly accuracy check)
that only ever open pull requests.

## Where to look first

https://irelandnow.org/status/ shows every live source's newest reading against its limit, and when
the site last updated. Alert emails from `monitor@irelandnow.org` come from the refresh-timer Worker
(site not updating for 75+ minutes, or the homepage or warnings API not answering).

## Starting a run by hand

GitHub → Actions → the workflow → Run workflow (branch main). From a Claude session:
`gh api -X POST repos/Ralphg85ni/ireland-now/actions/workflows/refresh.yml/dispatches -f ref=main`.

---

## A source is stale ("newest reading is N h old")

The **Check every source is fresh** step failed. Notifications come once when a source goes stale and
once a day later; in between, runs pass with a warning.

- **Which source?** The error line names it: wind, carbon (both EirGrid/SONI), trains (Irish Rail),
  air (EEA and UK-AIR), ev (TII's Data Exchange Platform),
  buses (NTA; not checked until its first data arrives).
- **Is it them or us?** Open the run log for that source's step. An empty answer, a timeout or HTTP 5xx
  is them: wait. EirGrid's Smart Grid Dashboard has had outages of several hours (21 Dec 2026). The
  pages already say how old their data is.
- **Their format changed?** The step fails with a KeyError or similar, or the **Sanity limits** step
  rejects it (below). Fix the pipeline in `pipelines/`, run the tests, push.

## Air now: one side "couldn't be fetched"

`air_ireland` or `air_northern_ireland` is stale in the freshness check, and the Air now page says that
side's readings couldn't be fetched. Each side keeps its last good stations (`data/air-now/stations-IE.json`,
`stations-NI.json`), shown as having no recent reading, while the other side carries on.
- The Air now step's log says why (`ireland failed: HTTP Error 403: Forbidden` from 23 Dec 2026 at about
  midday: the European Environment Agency's download service refusing our requests).
- Their outage: wait. The EEA's AQ Portal showed a "temporary service disruption" notice at the time
  (aqportal.discomap.eea.europa.eu), with no fix date. Ireland updates by itself once it's back.
- EPA Ireland's own API (data.epa.ie/air/api/v1, CC BY 4.0) isn't a fallback for now: on 24 Dec 2026 every
  request, even its documentation, got an Azure WAF browser (JavaScript) challenge. Don't work around it;
  if the EEA outage lasts, ask the EPA's open data team whether scripted access is intended.
- While stale, the freshness check fails once when the side passes its limit and once a day after
  (two runs each time); the site still publishes.

## Buses now isn't updating

- **"NTA_API_KEY isn't set" or HTTP 401/403:** the repository secret `NTA_API_KEY` is missing or
  wrong. Settings → Secrets and variables → Actions → update it with the primary key from
  developer.nationaltransport.ie. Never put the key in a file or a chat.
- **HTTP 429:** we're over the NTA's limit (one call a minute per key). Each run calls once; check
  nothing else is using the same key.
- **The first log line** ("feed: … entities …") describes the feed's shape each run. If trips stop
  having `route_id` or stop updates stop having `stop_id`, the NTA changed the format: buses fall back
  to each route's main county, and `pipelines/buses_now.py` needs a look.
- **Timetable rebuild failed:** the step keeps the earlier `network.json`. To force a rebuild, delete
  it from the live data (or locally) and start a run.

## EV chargers now looks wrong

- **Stale:** TII's endpoint (`https://dxp.tii.ie/ocpi/dynamic`) is down or rate-limiting us. The step
  keeps the last good data. TII says it applies rate limits to "excessive polling"; every 15 minutes
  is well inside normal use, but if they block us, contact AFIRdata@tii.ie.
- **Chargers "not in the site list" climbing:** the site list (`data/ev-now/sites.json`) rebuilds
  once a day. To force it, delete that file and start a run by hand.
- **A big jump in out of order:** usually one operator's whole network reporting a fault. The
  operator table on the page shows which. It's real data, not ours to fix.
- **Rejected by the sanity limits:** fewer than half as many chargers as last run, or counts that
  don't add up. Check the feed by hand before loosening anything.

## "New data failed the sanity limits, so the last good copy is kept"

`pipelines/sanity.py` rejected a source's new files and put the last good copy back. The site is fine.

- Read the reason in the line (a value out of range, time going backwards, stations collapsing).
- **A real but unusual value** (the limits are too tight): loosen that rule in `sanity.py` and add a
  test in `tests/test_sanity.py`. Example: air monitors report small negatives around zero.
- **A broken or changed feed**: fix the pipeline. Until then the source stays on its last good data
  and goes stale, which the freshness check will report.

## "Rivers refresh failed, so nothing was published"

Nothing deploys without a good river refresh (so the river history is never replaced by a partial copy).

- "Could not read the river history": the live site couldn't be read (GitHub Pages down, or the site
  was replaced). Check irelandnow.org/tiles/rivers-now/history.json loads. If the history is truly lost,
  run Refresh and deploy by hand with **First run** ticked: it restarts from the seed history.
- An OPW error: waterlevel.ie is down or changed. Wait, or fix `pipelines/rivers/`.

## Live pages update only about once an hour

The refresh timer has stopped and GitHub's hourly fallback is running.

- Actions → Refresh and deploy: recent runs show event `schedule` instead of `workflow_dispatch`.
- Cloudflare → Workers → `irelandnow-refresh-timer` → Logs. `HTTP 401`: the GitHub token expired
  (it was made on 23 Dec 2026 for one year; a reminder is set for 1 Dec 2027). `HTTP 403/404`: the token
  lost "Actions: Read and write" on ireland-now. Regenerate it and replace the **Secret** `GITHUB_TOKEN`.
  No log lines at all: the cron trigger is missing (Settings → Trigger events: `7,22,37,52 * * * *`).
  Full steps: `workers/refresh-timer/README.md`.

## Warnings now is empty or says it can't reach the warnings

- Open https://api.irelandnow.org/warnings. Error 1101 or 5xx: the Worker is broken; Cloudflare →
  Workers → `irelandnow-api` → Logs. Redeploy `workers/warnings/worker.js` (dashboard: Edit code, paste,
  Deploy).
- The JSON loads but `sources` shows one side `ok: false`: Met Éireann or the Met Office feed is down
  or changed; the page says which side. The Met Office licence requires its warnings to be shown in
  near real time (within 10 minutes), so if its side is down for long, the page must not show old ones
  (the Worker keeps its last good copy for at most 7 minutes, then drops it).

## Every run stops at "Restore data from the live site"

Each run first reads the last published data back from the live site (`pipelines/state.py`). It is
deliberately strict: if the live site answers with errors, or any file comes back damaged, the run
stops and changes nothing, rather than build on half-restored data. A live site that's simply gone
(every page 404) is fine: the run carries on from the copy in git.

Tested on 24 Dec 2026 against a fake live site:

| Live site | What happens | Data |
|---|---|---|
| Gone (404 everywhere) | Carries on from the copy in git | Loses up to a day (back to the last daily archive) |
| Broken (503) | Run stops; nothing published | Unchanged |
| A file damaged | Run stops; nothing restored | Unchanged |

If it keeps stopping (the outside check emails you once the site is 75 minutes old):

1. Open https://irelandnow.org/data/state-stamp.json in a browser. If it loads, the problem was
   passing: start a run by hand and see if the next one works.
2. If the site itself is broken, a fresh publish usually fixes it, but every run stops before
   publishing. Start a **recovery run**: Actions → Refresh and deploy → Run workflow → tick
   **skip_restore** → Run. It builds from the copy in git and republishes. Rolling data (the
   last day of 15-minute readings, today's bus cancellations, the EV out-of-order record since the
   last archive) goes back to the last daily archive; history files in git are kept.
3. Untick it afterwards: it's a one-run setting, and timer runs never use it.

## Secrets and keys

Values are never in this repository (GitHub push protection blocks them) and never in chat. This
lists only what each is for and where it lives; recovery codes for the accounts belong in a
password manager, not here.

| Name | What it's for | Stored in | Expires | To replace |
|---|---|---|---|---|
| `GITHUB_TOKEN` (fine-grained token, Actions read and write on this repo only) | The refresh timer starting runs | Cloudflare → `irelandnow-refresh-timer` → Settings → Variables and Secrets (as a Secret) | Yearly; next by 23 Dec 2027 (reminder set for 1 Dec) | Create a new token with the same single permission, paste it over the old one, delete the old token on GitHub |
| `NTA_API_KEY` | Buses now (NTA live feeds) | GitHub → Settings → Secrets and variables → Actions | No expiry stated | Use the secondary key from developer.nationaltransport.ie, or regenerate; update the secret |
| `TRANSLINK_API_KEY` (when issued) | NI trains and buses | Same place as `NTA_API_KEY` | Per Translink's terms | As above |
| `ALERT_EMAIL` binding and `ALERT_TO` | Outside-check alert emails | Cloudflare → `irelandnow-refresh-timer` → Settings | n/a | Re-add if the Worker is recreated |
| `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID` (if set) | Deploying the warnings Worker from GitHub (`deploy-worker.yml`) | GitHub Actions secrets | As created | New token from the "Edit Cloudflare Workers" template; update the secret; delete the old token |

If a key leaks: revoke it at its source first (GitHub, NTA, Translink, Cloudflare), then replace it
here. A leaked key in a commit stays in git history, so revoking is the fix, not deleting the commit.

## Checks are red (on a push or pull request)

Something that reached `main` breaks a test, a page rule or a page. The site still publishes.
Code changes go to a `work/…` branch first, and reach `main` only when Checks pass there; data
commits from the refresh go straight to `main`.

- Open the run: the failing step says which. `pages.py` lists the page and the rule (a missing
  security policy, credit or GoatCounter tag (the counter script is self-hosted in
  `assets/vendor/goatcounter/`, so no page loads a script from another site); a broken local link; a script from another site).
  `pytest` names the test. The browser step lists pages with script errors.
- Fix it and push. If the change is wrong rather than broken, revert it: `git revert <commit>`.
  Never force-push `main` (once the `main` ruleset is set, GitHub blocks it).

## Live smoke test is red

Visitors see a broken page right now.

- The log lists each page: a script error, a page stuck on "Loading…" or "couldn't be loaded", or a
  table that should have rows and doesn't.
- If one source is down, its page may show a load error: check the freshness step first.
- If a code change caused it: `git revert` the commit and push; the next refresh publishes the fix
  (or start one by hand).

## A weekly narrative pull request looks wrong

It only publishes if merged. Close it to skip the week. If the narrative check itself let something
through (a cause, a prediction, a made-up number), add a rule or banned phrase to
`tools/narrative/check.py` and a test to `tests/test_narrative.py`.

## An accuracy check pull request shows figures that differ

- Compare every chart-read figure listed in the pull request with the image (page 2 of Met Éireann's
  monthly summary). A misread figure: fix it in `data/checks/claims/<month>.json`, rerun
  `python tools/checks/verify.py <month>`.
- A real difference: the claim's `note` should say why. If our data is wrong, fix the pipeline (not the
  claim) in a separate change, rebuild the month (`python pipelines/climate_month.py`), then rerun the
  check. Merge only when the page tells the truth, including about the difference.
- Met Éireann moved its bulletin: update the URL pattern in `docs/CHECKS.md`.

## Last month vs normal hasn't updated

- Actions → **Last month vs normal**: runs on the 2nd to 6th and every Monday. Met Éireann's daily
  files update monthly, in the first days of the month; rain gauges follow four to six weeks later.
- A station closed: rerun `python tools/climate/pick_stations.py <cache dir>` (slow: about 500 files)
  and commit `data/climate/stations.json`.

## A source changes its licence or terms

Pause that page's refresh (comment out its step), show a notice on the page, update `docs/DECISIONS.md`
and the page's credits. Sources and licences are listed on each page and in the About page.

## Things that renew

- **GitHub token** for the refresh timer: yearly, next by 23 Dec 2027 (reminder set).
- **irelandnow.org** domain: check auto-renew is on at the registrar.
- **Pinned versions** (actions by commit, wrangler, playwright, pytest, pandas): update deliberately,
  one at a time, and let Checks run.

## Where things are

| What | Where |
|---|---|
| Secrets | GitHub → Settings → Secrets (Cloudflare deploy, if set); Cloudflare → Worker → Settings → Variables and Secrets (`GITHUB_TOKEN`) |
| Scheduled Claude tasks | claude.ai → Scheduled tasks: weekly narrative (Mon 07:41), accuracy check (4th, 08:54), token reminder (1 Dec 2027) |
| Visitor counts | GoatCounter: irelandrivers.goatcounter.com |
| Email | hello@irelandnow.org (Cloudflare Email Routing) |

## Security housekeeping

- `.well-known/security.txt` expires on 20 December 2027: move the date on a year. Checks fail 30 days before.
- Python packages are installed with hashes (`pipelines/requirements-*.txt`): a new version needs a new hash.
- Workflows keep no token on disk; only the commit step is given it.
