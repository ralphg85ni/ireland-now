# Roadmap

## Now
- Wasted wind: monthly dispatch-down north vs south since 2018, constraints vs curtailment (live wind share now sits on Carbon now).
- Data gaps: running list of open vs missing datasets across the border.
- Rivers now: every OPW gauge against its own history, rain, forecasts, warnings, RSS alerts and flood days since 1990 (moved in from its own repo).
- Fewer children: primary intake against births, NI by council since 2009/10 and Ireland by county since 2020/21 (nationally since 2009/10), with an outlook from births.
- Warnings now: Met Éireann and Met Office warnings live on one 32-county map, via a Cloudflare Worker.
- This week on the island: an automatic Monday summary of electricity, trains, air and rivers.
- Carbon now: CO2 intensity of electricity in Ireland, NI and all-island every 15 minutes, with the usually greenest hours.
- Air now: every station north and south on one map, rated on the European Air Quality Index, hourly.
- Trains now: live delays map and a 30-day punctuality record for Irish Rail; NI feed checked daily.

## Next
- Warnings history: backfill Met Éireann's archive since 2012 into warning days by county, type and level.
- Shared events record (warnings, high rivers, poor air, record wind) keyed by county; then a Storm file story per named storm.
- This week on the island: add wind and air history once they hold a few weeks; an RSS feed and ready-to-post text if wanted.
- Fewer children: each autumn, add the new Department of Education per-school file link in `pipelines/fewer_children_ie.py` (gov.ie blocks automated discovery).
- Wasted wind: solar dispatch-down view (already in the data), and a 'what that energy could have powered' explainer.
- Trains now: add Northern Ireland when its open feed returns; a monthly punctuality write-up once a full month is recorded.
- Lightweight, cookie-free analytics so each tile can report its usage.

## Later
- Warnings now: warning days per county since 2012 from Met Éireann's archive (CC BY 4.0); NI has no open archive.
- Carbon now: a proper greenest-time forecast once a few weeks of history exist (wind forecast plus past intensity).
- Air now: add DAERA's council monitoring sites if an open live feed appears; a winter solid-fuel smoke story from the hourly history.
- Rivers now: add Northern Ireland if DfI Rivers opens a live feed.
- A short write-up per tile: what it shows, who it's for, what I learned.

## Measures of success
- Visits and returning visitors per tile.
- Mentions or reuse (links, journalists, public bodies).
- Data gaps closed after being highlighted.
