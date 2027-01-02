"""Area card modules for Your area now.

Each module has build(ctx) -> dict mapping area id to a card, or to {"missing": "<reason>"},
or {"skip": True} for no card at all.
A card:
  {
    "headline": "One sentence that answers the question for this area.",   (required)
    "value": "3", "unit": "gauges high",          key figure shown large (optional)
    "severity": "none" | "low" | "high",           how much it matters right now (optional)
    "detail": ["Extra sentence.", ...],            (optional)
    "link": "tiles/rivers-now/",                   the full page (optional)
    "facts": {...}                                 the numbers behind it, for narrative and checks
  }
ctx gives: registry (list of areas), area_of(lat, lon), site (built site folder), data (repo data folder).
To add a module: write pipelines/area_cards/<name>.py with build(ctx), and add it to data/areas/modules.json.
"""
