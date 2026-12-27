const css = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
const esc = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const REGION = { IE: "Ireland", NI: "Northern Ireland" };
const NAME = { "PM2.5": "fine particles (PM2.5)", PM10: "particles (PM10)", NO2: "nitrogen dioxide (NO₂)", O3: "ozone (O₃)", SO2: "sulphur dioxide (SO₂)" };
const SHORT = { "PM2.5": "PM2.5", PM10: "PM10", NO2: "NO₂", O3: "O₃", SO2: "SO₂" };
const bandColor = i => css(`--b${i}`);
const sw = i => `<span class="sw" style="background:${bandColor(i)}"></span>`;
const pct = (a, b) => b ? Math.round(a / b * 100) : null;
const timeOf = iso => new Date(iso).toLocaleTimeString("en-IE", { hour: "2-digit", minute: "2-digit", timeZone: "Europe/Dublin" });
function stat(cls, title, value, sub) {
  return `<div class="stat ${cls}"><div class="label">${title}</div><div class="value">${value}</div>${sub ? `<div class="note">${sub}</div>` : ""}</div>`;
}

// ---------- Tooltip (shared) ----------
const tip = document.getElementById("tip");
let HIDE = () => {};
document.addEventListener("pointerdown", e => { if (!e.target.closest(".chart")) HIDE(); });
function placeTip(html, clientX, clientY) {
  tip.innerHTML = html; tip.style.opacity = 1;
  const tw = tip.offsetWidth, th = tip.offsetHeight;
  tip.style.left = `${Math.min(Math.max(8, clientX + window.scrollX - tw / 2), document.documentElement.clientWidth - tw - 8)}px`;
  tip.style.top = `${clientY + window.scrollY - th - 14}px`;
}

let LIVE = null;

fetch("../../data/air-now/live.json", { cache: "no-store" }).then(r => r.json()).then(d => {
  LIVE = d;
  const S = d.summary, bands = d.index.bands;
  const live = d.stations.filter(s => s.band !== null);
  const newest = live.map(s => s.time_utc).sort().pop();
  document.getElementById("now").innerHTML =
    stat("", "Stations reporting", S.island.reporting, `of ${S.island.stations} on the island`) +
    stat("ie", "Ireland: good or fair", S.IE.reporting ? `${pct(S.IE.good_or_fair, S.IE.reporting)}%` : "–", `${S.IE.reporting} stations`) +
    stat("ni", "Northern Ireland: good or fair", S.NI.reporting ? `${pct(S.NI.good_or_fair, S.NI.reporting)}%` : "–", `${S.NI.reporting} stations`);
  const down = Object.entries(d.unavailable || {}).map(([r, u]) =>
    `${REGION[r]}'s readings couldn't be fetched${u.since_utc ? ` since ${new Date(u.since_utc).toLocaleString("en-IE", { weekday: "short", hour: "2-digit", minute: "2-digit", timeZone: "Europe/Dublin" })}` : ""}` +
    (r === "IE" ? " (the European Environment Agency's service isn't responding to us)" : "") +
    "; its stations show as having no recent reading.");
  document.getElementById("now-note").textContent = (newest
    ? `Latest readings up to ${new Date(newest).toLocaleDateString("en-IE", { weekday: "short", timeZone: "Europe/Dublin" })} ${timeOf(newest)}, Irish time. Worst rating on the island right now: ${S.island.worst_band}.`
    : "There are no current readings from either side of the border.") + (down.length ? " " + down.join(" ") : "");

  document.getElementById("scale").innerHTML = bands.map((b, i) => `<span>${sw(i)}${b}</span>`).join("");

  // North vs south distribution
  document.getElementById("dist").innerHTML = ["IE", "NI"].map(r => {
    const s = S[r], n = s.reporting;
    const segs = bands.map((b, i) => ({ b, i, c: s.band_counts[b] })).filter(x => x.c);
    return `<div><div class="row-label"><span><strong>${REGION[r]}</strong></span><span class="note">${n} stations</span></div>
      <div class="bar" role="img" aria-label="${REGION[r]}: ${segs.map(x => `${x.c} ${x.b}`).join(", ")}">
        ${segs.map(x => `<div title="${x.b}: ${x.c}" style="width:${x.c / n * 100}%;background:${bandColor(x.i)}"></div>`).join("")}
      </div>
      <div class="note">${segs.map(x => `${x.b} ${x.c}`).join(" · ") || "No stations reporting"}</div></div>`;
  }).join("");
  document.getElementById("dist-note").textContent = "Bars show the share of each side's reporting stations in each band.";

  // Highest readings
  const top = live.filter(s => s.band >= 1).slice(0, 8);
  document.getElementById("worst").innerHTML = (top.length ? top : live.slice(0, 5)).map(s =>
    `<div class="item"><div><div class="name">${esc(s.name)}</div>
      <div class="meta">${REGION[s.region]} · driven by ${SHORT[s.driver]} ${s.values[s.driver]} µg/m³ · ${timeOf(s.time_utc)}</div></div>
      <span class="badge">${sw(s.band)}${s.band_label}</span></div>`).join("")
    || `<p class="note">No stations reporting.</p>`;

  // Drivers
  const drv = Object.entries(S.island.drivers_fair_or_worse);
  const flagged = drv.reduce((a, [, c]) => a + c, 0);
  document.getElementById("drivers").textContent = !S.island.reporting
    ? "No current readings to report."
    : flagged
    ? `Of the ${flagged} stations rated Fair or worse, ${drv.map(([p, c]) => `${c} ${c === 1 ? "is" : "are"} driven by ${NAME[p]}`).join(", ")}. ` +
      "Nitrogen dioxide mostly comes from traffic; fine particles in winter often come from home heating with solid fuel."
    : "Every reporting station is rated Good right now.";

  // Thresholds table
  const t = d.index.thresholds_ugm3;
  document.getElementById("thresholds").innerHTML =
    `<thead><tr><th>Pollutant</th>${bands.map((b, i) => `<th>${sw(i)}${b}</th>`).join("")}</tr></thead><tbody>` +
    Object.entries(t).map(([p, ub]) => `<tr><td>${SHORT[p]}</td>${bands.map((b, i) =>
      `<td>${i === 0 ? `0–${ub[0]}` : i < ub.length ? `${ub[i - 1] + 1}–${ub[i]}` : `over ${ub[ub.length - 1]}`}</td>`).join("")}</tr>`).join("") + "</tbody>";

  drawMap(d.stations);
}).catch(() => {
  document.getElementById("now").innerHTML = `<p class="note">Air quality data couldn't be loaded. Try refreshing.</p>`;
});

function drawMap(stations) {
  if (typeof L === "undefined") {
    document.getElementById("map").innerHTML = `<p class="note" style="padding:16px">The map couldn't load. The figures above are still current.</p>`;
    return;
  }
  const map = L.map("map", { scrollWheelZoom: false }).setView([53.5, -7.6], 6);
  L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 13, attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
  }).addTo(map);
  const pts = [];
  [...stations].sort((a, b) => (a.band ?? -1) - (b.band ?? -1)).forEach(s => {
    const off = s.band === null;
    const vals = Object.entries(s.values).map(([p, v]) => `${SHORT[p]} ${v}`).join(" · ");
    L.circleMarker([s.lat, s.lon], {
      radius: off ? 4 : 6 + s.band, color: off ? css("--muted") : css("--surface"), weight: off ? 1 : 2,
      fillColor: off ? css("--surface") : bandColor(s.band), fillOpacity: 1,
    }).addTo(map).bindPopup(`<strong>${esc(s.name)}</strong><br>${REGION[s.region]} · ${off ? "No recent reading" : `${s.band_label}, driven by ${SHORT[s.driver]}`}<br>${vals} µg/m³<br><span style="color:var(--muted)">Reading ${timeOf(s.time_utc)}</span>`);
    pts.push([s.lat, s.lon]);
  });
  if (pts.length > 2) map.fitBounds(pts, { padding: [20, 20], maxZoom: 8 });
}

// ---------- 7-day history ----------
let HIST = null;
function drawHistory() {
  const el = document.getElementById("history");
  const byHour = {};
  HIST.points.forEach(p => { if (p.region !== "ALL") (byHour[p.hour_utc] ||= {})[p.region] = p; });
  const hours = Object.keys(byHour).sort();
  if (hours.length < 2) { el.innerHTML = `<p class="note" style="padding:8px">The chart fills in as hourly readings build up.</p>`; return; }
  const W = Math.max(300, el.clientWidth - 16), H = 230, m = { t: 12, r: 36, b: 26, l: 40 };
  const iw = W - m.l - m.r, ih = H - m.t - m.b;
  const t0 = Date.parse(hours[0]), t1 = Date.parse(hours[hours.length - 1]);
  const x = h => m.l + (t1 === t0 ? iw / 2 : (Date.parse(h) - t0) / (t1 - t0) * iw), y = v => m.t + ih - v / 100 * ih;
  let grid = "";
  for (let v = 0; v <= 100; v += 25) grid += `<line x1="${m.l}" x2="${W - m.r}" y1="${y(v)}" y2="${y(v)}"/><text x="${m.l - 6}" y="${y(v) + 4}" text-anchor="end">${v}%</text>`;
  const days = [...new Set(hours.map(h => h.slice(0, 10)))];
  const ticks = days.map(dd => { const h = `${dd}T12:00Z`; const t = Date.parse(h); return t < t0 || t > t1 ? "" :
    `<text x="${x(h)}" y="${H - 6}" text-anchor="middle">${new Date(t).toLocaleDateString("en-IE", { weekday: "short" })}</text>`; }).join("");
  const line = r => { let d = "", pen = false; hours.forEach(h => { const p = byHour[h][r];
    if (!p) { pen = false; return; } d += `${pen ? " L" : " M"}${x(h).toFixed(1)},${y(p.good_or_fair_pct).toFixed(1)}`; pen = true; }); return d.trim(); };
  const last = hours[hours.length - 1];
  const ends = ["IE", "NI"].map(r => byHour[last][r] ? `<text x="${x(last) + 6}" y="${y(byHour[last][r].good_or_fair_pct) + 4}" style="fill:var(--text);font-weight:500">${r}</text>` : "").join("");
  el.innerHTML = `<svg viewBox="0 0 ${W} ${H}" aria-hidden="true"><g class="grid">${grid}</g>${ticks}
    <path d="${line("IE")}" fill="none" stroke="var(--ie)" stroke-width="2"/><path d="${line("NI")}" fill="none" stroke="var(--ni)" stroke-width="2"/>${ends}
    <line class="cross" y1="${m.t}" y2="${m.t + ih}" stroke="var(--muted)" opacity="0"/>
    <rect class="hit" x="${m.l}" y="0" width="${iw}" height="${H}" fill="transparent"/></svg>`;
  const svg = el.querySelector("svg"), cross = svg.querySelector(".cross");
  const show = e => {
    const r = svg.getBoundingClientRect(), sx = (e.clientX - r.left) * W / r.width;
    const h = hours.reduce((best, hh) => Math.abs(x(hh) - sx) < Math.abs(x(best) - sx) ? hh : best, hours[0]);
    cross.setAttribute("x1", x(h)); cross.setAttribute("x2", x(h)); cross.setAttribute("opacity", .5);
    const p = byHour[h], when = new Date(h).toLocaleString("en-IE", { weekday: "short", hour: "2-digit", minute: "2-digit", timeZone: "Europe/Dublin" });
    placeTip(`<strong>${when}</strong>` + ["IE", "NI"].map(rg => p[rg]
      ? `<span class="sw" style="background:var(--${rg.toLowerCase()})"></span>${REGION[rg]} ${p[rg].good_or_fair_pct}% (${p[rg].reporting} stations)` : "").filter(Boolean).join("<br>"),
      r.left + x(h) / W * r.width, r.top);
    HIDE = () => { tip.style.opacity = 0; cross.setAttribute("opacity", 0); };
  };
  const hit = svg.querySelector(".hit");
  hit.addEventListener("pointermove", show); hit.addEventListener("pointerdown", show);
  hit.addEventListener("pointerleave", e => { if (e.pointerType === "mouse") HIDE(); });
}
fetch("../../data/air-now/history.json", { cache: "no-store" }).then(r => r.json()).then(h => {
  HIST = h; drawHistory();
  new ResizeObserver(() => drawHistory()).observe(document.getElementById("history"));
}).catch(() => { document.getElementById("history").innerHTML = `<p class="note" style="padding:8px">History will appear after the first few hourly updates.</p>`; });
