# Written narrative: editorial guide

Ireland Now's numbers come from pipelines. Some pages also carry a few paragraphs written with
Claude from those numbers. This guide is the brief for that writing, and the rules a draft must
pass before it can be published.

## How it works

1. The pipelines compute the facts (for the weekly summary: `data/weekly/<week>.json`).
2. A weekly Claude scheduled task reads the facts and this guide, and writes a draft to
   `data/weekly/<week>-narrative.json`.
3. `python tools/narrative/check.py data/weekly/<week>.json data/weekly/<week>-narrative.json`
   checks the draft. Every number in it must appear in the facts; length, tone and banned phrases
   are checked too. A draft that fails is rewritten once; if it fails again, no narrative is published
   that week and the page shows the plain summary as before.
4. A draft that passes is opened as a pull request. Ralph reads it and merges it to publish, or
   closes it. Nothing is published without that approval.
5. The page labels it: "Written with Claude from the figures below, checked automatically and
   reviewed before publishing."

## The brief

Write a short read on the week for someone on either side of the border who wants to know what
happened, in two to four short paragraphs (120 to 260 words in all).

- Use only the facts given. Every number must come from them, written in digits, exactly as given
  or rounded the same way. Don't work out new numbers (no new percentages, differences or totals).
- Lead with what was most notable, not in the order of the sections.
- Treat north and south evenly: same tone, same level of detail where the data allows.
- Say what happened, not why. No causes unless the facts state them, no predictions, no advice.
- No opinions on policy, politics, governments, companies or public bodies. No praise or blame.
- Plain, warm, precise English. Short sentences. No exclamation marks, no clichés ("a tale of two",
  "it's no surprise"), no "we" or "I".
- Where a section was left out for lack of data, don't mention it.
- Don't name individuals. Place names, rivers, stations and trains (by time and route) are fine.

## Output format

```json
{
  "week": "2026-W52",
  "paragraphs": ["...", "..."],
  "written_by": "Claude (scheduled task)",
  "written_utc": "2026-12-28T07:45:00+00:00"
}
```
