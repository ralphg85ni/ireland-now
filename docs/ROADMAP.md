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

Every candidate is scored 1 to 3 on six tests; it needs at least 13 of 18 and must pass the first three.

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

Before building anything new, check who already covers it.

## Now: make the site more than the sum of its pages (next 4 to 6 weeks)

- **Shared foundations.**
  - A county and council lookup for the whole island (26 counties, NI's 6 counties and 11
    councils), so every dataset can be placed and compared.
  - A shared events record: warnings, rivers high or above, poor air, record wind, bad days on the
    railway; one row per event with where, when, how severe and the source.
  - Cookie-free page analytics on every page (GoatCounter, already on Rivers now), to learn what
    people use.
- **Your area now.** A page for every county and council pulling everything together: warnings in
  force, nearest rivers, nearest air station, electricity right now, school intake trend, and its
  recent events. This is the clearest expression of the product: one place, everything that
  matters, both sides of the border alike. It also gives each page a natural way in from search.
- **Warnings history.** Met Éireann's archive since April 2012 (CC BY 4.0) loaded into warning
  days by county, type and level: which counties get the most, whether red warnings are becoming
  more frequent, whether the season is shifting. NI's record builds from Ireland Now's own log.
- **Storm file.** For each named storm: warnings by county and level, how high rivers rose, wind
  generated and turned away, rail delays, side by side north and south. Built from the events
  record; first edition after the next named storm.
- **Open the harmonised data back up.** A data page with tidy, documented CSV downloads of every
  page's history, under the same licences. The harmonised island-wide data is a product in itself.

## Next: three themes with real depth (the following quarter)

### Energy: the household view of one grid
The island shares one electricity market. Grid operator views (generation, power stations,
interconnector flows) are already done well elsewhere (see Good neighbours), so Ireland Now stays
with what it means for people and for the climate.
- **The cost of wasted wind.** Wholesale price for the single market set against dispatch-down:
  when wind is turned away, what was the price, and what did it cost? (Source: SEMO and SEMOpx
  published market data; licence terms to confirm.)
- **Better greenest-time forecast** for Carbon now from wind forecasts plus the history kept so far.
- **Wasted wind, deeper:** solar dispatch-down (already in the data) and what the turned-away energy could have powered.

### Housing: the same question, two systems
- House prices (Ireland's CSO Residential Property Price Index monthly; NI House Price Index
  quarterly), rents (Ireland's RTB index; NI's private rental index), and new homes completed.
- Indexed to a common base so the two can be compared honestly, by county and council, with
  earnings for affordability.
- Connects to Fewer children (fewer young families, or fewer homes for them?) and Your area now.

### Public services: waiting and travel
- **Hospital waiting lists** north and south (NI Department of Health quarterly statistics;
  Ireland's NTPF monthly lists): waits by specialty, set side by side carefully and neutrally.
- **Buses.** Translink timetables (OpenDataNI) and the NTA's real-time feed (free registration) to
  bring buses, and with them Northern Ireland, into transport; NI Railways when its feed returns.
- **Schools, next stage.** Post-primary intake following the primary dip; births each month as an
  early signal.

## Later: ideas that pass the tests but wait their turn

- **Coasts and sea.** Wave buoys and tide gauges (Marine Institute, open) for storms; bathing water
  quality each summer (EPA and DAERA).
- **Climate, this month vs normal.** Temperature and rainfall against the long-term average at
  stations north and south (Met Éireann; Met Office station data).
- **Getting around on electricity.** Public charge points north and south, and whether coverage
  is keeping up with electric car registrations.
- **Fuel prices.** NI forecourt prices if the UK's open fuel price data covers them; Ireland has no
  equivalent, which is itself a data gap. (To check.)
- **Across the border.** Cross-border trade and travel (CSO and NISRA), from the Census on commuting.
- **Alerts.** Per-county RSS, and later email, for warnings and rivers.
- **Air now:** a winter solid-fuel smoke story from the hourly history; DAERA council sites if they
  open. **Rivers now:** NI if DfI Rivers opens a live feed. **Trains now:** NI when the feed returns.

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
