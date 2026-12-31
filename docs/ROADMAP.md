# Roadmap

Ireland Now is not meant to be a catalogue of open datasets. Its job is to answer questions people
on this island actually have, north and south together, and to say something no single publisher
can. This roadmap is organised around that.

## What makes it different

1. **One island, one scale.** Each public body publishes its own side of the border in its own
   format. Ireland Now does the harmonising (common indexes, county and council lookups, per-person
   rates) so north and south can be compared fairly. That work is the product.
2. **Memory.** Most live feeds forget. Ireland Now keeps a record nobody else keeps openly:
   punctuality checks, 15-minute carbon, every weather warning (the only open record for NI), air
   readings by the hour. The longer it runs, the more valuable it gets.
3. **Connections.** The insight is usually between datasets: wind turned away vs the price of
   electricity, warnings vs how high rivers rose, births vs school places. New data is only added
   when it connects to something already here.
4. **Answers, not tables.** Every page opens with a sentence that answers its question, then shows
   the evidence. Plain charts, both sides in the same colours everywhere (Ireland blue, NI orange).
5. **Honest gaps.** When data is open on one side and not the other, it's shown, not hidden.

## How a new idea gets in

Every candidate is scored 1 to 3 on six tests. It needs at least 13 of 18, and at least 2 on each of the first three.

| Test | Question |
|---|---|
| Question | Does it answer something people ask repeatedly, or decide something with? |
| Island | Is there a north-south comparison, or a gap worth showing? |
| Not done already | Is nobody already doing this well? If someone is, link to them instead. |
| Connection | Does it link to at least two things already on the site? |
| Memory | Does keeping its history create something new over time? |
| Feasible | Open licence, stable source, runs at no cost? |

## Good neighbours

Others already do some of this well. Ireland Now doesn't rebuild their work; it links to it and
takes a different angle.

| Who | What they do well | Ireland Now's angle instead |
|---|---|---|
| [Salmon of Data](https://salmonofdata.com/) | Grid operator views: NI and ROI electricity demand, generation, power stations, interconnector flows; all-island gas; NI elections | The household view: how clean is it now, when to charge, how much wind is turned away and what that costs. No generation or interconnector dashboards here. |
| [EirGrid Smart Grid Dashboard](https://www.smartgriddashboard.com/) | The official live grid figures | Keeps the history it doesn't, and explains it |
| [schoolnumbers.ie](https://www.schoolnumbers.ie/) | Every primary school in Ireland, school by school | The whole island and the outlook from births, by area, not by school |
| Official sites (waterlevel.ie, airquality.ie, met.ie, the Met Office) | The authoritative live source for each topic | Both sides on one scale, connected, with memory; always linking back to the source |
| [InterTradeIreland](https://intertradeireland.com/insights/trade-statistics) | Cross-border trade statistics | Not covered here; link to them |
| [CSO: Ireland and Northern Ireland regional comparison](https://www.cso.ie/en/releasesandpublications/fp/fp-inirec/irelandandnorthernireland-aregionaleconomiccomparison2023-2024/keyfindings/) | A yearly side-by-side of the two economies, including house price affordability | Local detail (county and council), kept current, connected to other pages |
| [FactCheckNI](https://factcheckni.org/articles/are-nis-hospital-waiting-lists-over-twice-as-long-as-they-are-in-ireland/), ESRI | Careful one-off comparisons of things like waiting lists | Learn from their caveats before any comparison of public services |
| [bout.](https://belfast-bus-live.belfastbuses.workers.dev) (unofficial) | Live Belfast Metro, Glider, Ulsterbus and Goldline buses on a map, with arrival times at your stop | No live bus map or stop times here. Ireland Now keeps the record instead: how reliable buses are, by area, over time |
| ESB, Zapmap, pumps.ie and similar apps | Live charge point and fuel price lookups, route planning | No charger finder here. EV chargers now shows the whole network at once and keeps the reliability record by county and operator that nobody publishes |

Before building anything new, check who already covers it.

## Scorecard

Scores 1 to 3. "Not done" scores 1 where someone already does it well, 2 where it's done in part
(once a year, one side only, or as a report), 3 where nobody does it.

| Idea | Question | Island | Not done | Connection | Memory | Feasible | Total | Verdict |
|---|---|---|---|---|---|---|---|---|
| Your area now (a page per county and council) | 3 | 3 | 3 | 3 | 2 | 3 | **17** | Now |
| Warnings history (Met Éireann since 2012; NI from our log) | 2 | 3 | 3 | 3 | 3 | 3 | **17** | Now |
| Storm file (each named storm, all sources) | 2 | 3 | 2 | 3 | 3 | 2 | **15** | Now |
| Bus reliability by area (Translink and NTA live feeds) | 3 | 3 | 2 | 3 | 3 | 2 | **16** | Building: Ireland first (NTA), NI when Translink grants access |
| Last month vs normal (temperature, rain, sunshine, both sides) | 2 | 2 | 2 | 3 | 3 | 2 | **14** | Built |
| Roads: lives lost north and south, by area | 2 | 3 | 3 | 2 | 3 | 2 | **15** | Next |
| Post-primary intake (Fewer children, next stage) | 2 | 3 | 3 | 3 | 1 | 3 | **15** | Next |
| Home affordability by county and council | 3 | 3 | 2 | 2 | 2 | 3 | **15** | Next |
| Greenest-time forecast (Carbon now) | 3 | 2 | 2 | 2 | 2 | 3 | **14** | Next |
| The cost of wasted wind (price vs dispatch-down) | 2 | 3 | 3 | 3 | 2 | 1 | **14** | Next, if the licence allows |
| Hospital waiting lists side by side | 3 | 3 | 2 | 1 | 2 | 2 | **13** | Later: hard to compare fairly |
| Wasted wind: solar, and what it could have powered | 1 | 3 | 3 | 2 | 1 | 3 | 13 | Out: fails Question; fold into the cost of wasted wind |
| Swimming now (bathing waters north and south: ratings, samples, warnings) | 3 | 3 | 2 | 2 | 2 | 2 | **14** | Next: build Mar-Apr, live for 22 May 2027 |
| Bus punctuality record | 2 | 1 | 3 | 2 | 3 | 2 | 13 | Out until NI has an open live feed |
| EV chargers now (live status and reliability record, TII feed) | 3 | 2 | 3 | 2 | 3 | 3 | **16** | Built (Ireland only; NI has no single feed) |
| Coasts: wave buoys and tide gauges | 1 | 2 | 1 | 2 | 2 | 3 | 11 | Out: fold wave heights into the Storm file |
| Fuel prices | 3 | 2 | 1 | 1 | 2 | 2 | 11 | Out: apps cover it; keep as a data gap row |
| Cross-border trade | 1 | 3 | 1 | 1 | 1 | 3 | 10 | Out: InterTradeIreland does it well |

Enablers aren't scored, because they exist to make the ideas above possible: the county and council
lookup, the shared events record, page analytics, data downloads, and per-area alerts.

## Now: make the site more than the sum of its pages (next 4 to 6 weeks)

- **Enablers.** The island-wide county and council lookup (26 counties; NI's 6 counties and 11
  councils); the shared events record (warnings, rivers high or above, poor air, record wind, bad
  days on the railway); cookie-free analytics on every page.
- **Your area now (17).** Built (prototype, Dec 2026): `/area/`, with cards for warnings, rivers, air, warnings history and schools, and one-line notes where a figure isn't local (electricity; air where there's no station). Kept low-key until every area has at least four local cards; how to add a card is in `docs/AREAS.md`. A page for every county and council: warnings in force, nearest rivers and
  air station, electricity right now, school intake trend, recent events. One place, everything that
  matters, both sides alike. Per-area RSS alerts follow from it.
- **Warnings history (17).** Built (Dec 2026) as an area card: warnings covering each county per year
  from Met Éireann's archive (2013–2025, CC BY 4.0), with rank of 26, a typical year and the commonest
  types; NI from Ireland Now's own log, a note until it holds a year. Next: a full page (by county,
  year and type) and warning days rather than warning counts.
- **Storm file (15).** First part built (Dec 2026): `/tiles/storms/` ranks every named storm since
  2015 by the counties Met Éireann put under red, orange or any warning, and becomes a live storm page
  (with a homepage banner) while orange or red warnings are in force, showing where the storm ranks
  alongside rivers, wind and trains. NI joins the ranking from our own log (21 Dec 2026). Part 2
  built (23 Dec 2026): each storm is recorded as it happens (`pipelines/storm_record.py`): every
  refresh while orange/red warnings are in force, counties under warnings both sides, rivers high,
  wind and trains, with each storm's peaks and when they happened, shown on the storms page. Next: peak gusts (Met
  Éireann observations); waves and storm surge (Marine Institute buoys and tide gauges); homes
  without power if ESB Networks and NIE Networks agree.
- **Written narrative (enabler).** Built: a weekly Claude-written read on the week, checked against the facts and approved before publishing (`docs/NARRATIVE.md`). Next: the same for each area page.
- **Data downloads (enabler).** Tidy, documented CSVs of every page's history under the same licences.

## Next: the following quarter

- **Last month vs normal (14).** Built (Dec 2026): `/tiles/last-month/`. Rescored Island 3→2 once
  the sources were checked: Met Éireann has dozens of long-record stations, but the Met Office's open
  station data in NI is only Armagh and Ballypatrick Forest (plus NI as a whole). Two layers: Met
  Éireann's 9 main stations with full normals and the Met Office files arrive in the first days of
  the month; ~70 rain gauges (up to three per county) arrive four to six weeks later and fill in the
  county map. Area card per county; NI councils get a note. Worth it mainly as a monthly, checkable
  news hook. Next: a line in the weekly summary; Armagh Observatory's own record (to 1796) for NI;
  a "this month so far" view if Met Éireann's hourly data allows.
- **Bus reliability by area (16).** From the live feeds (Translink's Transport Information API on
  OpenDataNI; the NTA's real-time feed for Dublin Bus, Bus Éireann and Go-Ahead), keep what nobody
  keeps openly: the share of buses running on time per council and county, this week against the
  past few months, north and south side by side, like Trains now. Gives NI council pages a local card.
  Before building: read Translink's fair-usage agreement (polling every 15 minutes and keeping a
  history), find out whether its real-time part needs a key, and check the NTA's own punctuality
  reports so this adds to them rather than repeats them.
- **Roads (15).** Lives lost on the roads north and south, year to date and by area, from the
  Garda's running count and PSNI and NISRA's monthly figures, with long-run context. Handled with
  care: counts and rates, no individual incidents.
- **Post-primary intake (15).** The primary dip reaching secondary schools, from the same census files.
- **Home affordability by area (15).** House prices and rents (CSO index, RTB; NI House Price Index,
  NI private rental index) against local earnings, by county and council. The CSO compares the two
  economies once a year at national level; this goes local and stays current, and feeds Your area now.
- **Greenest-time forecast (14).** Carbon now's "best time to charge" from wind forecasts plus the
  history kept so far.
- **The cost of wasted wind (14).** Wholesale price for the single market set against dispatch-down,
  north and south. Only if SEMO and SEMOpx's data licence allows republishing; otherwise out.

- **Swimming now (14).** Agreed 31 Dec 2026; replaces the earlier "bathing water each summer" idea.
  One all-island map of official bathing waters with annual ratings, summer samples and, for Ireland,
  current warnings (EPA open data, CC BY 4.0). NI: locations from OpenDataNI (OGL), ratings and sample
  tables from DAERA's website (OGL). No NI warnings feed found: link to DAERA and say plainly that no
  warning does not mean safe. A record, not a safety alerting service. Beaches.ie covers Ireland well,
  so the difference is the whole island. Confirmed blue-green algae sightings join it if DAERA confirms
  its algae map data may be reused. Build March and April, live before the season opens on 22 May.

## Later

- **Hospital waiting lists (13).** Strong question, but NI and Ireland count waits differently, as
  FactCheckNI and the ESRI have shown. Only worth doing if it can be compared fairly; revisit with
  their methods.
- **Kept on watch:** NI rail and bus live feeds (would bring Trains now north and make a bus
  punctuality record pass the Island test); DfI Rivers live data; DAERA council air sites; a winter
  smoke story from Air now's hourly history once a winter is recorded.

## Out, for now

Charge points, fuel prices, coasts on their own, cross-border trade, and solar
dispatch-down on its own: each either fails the Question or Not done test, or is better folded into
something above. Fuel prices may still earn a data gaps row if the UK's open fuel price data turns out to cover NI forecourts (to check); Ireland has no open equivalent.

## Keeping it healthy

- Each autumn: add the Department of Education's new per-school file link in
  `pipelines/fewer_children_ie.py` (gov.ie blocks automated discovery).
- Each spring: rebuild the river baselines; check every source's licence still holds.
- Retire or merge any page that isn't used after six months of analytics.
- A short write-up per page: what it shows, who it's for, what was learned.

## Measures of success

- Returning visitors and time on Your area now pages (is it useful, not just visited?).
- Reuse: links, journalists, councils or public bodies citing it; downloads of the data.
- Data gaps closed after being highlighted.
- Depth of memory: days of history held that nobody else publishes.
