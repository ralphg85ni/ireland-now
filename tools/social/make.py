"""Rebuild the 1200x630 social preview images in assets/social/.
Run: pip install playwright && playwright install chromium && python tools/social/make.py
Fonts: Fraunces and Inter (SIL Open Font Licence), from Fontsource."""
import json
from pathlib import Path
from playwright.sync_api import sync_playwright
OG=Path(__file__).parent
REPO=Path(__file__).resolve().parents[2]
OUT=REPO/"assets/social"; OUT.mkdir(parents=True,exist_ok=True)

BASE="""<!doctype html><html><head><meta charset="utf-8"><style>
@font-face{font-family:F;src:url(fraunces-latin-600-normal.woff2);font-weight:600}
@font-face{font-family:I;src:url(inter-latin-400-normal.woff2);font-weight:400}
@font-face{font-family:I;src:url(inter-latin-500-normal.woff2);font-weight:500}
*{box-sizing:border-box;margin:0}
body{width:1200px;height:630px;background:#f7f6f2;color:#1c1f1d;font-family:I;position:relative;overflow:hidden}
.pad{position:absolute;inset:0;padding:64px 72px;display:flex;flex-direction:column}
.brand{font-family:F;font-weight:600;font-size:30px;display:flex;align-items:center;gap:14px}
.mark{width:14px;height:14px;border-radius:50%;background:#2f6fc0;box-shadow:20px 0 0 #c2571a}
.brand span{margin-left:22px}
h1{font-family:F;font-weight:600;font-size:76px;line-height:1.02;letter-spacing:-.5px;margin-top:38px}
.sub{font-size:30px;line-height:1.35;color:#5b625e;margin-top:22px;max-width:900px}
.foot{position:absolute;left:72px;right:72px;bottom:56px;display:flex;justify-content:space-between;align-items:center;font-size:24px;color:#5b625e}
.foot b{font-weight:500;color:#1c1f1d}
.pill{display:inline-block;font-size:22px;font-weight:500;padding:6px 16px;border-radius:999px}
.ie{background:#e3edf9;color:#2f6fc0}.ni{background:#f8e7de;color:#c2571a}
</style></head><body><div class="pad"><div class="brand"><div class="mark"></div><span>Ireland Now</span></div>%s</div>
<div class="foot"><b>irelandnow.org</b><div>%s</div></div></body></html>"""
PILLS='<span class="pill ie">Ireland</span>&nbsp;&nbsp;<span class="pill ni">Northern Ireland</span>'

def wind_chart():
    d=json.load(open(REPO/"data/wasted-wind/monthly.json"))
    ys=sorted(k for k in d["year_to_date"] if "wind" in d["year_to_date"][k])
    ie=[d["year_to_date"][y]["wind"]["IE"]["dd"] for y in ys]; ni=[d["year_to_date"][y]["wind"]["NI"]["dd"] for y in ys]
    W,H,l,r,t,b=540,300,48,112,14,34; top=30
    x=lambda i:l+i*(W-l-r)/(len(ys)-1); y=lambda v:t+(H-t-b)*(1-v/top)
    g="".join(f'<line x1="{l}" x2="{W-r}" y1="{y(v)}" y2="{y(v)}" stroke="#e2e0d8"/><text x="{l-10}" y="{y(v)+6}" text-anchor="end">{v}%</text>' for v in (0,10,20,30))
    path=lambda vs:" ".join(f"{'M' if i==0 else 'L'}{x(i):.1f},{y(v):.1f}" for i,v in enumerate(vs))
    ticks="".join(f'<text x="{x(i)}" y="{H-6}" text-anchor="middle">{ys[i]}</text>' for i in (0,len(ys)-1))
    end=lambda vs,lab,c:f'<circle cx="{x(len(vs)-1)}" cy="{y(vs[-1])}" r="6" fill="{c}"/><text x="{x(len(vs)-1)+12}" y="{y(vs[-1])+7}" style="fill:#1c1f1d;font-weight:500;font-size:20px">{lab} {vs[-1]:.0f}%</text>'
    return f'''<svg width="{W}" height="{H}" style="font-family:I;font-size:17px;fill:#5b625e;position:absolute;right:36px;top:150px">{g}{ticks}
<path d="{path(ie)}" fill="none" stroke="#2f6fc0" stroke-width="4" stroke-linejoin="round"/><path d="{path(ni)}" fill="none" stroke="#c2571a" stroke-width="4" stroke-linejoin="round"/>
{end(ie,"IE","#2f6fc0")}{end(ni,"NI","#c2571a")}</svg>''', d["latest_month"]

chart,latest=wind_chart()
gaps=json.load(open(REPO/"data/data-gaps.json"))["rows"]
def side(c): return {"open":("#2f6fc0","#e3edf9","Open"),"partial":("#8a5f0e","#f6ecd6","Partial"),"missing":("#a52a4a","#f5e1e6","Missing")}[c["status"]]
def badge(c):
    fg,bg,t=side(c); return f'<span class="pill" style="background:{bg};color:{fg};font-size:19px;padding:4px 12px">{t}</span>'
gap_rows="".join(f'<tr><td style="padding:7px 24px 7px 0;font-size:24px;font-weight:500">{r["topic"].replace(" running and delays","")}</td><td style="padding:7px 18px">{badge(r["ireland"])}</td><td style="padding:7px 0">{badge(r["northern_ireland"])}</td></tr>' for r in gaps)
gap_table=f'<table style="border-collapse:collapse;margin-top:30px"><tr><td></td><td style="padding:0 18px;font-size:18px;color:#5b625e">Ireland</td><td style="font-size:18px;color:#5b625e">Northern Ireland</td></tr>{gap_rows}</table>'

cards={
 "hub":( '<h1>The whole island,<br>right now.</h1><div class="sub">Live public data for Ireland and Northern Ireland, side by side and easy to read.</div>'
         '<div style="display:flex;gap:16px;margin-top:30px">'+"".join(f'<div style="background:#fff;border:2px solid #e2e0d8;border-radius:16px;padding:16px 22px;font-size:24px;font-weight:500">{n}</div>' for n in ("Wasted wind","Carbon now","Trains now","Air now","Rivers now"))+'</div>', PILLS),
 "wasted-wind":( '<h1 style="max-width:560px">Wasted<br>wind</h1><div class="sub" style="max-width:540px">Northern Ireland turns away nearly twice the share of its wind power that Ireland does.</div>'+chart,
                 f'Share of wind dispatched down, 2018 to {["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"][int(latest[5:])-1]} {latest[:4]}'),
 "trains-now":( '<h1>Trains now</h1><div class="sub" style="max-width:620px">How many of Ireland\'s trains are late right now, and a punctuality record built every 15 minutes.</div>'
   '<svg width="430" height="330" style="position:absolute;right:70px;top:140px"><path d="M30 300 C 120 240, 140 150, 230 130 S 360 60, 400 30" fill="none" stroke="#d9d6cc" stroke-width="10" stroke-linecap="round"/>'
   '<path d="M60 40 C 140 90, 200 120, 230 130" fill="none" stroke="#d9d6cc" stroke-width="10" stroke-linecap="round"/>'
   +"".join(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{c}" stroke="#f7f6f2" stroke-width="5"/>' for cx,cy,r,c in [(30,300,14,"#2f6fc0"),(108,250,14,"#2f6fc0"),(170,172,14,"#2f6fc0"),(230,130,18,"#c48a17"),(330,86,22,"#a52a4a"),(400,30,14,"#2f6fc0"),(60,40,14,"#2f6fc0"),(150,95,14,"#2f6fc0")])+'</svg>',
   '<span class="pill ie">On time</span>&nbsp;&nbsp;<span class="pill" style="background:#f6ecd6;color:#8a5f0e">Late</span>&nbsp;&nbsp;<span class="pill" style="background:#f5e1e6;color:#a52a4a">Very late</span>'),
 "rivers-now":( '<h1>Rivers now</h1><div class="sub" style="max-width:600px">Every OPW river gauge, compared with its own history. Rain, forecasts, warnings and flood days since 1990.</div>'
   '<svg width="380" height="360" style="position:absolute;right:90px;top:120px">'
   +"".join(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{c}" stroke="#f7f6f2" stroke-width="3"/>' for cx,cy,r,c in [
     (250,40,6,"#79b0d3"),(300,90,7,"#2f86c8"),(330,140,5,"#9aa6a9"),(345,175,9,"#1b5a9c"),(318,190,6,"#79b0d3"),(215,95,5,"#9aa6a9"),(160,150,8,"#2f86c8"),
     (90,175,5,"#9aa6a9"),(140,215,6,"#79b0d3"),(285,230,10,"#0d2d63"),(300,250,7,"#2f86c8"),(318,262,5,"#9aa6a9"),(230,270,6,"#79b0d3"),
     (150,300,9,"#1b5a9c"),(80,320,5,"#a06b25"),(190,330,6,"#79b0d3"),(260,320,11,"#c98a00"),(110,250,5,"#9aa6a9"),(200,200,7,"#2f86c8")])+'</svg>',
   '<span class="pill ie">Ireland</span>'),
 "carbon-now":( '<h1>Carbon now</h1><div class="sub" style="max-width:600px">How clean the electricity is right now, north and south, and the greenest hours to charge.</div>'
   '<svg width="420" height="300" style="position:absolute;right:80px;top:150px">'
   '<line x1="0" y1="280" x2="420" y2="280" stroke="#d9d6cc" stroke-width="2"/>'
   '<path d="M0 120 C 60 100, 100 150, 150 170 S 250 230, 300 210 S 380 120, 420 100" fill="none" stroke="#c2571a" stroke-width="7" stroke-linecap="round"/>'
   '<path d="M0 170 C 60 160, 100 200, 150 220 S 250 260, 300 245 S 380 170, 420 150" fill="none" stroke="#2f6fc0" stroke-width="7" stroke-linecap="round"/>'
   '<rect x="210" y="20" width="110" height="260" rx="10" fill="#2f6fc0" opacity="0.08"/>'
   '<text x="265" y="48" text-anchor="middle" font-family="Inter" font-size="20" fill="#5b5a55">greenest</text></svg>',
   '<span class="pill ie">Ireland</span>&nbsp;&nbsp;<span class="pill ni">Northern Ireland</span>&nbsp;&nbsp;g CO₂ per kWh'),
 "warnings-now":( '<h1>Warnings<br>now</h1><div class="sub" style="max-width:560px">Every weather warning on the island, Met Éireann and the Met Office on one map.</div>'
   '<svg width="310" height="360" style="position:absolute;right:110px;top:120px"><rect x="104" y="0" width="46" height="46" rx="8" fill="#f08a24" stroke="none" stroke-width="2"/><rect x="156" y="0" width="46" height="46" rx="8" fill="#f6d23c" stroke="none" stroke-width="2"/><rect x="208" y="0" width="46" height="46" rx="8" fill="#f6d23c" stroke="none" stroke-width="2"/><rect x="52" y="52" width="46" height="46" rx="8" fill="#f08a24" stroke="none" stroke-width="2"/><rect x="104" y="52" width="46" height="46" rx="8" fill="#ffffff" stroke="#e2e0d8" stroke-width="2"/><rect x="156" y="52" width="46" height="46" rx="8" fill="#ffffff" stroke="#e2e0d8" stroke-width="2"/><rect x="208" y="52" width="46" height="46" rx="8" fill="#ffffff" stroke="#e2e0d8" stroke-width="2"/><rect x="260" y="52" width="46" height="46" rx="8" fill="#f6d23c" stroke="none" stroke-width="2"/><rect x="0" y="104" width="46" height="46" rx="8" fill="#f08a24" stroke="none" stroke-width="2"/><rect x="52" y="104" width="46" height="46" rx="8" fill="#ffffff" stroke="#e2e0d8" stroke-width="2"/><rect x="104" y="104" width="46" height="46" rx="8" fill="#f08a24" stroke="none" stroke-width="2"/><rect x="156" y="104" width="46" height="46" rx="8" fill="#ffffff" stroke="#e2e0d8" stroke-width="2"/><rect x="208" y="104" width="46" height="46" rx="8" fill="#ffffff" stroke="#e2e0d8" stroke-width="2"/><rect x="260" y="104" width="46" height="46" rx="8" fill="#ffffff" stroke="#e2e0d8" stroke-width="2"/><rect x="52" y="156" width="46" height="46" rx="8" fill="#ffffff" stroke="#e2e0d8" stroke-width="2"/><rect x="104" y="156" width="46" height="46" rx="8" fill="#ffffff" stroke="#e2e0d8" stroke-width="2"/><rect x="156" y="156" width="46" height="46" rx="8" fill="#ffffff" stroke="#e2e0d8" stroke-width="2"/><rect x="208" y="156" width="46" height="46" rx="8" fill="#ffffff" stroke="#e2e0d8" stroke-width="2"/><rect x="260" y="156" width="46" height="46" rx="8" fill="#ffffff" stroke="#e2e0d8" stroke-width="2"/><rect x="52" y="208" width="46" height="46" rx="8" fill="#ffffff" stroke="#e2e0d8" stroke-width="2"/><rect x="104" y="208" width="46" height="46" rx="8" fill="#ffffff" stroke="#e2e0d8" stroke-width="2"/><rect x="156" y="208" width="46" height="46" rx="8" fill="#ffffff" stroke="#e2e0d8" stroke-width="2"/><rect x="208" y="208" width="46" height="46" rx="8" fill="#ffffff" stroke="#e2e0d8" stroke-width="2"/><rect x="260" y="208" width="46" height="46" rx="8" fill="#ffffff" stroke="#e2e0d8" stroke-width="2"/><rect x="52" y="260" width="46" height="46" rx="8" fill="#ffffff" stroke="#e2e0d8" stroke-width="2"/><rect x="104" y="260" width="46" height="46" rx="8" fill="#ffffff" stroke="#e2e0d8" stroke-width="2"/><rect x="156" y="260" width="46" height="46" rx="8" fill="#ffffff" stroke="#e2e0d8" stroke-width="2"/><rect x="208" y="260" width="46" height="46" rx="8" fill="#ffffff" stroke="#e2e0d8" stroke-width="2"/><rect x="260" y="260" width="46" height="46" rx="8" fill="#ffffff" stroke="#e2e0d8" stroke-width="2"/><rect x="52" y="312" width="46" height="46" rx="8" fill="#f6d23c" stroke="none" stroke-width="2"/><rect x="104" y="312" width="46" height="46" rx="8" fill="#f6d23c" stroke="none" stroke-width="2"/><rect x="156" y="312" width="46" height="46" rx="8" fill="#f6d23c" stroke="none" stroke-width="2"/></svg>', PILLS),
 "air-now":( '<h1>Air now</h1><div class="sub" style="max-width:600px">Every air quality station on the island, north and south, on one map and one scale.</div>'
   '<svg width="380" height="360" style="position:absolute;right:90px;top:120px">'
   +"".join(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{c}" stroke="#f7f6f2" stroke-width="4"/>' for cx,cy,r,c in [
     (250,40,12,"#a27bd8"),(300,90,11,"#c4a3e8"),(330,140,13,"#8357c4"),(345,175,16,"#6a3aa8"),(318,190,12,"#a27bd8"),(215,95,10,"#c4a3e8"),(160,150,11,"#a27bd8"),
     (90,175,10,"#c4a3e8"),(140,215,12,"#8357c4"),(285,230,14,"#8357c4"),(300,250,18,"#6a3aa8"),(318,262,13,"#a27bd8"),(230,270,11,"#a27bd8"),
     (150,300,13,"#8357c4"),(80,320,11,"#c4a3e8"),(190,330,12,"#a27bd8"),(260,320,15,"#6a3aa8")])+'</svg>',
   '<span class="pill" style="background:#efe7fa;color:#6a3aa8">European Air Quality Index</span>'),
 "ev-now":( '<h1>EV chargers<br>now</h1><div class="sub" style="max-width:540px">Every public charger in Ireland, live: free, in use or out of order, county by county.</div>'
   '<svg width="380" height="330" style="position:absolute;right:90px;top:150px">'
   +"".join(f'<circle cx="{20+(i%10)*38}" cy="{20+(i//10)*38}" r="14" fill="{"#dc3c3d" if i in (23,66,41) else "#257de0" if i in (7,14,29,35,48,52,61,70,77) else "#c9ccc6"}"/>' for i in range(80))+'</svg>',
   '<span class="pill ie">Ireland</span>&nbsp;&nbsp;<span style="color:#257de0">●</span> in use&nbsp;&nbsp;<span style="color:#dc3c3d">●</span> out of order'),
 "bikes-now":( '<h1>Bikes now</h1><div class="sub" style="max-width:540px">Bikes to hire and spaces to leave them, station by station, in Dublin and Belfast.</div>'
   '<svg width="380" height="330" style="position:absolute;right:90px;top:150px">'
   +"".join(f'<circle cx="{20+(i%10)*38}" cy="{20+(i//10)*38}" r="14" fill="{"#dc3c3d" if i in (12,45,73) else "#257de0" if i in (28,60) else "#c9ccc6"}"/>' for i in range(80))+'</svg>',
   '<span class="pill ie">Ireland</span>&nbsp;&nbsp;<span class="pill ni">Northern Ireland</span>'),
 "buses-now":( '<h1>Buses now</h1><div class="sub" style="max-width:540px">How late Ireland\'s buses are right now, county by county, with trips cancelled today.</div>'
   '<svg width="400" height="300" style="position:absolute;right:80px;top:160px">'
   +'<line x1="0" y1="280" x2="400" y2="280" stroke="#d9d6cc" stroke-width="2"/>'
   +'<path d="M0,230 L50,215 L100,160 L150,140 L200,190 L250,205 L300,150 L350,130 L400,175" fill="none" stroke="#257de0" stroke-width="6" stroke-linejoin="round" stroke-linecap="round"/></svg>',
   '<span class="pill ie">Ireland</span>&nbsp;&nbsp;Share of buses 5+ minutes late'),
 "fewer-children":( '<h1>Fewer<br>children</h1><div class="sub" style="max-width:560px">Primary school intake is falling, and the children already born show how far it still has to go.</div>'
   '<svg width="420" height="300" style="position:absolute;right:80px;top:160px">'+'<rect x="0" y="30" width="22" height="260" rx="4" fill="#c2571a" opacity="0.55"/><rect x="30" y="37" width="22" height="253" rx="4" fill="#c2571a" opacity="0.55"/><rect x="60" y="41" width="22" height="249" rx="4" fill="#c2571a" opacity="0.55"/><rect x="90" y="40" width="22" height="250" rx="4" fill="#c2571a" opacity="0.55"/><rect x="120" y="39" width="22" height="251" rx="4" fill="#c2571a" opacity="0.55"/><rect x="150" y="46" width="22" height="244" rx="4" fill="#c2571a" opacity="0.55"/><rect x="180" y="52" width="22" height="238" rx="4" fill="#c2571a" opacity="0.55"/><rect x="210" y="56" width="22" height="234" rx="4" fill="#c2571a" opacity="0.55"/><rect x="240" y="60" width="22" height="230" rx="4" fill="#c2571a" opacity="0.55"/><rect x="270" y="66" width="22" height="224" rx="4" fill="#c2571a"/><rect x="303" y="68.5" width="18" height="221.5" rx="4" fill="none" stroke="#c2571a" stroke-width="3" stroke-dasharray="6 4"/><rect x="333" y="79.5" width="18" height="210.5" rx="4" fill="none" stroke="#c2571a" stroke-width="3" stroke-dasharray="6 4"/><rect x="363" y="86.5" width="18" height="203.5" rx="4" fill="none" stroke="#c2571a" stroke-width="3" stroke-dasharray="6 4"/><rect x="393" y="91.5" width="18" height="198.5" rx="4" fill="none" stroke="#c2571a" stroke-width="3" stroke-dasharray="6 4"/>'+'<line x1="0" y1="291" x2="420" y2="291" stroke="#d9d6cc" stroke-width="2"/></svg>',
   'Children starting school in Northern Ireland, with the outlook from births (dashed)'),
 "this-week":( '<h1>This week<br>on the island</h1><div class="sub" style="max-width:600px">Every Monday: last week north and south in a few plain sentences.</div>'
   '<div style="position:absolute;right:80px;top:170px;display:grid;gap:14px">'+"".join(f'<div style="background:#fff;border:2px solid #e2e0d8;border-radius:16px;padding:14px 22px;font-size:24px;font-weight:500;width:300px">{n}</div>' for n in ("Electricity","Trains","Air","Rivers"))+'</div>', PILLS),
 "your-area":( '<h1>Your area<br>now</h1><div class="sub" style="max-width:560px">Every county and council on the island, one page each: warnings, rivers, air, electricity and schools.</div>'
   '<div style="position:absolute;right:80px;top:150px;display:grid;gap:12px;width:330px">'+"".join(f'<div style="background:#fff;border:2px solid #e2e0d8;border-top:6px solid {c};border-radius:14px;padding:12px 18px;font-size:22px;font-weight:500">{n}</div>' for n,c in (("Weather warnings","#f6d23c"),("Rivers","#e2e0d8"),("Air","#f6d23c"),("Children starting school","#e2e0d8")))+'</div>', PILLS),
 "storms":( '<h1>Storms</h1><div class="sub" style="max-width:520px">Every named storm since 2015, ranked by its warnings, and how the next one compares.</div>'
   '<div style="position:absolute;right:80px;top:140px;display:grid;gap:12px;width:420px">'+"".join(
     f'<div style="display:grid;grid-template-columns:110px 1fr;align-items:center;gap:12px;font-size:22px;font-weight:500">{n}'
     f'<div style="height:26px;background:#f08a24;border-radius:6px;width:{o/26*100:.0f}%;position:relative">'
     f'<div style="position:absolute;inset:0 auto 0 0;width:{r/o*100:.0f}%;background:#d1352b;border-radius:6px"></div></div></div>'
     for n,r,o in [("Éowyn",26,26),("Ophelia",26,26),("Debi",14,20),("Desmond",8,14),("Darragh",7,26),("Eunice",4,9)])+'</div>',
   'Counties under red, and orange or red'),
 "last-month":( '<h1>Last month<br>vs normal</h1><div class="sub" style="max-width:540px">Temperature, rain and sunshine against 1991–2020, north and south, county by county.</div>'
   '<div style="position:absolute;right:90px;top:150px;display:grid;grid-template-columns:repeat(5,64px);gap:10px">'+"".join(
     f'<div style="height:64px;border-radius:12px;background:{c}"></div>' for c in ["#a6611a","#dfc27d","#e6e4dc","#92c5de","#2166ac"]*1+["#2166ac","#92c5de","#e6e4dc","#f4a582","#b2182b"])+
   '<div style="grid-column:1/3;font-size:20px;color:#5b5a55">drier · colder</div><div></div><div style="grid-column:3/6;text-align:right;font-size:20px;color:#5b5a55;white-space:nowrap">wetter · warmer</div></div>',
   'Met Éireann and Met Office stations, each against its own normal'),
 "data-gaps":( '<h1 style="font-size:64px">Where the data stops<br>at the border</h1>'+gap_table, "Which public data is open on each side of the border"),
}
with sync_playwright() as p:
    b=p.chromium.launch()
    pg=b.new_page(viewport={"width":1200,"height":630},device_scale_factor=1)
    for name,(body,foot) in cards.items():
        f=OG/f"{name}.html"; f.write_text(BASE.replace("%s",body,1).replace("%s",foot,1))
        pg.goto(f.as_uri()); pg.wait_for_timeout(400)
        pg.screenshot(path=str(OUT/f"{name}.png"))
        print(name, (OUT/f"{name}.png").stat().st_size)
    b.close()
