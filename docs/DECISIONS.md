# Decision log

Short records of product and technical choices, newest first.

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
