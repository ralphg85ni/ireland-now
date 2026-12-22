"""Schools: children starting primary school, and the outlook from births already registered."""
import json


def build(ctx):
    d = json.loads((ctx.data / "fewer-children" / "data.json").read_text())["jurisdictions"]
    out = {}
    for area in ctx.registry:
        jur = d.get(area["jurisdiction"], {})
        a = jur.get("areas", {}).get(area["name"])
        if not a:
            out[area["id"]] = {"missing": "School intake figures aren't available for this area yet.", "link": "tiles/fewer-children/"}
            continue
        ys = a.get("years") or jur["years"]
        now, first = a["intake"][-1], a["intake"][0]
        ahead = a["outlook"]["intake"][-1] if a["outlook"]["intake"] else None
        cls = jur["entry_class"]
        since = (now / first - 1) * 100
        head = (f"About the same as in {ys[0]}" if abs(since) < 0.5
                else f"{abs(since):.0f}% {'fewer' if since < 0 else 'more'} than in {ys[0]}")
        detail = []
        if ahead:
            out_pct = (ahead / now - 1) * 100
            head += (f", and births already registered point {'down' if out_pct < 0 else 'up'} a further "
                     f"{abs(out_pct):.0f}% by {a['outlook']['years'][-1]} (about {round(ahead, -1):,.0f}).")
        else:
            head += "."
        small = a["small_schools"][-1]
        if small is not None and a["schools"][-1]:
            detail.append(f"{small} of {a['schools'][-1]} primary schools have fewer than {jur['small_threshold']} pupils.")
        out[area["id"]] = {"headline": head, "value": f"{now:,}", "unit": f"started {cls}, {ys[-1]}",
                           "severity": "none", "detail": detail, "link": "tiles/fewer-children/#" + area["jurisdiction"].lower() + "-" + area["id"],
                           "facts": {"entry_class": cls, "latest_year": ys[-1], "intake": now, "first_year": ys[0],
                                     "first_intake": first, "outlook_year": a["outlook"]["years"][-1] if ahead else None,
                                     "outlook_intake": ahead, "small_schools": small, "schools": a["schools"][-1]}}
    return out
