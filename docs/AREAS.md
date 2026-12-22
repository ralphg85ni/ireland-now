# Your area now: how it works and how to add to it

Every county and council on the island (37 areas) has a page at `/area/<id>/`, built from cards.
Each card comes from one module, and every module follows the same format, so adding a dataset to
all 37 pages is one small module and one line of configuration.

## The parts

| File | What it is |
|---|---|
| `data/areas/registry.json` | The 37 areas: id, name, side of the border, council or county, traditional counties (for NI councils), population, bounding box. Built by `tools/areas/build_registry.py`. |
| `data/areas/shapes.json` | Simplified outlines used to place points in areas and draw the locator map: Ireland's counties from Tailte Éireann (OSi, CC BY 4.0), NI's councils from OSNI (© OSNI, Open Government Licence). |
| `data/areas/modules.json` | Which cards appear, in which group and order. `static` cards are built by a pipeline; `live` cards are filled in the browser (weather warnings). |
| `pipelines/area_cards/<id>.py` | One module per card, with `build(ctx)`. |
| `pipelines/areas.py` | The assembler: runs every module, writes one JSON file per area and one page per area into the built site, every 15 minutes. |
| `area/_template.html`, `area/page.js`, `area/area.css` | The page every area shares. |

## The card format

`build(ctx)` returns `{area_id: card}` for all 37 areas. A card is:

```json
{
  "headline": "One sentence that answers the question for this area.",
  "value": "3", "unit": "of 12 gauges high",
  "severity": "none | low | high",
  "detail": ["An extra sentence, if it helps."],
  "link": "tiles/rivers-now/",
  "facts": {"gauges": 12, "high_or_above": 3}
}
```

or, where the data doesn't exist for that area, `{"missing": "Why, in one sentence.", "link": "tiles/data-gaps/"}`,
or, where the figure isn't local to the area, a one-line note: `{"note": true, "headline": "…", "link": "…", "facts": {…}}`.
Notes sit in a list under the group's cards and never raise a flag.

- `headline` is required and should add to `value`, not repeat it.
- `severity` drives the colour at the top of the card and the flags on the list of areas: use
  `high` sparingly, for something a resident would want to know today.
- `facts` holds the numbers behind the card. It's what any written narrative is allowed to use,
  and what its number check compares against.

`ctx` gives `registry`, `area_of(lat, lon)` (which area a point is in; coastal points snap to the
nearest area within 8 km), `site` (the built site folder) and `data` (the repo's data folder).

## Adding a dataset

1. Write `pipelines/area_cards/<id>.py` with `build(ctx)` returning a card or a `missing` note for
   every area.
2. Add `{"id": "<id>", "title": "...", "kind": "static"}` to a group in `data/areas/modules.json`.
3. Run `python pipelines/areas.py SOME_FOLDER` locally to check, then push. A module that fails is
   reported and left out; it never stops the other cards.

## Rules of thumb

- Both sides of the border get a card. If one side isn't published openly, say so in `missing`
  and link to the data gaps page; don't leave the card out.
- Example of the note rule: `climate_month` is a card for Ireland's counties (their own rain gauges) and a note for NI councils (NI as a whole).
- A card is for something local: the area's own figure, or its rank among areas. A figure that's the same
  for a whole side of the border, or borrowed from somewhere else, is a note.
- Use the area's own figures where they exist; label anything borrowed (a nearest station, a
  whole-of-NI figure) as such, and never let a neighbour's reading raise this area's severity to high.
- Keep the same sources and licences as the full page the card links to.
