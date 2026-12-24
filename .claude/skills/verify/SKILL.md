---
name: verify
description: Check a change to Ireland Now works before it reaches main and after it goes live. Use after any change to pages, scripts, pipelines or workflows.
---

# Verify a change

Code changes go on a `work/<name>` branch and reach `main` only when everything below passes.
Never force-push `main`. Read docs/PRODUCT.md for what a good page looks like.

## 1. Run the checks locally

From the repo root (needs pytest and pandas, as pinned in .github/workflows/checks.yml, and
Playwright):

```bash
git ls-files '*.py' | xargs python -m py_compile
for f in $(git ls-files '*.js' '*.cjs'); do node --check "$f" || exit 1; done
python tools/qa/pages.py
python -m pytest -q tests
OUT=$(mktemp -d)/site && tools/qa/build_local.sh "$OUT"
python -m http.server 8080 --directory "$OUT" >/dev/null 2>&1 &
SERVER=$!; sleep 2
node tests/browser.cjs http://localhost:8080
kill $SERVER
```

## 2. Look at what changed

Passing tests don't show a page is readable. Screenshot each changed page at phone width (390px)
and desktop, in light and dark, and look at them. Try the controls: sort, toggles, tooltips, and a
tap on touch. A build from the repo has no live-only data, so say which parts couldn't be seen.

## 3. Check the figures

- Parts add up to totals (county rows to the all-island figure, status columns to the count).
- Pick a few figures, including one north and one south, and trace each back to the pipeline's
  JSON and, where possible, the source feed.
- Missing or stale data shows as missing, not as zero.
- Read the headline sentence: is it fair on the data behind it (sample size, time of day, coverage)?

## 4. Confirm it live

Push the branch and wait for **Checks** to pass, then merge. Then confirm, for the merged commit:
**Refresh and deploy** succeeded, **Live smoke test** succeeded, **Checks** on main succeeded.
Dispatch with:

```bash
gh api -X POST repos/ralphg85ni/ireland-now/actions/workflows/refresh.yml/dispatches -f ref=main
```

A sandbox may not be able to reach irelandnow.org; the smoke test is then the live check.

## Report

Say what was checked, what couldn't be, and anything that failed. Don't call a change live until
step 4 has passed.
