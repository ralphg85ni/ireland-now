const MON = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"];
const css = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
const fmt = v => v == null ? "–" : `${v.toFixed(1)}%`;
const label = m => { const [y, mo] = m.split("-"); return `${MON[+mo - 1]} ${y}`; };
function stat(cls, title, value, sub) {
  return `<div class="stat ${cls}"><div class="label">${title}</div><div class="value">${value}</div>${sub ? `<div class="note">${sub}</div>` : ""}</div>`;
}

let DATA = null, VIEW = "monthly";

function series() {
  if (VIEW === "yearly") {
    const latestYear = DATA.latest_month.slice(0, 4);
    return Object.keys(DATA.year_to_date).sort().map(y => ({
      key: y, x: y === latestYear ? `${y} (to ${MON[+DATA.latest_month.slice(5) - 1]})` : y,
      ie: DATA.year_to_date[y].wind?.IE?.dd ?? null, ni: DATA.year_to_date[y].wind?.NI?.dd ?? null,
    }));
  }
  return DATA.months.map(m => ({ key: m.month, x: label(m.month), ie: m.wind?.IE?.dd ?? null, ni: m.wind?.NI?.dd ?? null }));
}

function draw() {
  const el = document.getElementById("chart");
  const pts = series();
  const W = Math.max(320, el.clientWidth - 16), H = Math.round(Math.min(360, Math.max(240, W * 0.5)));
  const m = { t: 12, r: 44, b: 28, l: 36 };
  const iw = W - m.l - m.r, ih = H - m.t - m.b;
  const maxV = Math.max(...pts.flatMap(p => [p.ie, p.ni]).filter(v => v != null));
  const top = Math.ceil(maxV / 10) * 10;
  const x = i => m.l + (pts.length === 1 ? iw / 2 : (i / (pts.length - 1)) * iw);
  const y = v => m.t + ih - (v / top) * ih;
  const path = k => {
    let d = "", pen = false;
    pts.forEach((p, i) => {
      if (p[k] == null) { pen = false; return; }
      d += `${pen ? " L" : " M"}${x(i).toFixed(1)},${y(p[k]).toFixed(1)}`;
      pen = true;
    });
    return d.trim();
  };

  let grid = "";
  for (let v = 0; v <= top; v += 10) {
    grid += `<line x1="${m.l}" x2="${W - m.r}" y1="${y(v)}" y2="${y(v)}"/><text x="${m.l - 6}" y="${y(v) + 4}" text-anchor="end">${v}%</text>`;
  }
  let ticks = "";
  pts.forEach((p, i) => {
    const show = VIEW === "yearly" ? true : p.key.endsWith("-01");
    if (show && (VIEW === "yearly" || W > 420 || +p.key.slice(0, 4) % 2 === 0)) {
      ticks += `<text x="${x(i)}" y="${H - 8}" text-anchor="middle">${VIEW === "yearly" ? p.key : p.key.slice(0, 4)}</text>`;
    }
  });
  const last = pts[pts.length - 1];
  const ends = [["ie", "IE", css("--ie")], ["ni", "NI", css("--ni")]].map(([k, t, c]) =>
    last[k] == null ? "" : `<text x="${x(pts.length - 1) + 8}" y="${y(last[k]) + 4}" style="fill:${css("--text")};font-weight:500">${t}</text>`).join("");
  const dots = VIEW === "yearly" ? pts.map((p, i) =>
    ["ie", "ni"].map(k => p[k] == null ? "" : `<circle cx="${x(i)}" cy="${y(p[k])}" r="4" fill="var(--${k})" stroke="var(--surface)" stroke-width="2"/>`).join("")).join("") : "";

  el.innerHTML = `<svg viewBox="0 0 ${W} ${H}" aria-hidden="true">
    <g class="grid">${grid}</g>${ticks}
    <path d="${path("ie")}" fill="none" stroke="var(--ie)" stroke-width="2" stroke-linejoin="round"/>
    <path d="${path("ni")}" fill="none" stroke="var(--ni)" stroke-width="2" stroke-linejoin="round"/>
    ${dots}${ends}
    <line id="cross" y1="${m.t}" y2="${m.t + ih}" stroke="var(--muted)" stroke-width="1" opacity="0"/>
    <circle id="hie" r="5" fill="var(--ie)" stroke="var(--surface)" stroke-width="2" opacity="0"/>
    <circle id="hni" r="5" fill="var(--ni)" stroke="var(--surface)" stroke-width="2" opacity="0"/>
    <rect id="hit" x="${m.l}" y="0" width="${iw}" height="${H}" fill="transparent"/>
  </svg>`;

  const svg = el.querySelector("svg"), tip = document.getElementById("tip");
  const hit = svg.querySelector("#hit"), cross = svg.querySelector("#cross");
  function show(evt) {
    const r = svg.getBoundingClientRect();
    const sx = (evt.clientX - r.left) * (W / r.width);
    const i = Math.max(0, Math.min(pts.length - 1, Math.round(((sx - m.l) / iw) * (pts.length - 1))));
    const p = pts[i];
    cross.setAttribute("x1", x(i)); cross.setAttribute("x2", x(i)); cross.setAttribute("opacity", ".5");
    [["ie", "#hie"], ["ni", "#hni"]].forEach(([k, id]) => {
      const c = svg.querySelector(id);
      if (p[k] == null) { c.setAttribute("opacity", 0); return; }
      c.setAttribute("cx", x(i)); c.setAttribute("cy", y(p[k])); c.setAttribute("opacity", 1);
    });
    tip.innerHTML = `<strong>${p.x}</strong><span class="sw" style="background:var(--ie)"></span>Ireland ${fmt(p.ie)}<br><span class="sw" style="background:var(--ni)"></span>Northern Ireland ${fmt(p.ni)}`;
    tip.style.opacity = 1;
    const px = r.left + window.scrollX + (x(i) / W) * r.width, py = r.top + window.scrollY + 8;
    const tw = tip.offsetWidth;
    tip.style.left = `${Math.min(Math.max(8, px - tw / 2), document.documentElement.clientWidth - tw - 8)}px`;
    tip.style.top = `${py - tip.offsetHeight - 8 < window.scrollY ? py + 8 : py - tip.offsetHeight - 8}px`;
  }
  function hide() { tip.style.opacity = 0; cross.setAttribute("opacity", 0); svg.querySelectorAll("#hie,#hni").forEach(c => c.setAttribute("opacity", 0)); }
  hit.addEventListener("pointermove", show);
  hit.addEventListener("pointerdown", show);
  hit.addEventListener("pointerleave", e => { if (e.pointerType === "mouse") hide(); });
  HIDE = hide;
}
let HIDE = () => {};
document.addEventListener("pointerdown", e => {
  if (!document.getElementById("chart").contains(e.target)) HIDE();
});

function table() {
  const rows = Object.keys(DATA.year_to_date).sort().reverse().map(yr => {
    const w = DATA.year_to_date[yr].wind || {};
    return `<tr><td>${yr}</td><td>${fmt(w.IE?.dd)}</td><td>${fmt(w.NI?.dd)}</td><td>${fmt(w.AI?.dd)}</td><td>${fmt(w.NI?.con)}</td><td>${fmt(w.NI?.cur)}</td></tr>`;
  }).join("");
  document.getElementById("table").innerHTML =
    `<thead><tr><th>Year</th><th>Ireland</th><th>Northern Ireland</th><th>All-island</th><th>NI constraints</th><th>NI curtailment</th></tr></thead><tbody>${rows}</tbody>`;
}

function split(yr) {
  const w = DATA.year_to_date[yr].wind;
  const max = Math.max(w.IE.dd, w.NI.dd);
  const bar = (k, r, name) => `
    <div><div class="row-label"><span>${name}</span><span>${fmt(r.dd)} turned away</span></div>
    <div class="bar" role="img" aria-label="${name}: constraints ${fmt(r.con)}, curtailment ${fmt(r.cur)}">
      <div class="con ${k}" style="width:${(r.con / max) * 100}%"></div><div class="cur ${k}" style="width:${(r.cur / max) * 100}%"></div>
    </div>
    <div class="note">Constraints ${fmt(r.con)} · Curtailment ${fmt(r.cur)}</div></div>`;
  document.getElementById("split").innerHTML = bar("ie", w.IE, "Ireland") + bar("ni", w.NI, "Northern Ireland");
  document.getElementById("split-note").textContent =
    `Wind, ${yr}${yr === DATA.latest_month.slice(0, 4) ? ` to ${MON[+DATA.latest_month.slice(5) - 1]}` : ""}. Darker segment: constraints. Lighter segment: curtailment.`;
}

fetch("../../data/wasted-wind/monthly.json", { cache: "no-store" }).then(r => r.json()).then(d => {
  DATA = d;
  const yr = d.latest_month.slice(0, 4), toMon = MON[+d.latest_month.slice(5) - 1];
  const w = d.year_to_date[yr].wind;
  document.getElementById("ytd-title").textContent = `Wind turned away in ${yr} so far`;
  document.getElementById("ytd").innerHTML =
    stat("ie", "Ireland", fmt(w.IE.dd), `Jan to ${toMon} ${yr}`) +
    stat("ni", "Northern Ireland", fmt(w.NI.dd), `Jan to ${toMon} ${yr}`) +
    stat("", "All-island", fmt(w.AI.dd), `Jan to ${toMon} ${yr}`);
  const ratio = (w.NI.dd / w.IE.dd).toFixed(1);
  document.getElementById("ytd-note").innerHTML =
    `Share of available wind energy dispatched down. Northern Ireland is losing ${ratio} times Ireland's share. Source: <a href="${d.source.url}">${d.source.name}</a>, latest month ${label(d.latest_month)}.`;
  draw(); table(); split(yr);
  new ResizeObserver(() => draw()).observe(document.getElementById("chart"));
  document.querySelectorAll(".seg button").forEach(b => b.addEventListener("click", () => {
    VIEW = b.dataset.view;
    document.querySelectorAll(".seg button").forEach(o => o.setAttribute("aria-pressed", String(o === b)));
    draw();
  }));
}).catch(() => {
  document.getElementById("chart").innerHTML = `<p class="note">The monthly figures couldn't be loaded. Try refreshing.</p>`;
});

fetch("../../data/wasted-wind/live.json", { cache: "no-store" }).then(r => r.json()).then(d => {
  const ie = d.regions.ireland, ni = d.regions.northern_ireland;
  if (!ie || !ni) {
    document.getElementById("live").innerHTML = `<p class="note">Live readings appear after the first successful refresh.</p>`;
    return;
  }
  document.getElementById("live").innerHTML =
    stat("ie", "Ireland wind share", `${ie.wind_share_pct}%`, `${ie.wind_mw.toLocaleString()} of ${ie.demand_mw.toLocaleString()} MW demand · today avg ${ie.today_avg_wind_share_pct}%`) +
    stat("ni", "Northern Ireland wind share", `${ni.wind_share_pct}%`, `${ni.wind_mw.toLocaleString()} of ${ni.demand_mw.toLocaleString()} MW demand · today avg ${ni.today_avg_wind_share_pct}%`);
  document.getElementById("live-source").innerHTML =
    `Wind output as a share of electricity demand. Latest reading ${ie.latest_time_local} (Irish time). Source: <a href="${d.source.url}">${d.source.name}</a>.`;
});
