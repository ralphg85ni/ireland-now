const REGION = { IE: "Ireland", NI: "Northern Ireland", ALL: "All-island" };
const hh = h => `${String(h).padStart(2, "0")}:00`;
function stat(cls, title, value, unit, sub) {
  return `<div class="stat ${cls}"><div class="label">${title}</div><div class="value">${value}<span class="unit">${unit}</span></div>${sub ? `<div class="note">${sub}</div>` : ""}</div>`;
}

// ---------- Tooltip ----------
const tip = document.getElementById("tip");
let HIDE = () => {};
document.addEventListener("pointerdown", e => { if (!e.target.closest(".chart")) HIDE(); });
function placeTip(html, x, y) {
  tip.innerHTML = html; tip.style.opacity = 1;
  const tw = tip.offsetWidth, th = tip.offsetHeight;
  tip.style.left = `${Math.min(Math.max(8, x + window.scrollX - tw / 2), document.documentElement.clientWidth - tw - 8)}px`;
  tip.style.top = `${y + window.scrollY - th - 14}px`;
}
function yGrid(top, y, m, W) {
  const step = top > 400 ? 200 : top > 200 ? 100 : top > 80 ? 25 : 10;
  let g = "";
  for (let v = 0; v <= top; v += step) g += `<line x1="${m.l}" x2="${W - m.r}" y1="${y(v)}" y2="${y(v)}"/><text x="${m.l - 6}" y="${y(v) + 4}" text-anchor="end">${v}</text>`;
  return g;
}

// ---------- Line chart: today, IE vs NI ----------
function lineChart(el, series, tipFor) {
  const labels = [...new Set(series.flatMap(s => s.pts.map(p => p.t)))].sort();
  if (labels.length < 2) { el.innerHTML = `<p class="note" style="padding:8px">Today's line appears after the first few readings.</p>`; return; }
  const W = Math.max(300, el.clientWidth - 16), H = 230, m = { t: 12, r: 34, b: 26, l: 40 };
  const iw = W - m.l - m.r, ih = H - m.t - m.b;
  const toMin = t => +t.slice(0, 2) * 60 + +t.slice(3, 5);
  const x = t => m.l + toMin(t) / (24 * 60) * iw;
  const top = Math.ceil(Math.max(...series.flatMap(s => s.pts.map(p => p.v))) / 100) * 100;
  const y = v => m.t + ih - v / top * ih;
  const ticks = [0, 6, 12, 18, 24].map(h => `<text x="${m.l + h / 24 * iw}" y="${H - 6}" text-anchor="middle">${hh(h % 24)}</text>`).join("");
  // End labels, nudged apart so they never overlap when the lines finish close together.
  const ends = series.filter(s => s.pts.length).map(s => { const e = s.pts[s.pts.length - 1]; return { s, x: x(e.t) + 6, y: y(e.v) + 4 }; })
    .sort((a, b) => a.y - b.y);
  for (let i = 1; i < ends.length; i++) if (ends[i].y - ends[i - 1].y < 13) {
    const mid = (ends[i].y + ends[i - 1].y) / 2; ends[i - 1].y = mid - 6.5; ends[i].y = mid + 6.5;
  }
  const paths = series.map(s => `<path d="${s.pts.map((p, i) => `${i ? "L" : "M"}${x(p.t).toFixed(1)},${y(p.v).toFixed(1)}`).join(" ")}" fill="none" stroke="var(--${s.key})" stroke-width="2" stroke-linejoin="round"/>`).join("") +
    ends.map(e => `<text x="${e.x}" y="${e.y}" style="fill:var(--text);font-weight:500">${e.s.label}</text>`).join("");
  el.innerHTML = `<svg viewBox="0 0 ${W} ${H}" aria-hidden="true"><g class="grid">${yGrid(top, y, m, W)}</g>${ticks}${paths}
    <line class="cross" y1="${m.t}" y2="${m.t + ih}" stroke="var(--muted)" opacity="0"/>
    <rect class="hit" x="${m.l}" y="0" width="${iw}" height="${H}" fill="transparent"/></svg>`;
  const svg = el.querySelector("svg"), cross = svg.querySelector(".cross");
  const show = e => {
    const r = svg.getBoundingClientRect(), sx = (e.clientX - r.left) * W / r.width;
    const t = labels.reduce((b, l) => Math.abs(x(l) - sx) < Math.abs(x(b) - sx) ? l : b, labels[0]);
    cross.setAttribute("x1", x(t)); cross.setAttribute("x2", x(t)); cross.setAttribute("opacity", .5);
    placeTip(tipFor(t), r.left + x(t) / W * r.width, r.top);
    HIDE = () => { tip.style.opacity = 0; cross.setAttribute("opacity", 0); };
  };
  const hit = svg.querySelector(".hit");
  hit.addEventListener("pointermove", show); hit.addEventListener("pointerdown", show);
  hit.addEventListener("pointerleave", e => { if (e.pointerType === "mouse") HIDE(); });
}

// ---------- Bar chart ----------
function barChart(el, bars, unit) {
  const W = Math.max(300, el.clientWidth - 16), H = 210, m = { t: 12, r: 12, b: 26, l: 40 };
  const iw = W - m.l - m.r, ih = H - m.t - m.b, slot = iw / bars.length, bw = Math.max(3, Math.min(26, slot - 2));
  const top = Math.max(10, Math.ceil(Math.max(...bars.map(b => b.v)) / (unit === "%" ? 10 : 50)) * (unit === "%" ? 10 : 50));
  const y = v => m.t + ih - v / top * ih;
  const every = Math.ceil(bars.length / (W < 420 ? 6 : 12));
  const body = bars.map((b, i) => {
    const cx = m.l + slot * i + slot / 2, h = Math.max(1, m.t + ih - y(b.v)), r = Math.min(4, bw / 2), t0 = m.t + ih - h;
    const d = `M${cx - bw / 2},${m.t + ih} V${t0 + r} Q${cx - bw / 2},${t0} ${cx - bw / 2 + r},${t0} H${cx + bw / 2 - r} Q${cx + bw / 2},${t0} ${cx + bw / 2},${t0 + r} V${m.t + ih} Z`;
    return `<path d="${d}" fill="${b.hi ? "var(--accent)" : "var(--border)"}"/>` +
      `<rect class="bh" data-i="${i}" x="${m.l + slot * i}" y="${m.t}" width="${slot}" height="${ih}" fill="transparent"/>` +
      (i % every === 0 ? `<text x="${cx}" y="${H - 6}" text-anchor="middle">${b.label}</text>` : "");
  }).join("");
  el.innerHTML = `<svg viewBox="0 0 ${W} ${H}" aria-hidden="true"><g class="grid">${yGrid(top, y, m, W)}</g>${body}</svg>`;
  const svg = el.querySelector("svg");
  svg.querySelectorAll(".bh").forEach(rect => {
    const show = () => {
      const b = bars[+rect.dataset.i], r = svg.getBoundingClientRect();
      svg.querySelectorAll(".bh").forEach(o => o.setAttribute("fill", "transparent"));
      rect.setAttribute("fill", "rgba(127,127,127,.12)");
      placeTip(b.tip, r.left + (m.l + slot * (+rect.dataset.i + .5)) / W * r.width, r.top);
      HIDE = () => { tip.style.opacity = 0; rect.setAttribute("fill", "transparent"); };
    };
    rect.addEventListener("pointerenter", show); rect.addEventListener("pointerdown", show);
    rect.addEventListener("pointerleave", e => { if (e.pointerType === "mouse") HIDE(); });
  });
}

function windowText(hours) {
  const ws = hours.slice().sort((a, b) => a - b);
  const end = h => h === 24 ? "midnight" : hh(h);
  if (ws.every((h, i) => !i || h === ws[i - 1] + 1)) return `between ${hh(ws[0])} and ${end(ws[ws.length - 1] + 1)}`;
  return `around ${ws.map(hh).join(", ")}`;
}

let D = null;
function draw() {
  const R = D.regions;
  const series = ["IE", "NI"].filter(k => R[k]).map(k => ({ key: k.toLowerCase(), label: k, pts: R[k].today }));
  lineChart(document.getElementById("today"), series, t => `<strong>${t}</strong>` + ["IE", "NI"].map(k => {
    const p = (R[k]?.today || []).find(p => p.t === t);
    return p ? `<span class="sw" style="background:var(--${k.toLowerCase()})"></span>${REGION[k]} ${p.v} g/kWh` : "";
  }).filter(Boolean).join("<br>"));

  const all = R.ALL;
  if (all?.typical_by_hour?.length) {
    barChart(document.getElementById("hours"), all.typical_by_hour.map(h => ({
      v: h.avg, label: String(h.hour).padStart(2, "0"), hi: all.greenest_hours.includes(h.hour),
      tip: `<strong>${hh(h.hour)}</strong>${h.avg} g/kWh on average`,
    })), "g");
  }
  if (D.forecast?.length) {
    const fc = D.forecast, best = fc.slice().sort((a, b) => b.wind_share_pct - a.wind_share_pct).slice(0, 3).map(p => p.hour_local);
    barChart(document.getElementById("ahead"), fc.map(p => ({
      v: p.wind_share_pct, label: p.hour_local.slice(11, 13), hi: best.includes(p.hour_local),
      tip: `<strong>${new Date(p.hour_local).toLocaleString("en-IE", { weekday: "short", hour: "2-digit", minute: "2-digit" })}</strong>Wind ${p.wind_share_pct}% of demand`,
    })), "%");
  }
}

// Live wind share of demand (moved here from Wasted wind, which is now a history page).
fetch("../../data/wasted-wind/live.json", { cache: "no-store" }).then(r => r.json()).then(d => {
  const ie = d.regions?.ireland, ni = d.regions?.northern_ireland;
  if (!ie || !ni) { document.getElementById("wind-note").textContent = "Live wind readings aren't available right now."; return; }
  const sub = r => `${r.wind_mw.toLocaleString("en-IE")} of ${r.demand_mw.toLocaleString("en-IE")} MW demand · today's average ${r.today_avg_wind_share_pct}%`;
  document.getElementById("wind").innerHTML =
    stat("ie", "Ireland", ie.wind_share_pct, "% of demand", sub(ie)) +
    stat("ni", "Northern Ireland", ni.wind_share_pct, "% of demand", sub(ni));
  document.getElementById("wind-note").textContent =
    `Wind output as a share of electricity demand, reading for ${ie.latest_time_local.slice(12, 17)} Irish time. The more wind, the cleaner the electricity.`;
}).catch(() => { document.getElementById("wind-note").textContent = "Live wind readings couldn't be loaded."; });

fetch("../../data/carbon-now/live.json", { cache: "no-store" }).then(r => r.json()).then(d => {
  D = d;
  const R = d.regions;
  const sub = k => R[k]?.greener_than_pct_of_week != null ? `Cleaner than ${R[k].greener_than_pct_of_week}% of the last week` : "";
  document.getElementById("now").innerHTML =
    (R.IE ? stat("ie", "Ireland", R.IE.gco2_kwh, "g/kWh", sub("IE")) : "") +
    (R.NI ? stat("ni", "Northern Ireland", R.NI.gco2_kwh, "g/kWh", sub("NI")) : "") +
    (R.ALL ? stat("", "All-island", R.ALL.gco2_kwh, "g/kWh", sub("ALL")) : "");
  const t = R.ALL?.latest_time_local;
  const ageH = t ? (Date.now() - new Date(t + ":00Z").getTime()) / 3.6e6 : 0;   // Irish time = UTC in winter; close enough for a 6-hour check
  if (ageH > 6) {
    const when = new Date(t + ":00Z").toLocaleString("en-IE", { weekday: "long", hour: "2-digit", minute: "2-digit", timeZone: "UTC" });
    document.getElementById("now-note").insertAdjacentHTML("beforebegin",
      `<p class="note" style="background:var(--ie-soft);padding:10px 12px;border-radius:8px">EirGrid's dashboard hasn't published new figures since ${when}. These are the latest available; the page will catch up when it does.</p>`);
  }
  document.getElementById("now-note").textContent = t
    ? `Reading for ${t.slice(11, 16)} Irish time (EirGrid publishes carbon figures an hour or two behind). Last 7 days, all-island: lowest ${R.ALL.week_min}, highest ${R.ALL.week_max}, average ${R.ALL.week_avg} g/kWh.`
    : "No reading available right now.";
  if (R.ALL?.greenest_hours?.length) {
    document.getElementById("usual").textContent = `Over the last week, electricity was usually cleanest ${windowText(R.ALL.greenest_hours)}.`;
  }
  if (d.forecast?.length) {
    const top = d.forecast.slice().sort((a, b) => b.wind_share_pct - a.wind_share_pct)[0];
    const when = new Date(top.hour_local).toLocaleString("en-IE", { weekday: "long", hour: "2-digit", minute: "2-digit" });
    document.getElementById("best").textContent = `Windiest hour ahead: ${when}, with wind forecast to meet ${Math.round(top.wind_share_pct)}% of demand.`;
    document.getElementById("ahead-section").hidden = false;
  }
  draw();
  new ResizeObserver(() => draw()).observe(document.getElementById("today"));
}).catch(() => {
  document.getElementById("now").innerHTML = `<p class="note">Carbon data couldn't be loaded. Try refreshing.</p>`;
});
