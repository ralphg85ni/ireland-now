const css = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
const dark = () => matchMedia("(prefers-color-scheme: dark)").matches;
const LABEL = { D: "DART", S: "Commuter", M: "InterCity", X: "Enterprise" };
const band = m => m >= 10 ? "vlate" : m >= 5 ? "late" : "ok";
const esc = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const pct = (a, b) => b ? Math.round(a / b * 100) : null;
const fmtDay = d => new Date(d + "T12:00:00").toLocaleDateString("en-IE", { weekday: "short", day: "numeric", month: "short" });
function stat(cls, title, value, sub) {
  return `<div class="stat ${cls}"><div class="label">${title}</div><div class="value">${value}</div>${sub ? `<div class="note">${sub}</div>` : ""}</div>`;
}
function delayCard(t, mins) {
  const b = band(mins);
  return `<div class="delay"><div><div class="route">${esc(t.departs)} ${esc(t.origin)} to ${esc(t.destination)}</div>
    <div class="meta">${LABEL[t.type] || t.type} · ${esc(t.code)}${t.where ? " · " + esc(t.where) : ""}</div></div>
    <div class="mins ${b === "ok" ? "" : b}">${mins > 0 ? "+" : ""}${mins} min</div></div>`;
}

// ---------- Tooltip shared by both charts ----------
const tip = document.getElementById("tip");
let HIDE = () => {};
document.addEventListener("pointerdown", e => { if (!e.target.closest(".chart")) HIDE(); });
function placeTip(html, clientX, clientY) {
  tip.innerHTML = html; tip.style.opacity = 1;
  const tw = tip.offsetWidth, th = tip.offsetHeight;
  const px = clientX + window.scrollX, py = clientY + window.scrollY;
  tip.style.left = `${Math.min(Math.max(8, px - tw / 2), document.documentElement.clientWidth - tw - 8)}px`;
  tip.style.top = `${py - th - 14}px`;
}

// ---------- Simple SVG charts ----------
function lineChart(el, pts, color) {
  if (pts.length < 2) { el.innerHTML = `<p class="note" style="padding:8px">The line appears after a couple of checks.</p>`; return; }
  const W = Math.max(300, el.clientWidth - 16), H = 220, m = { t: 12, r: 16, b: 26, l: 40 };
  const iw = W - m.l - m.r, ih = H - m.t - m.b;
  const top = Math.max(20, Math.ceil(Math.max(...pts.map(p => p.v)) / 10) * 10);
  const x = i => m.l + i / (pts.length - 1) * iw, y = v => m.t + ih - v / top * ih;
  let grid = "";
  for (let v = 0; v <= top; v += top > 40 ? 20 : 10) grid += `<line x1="${m.l}" x2="${W - m.r}" y1="${y(v)}" y2="${y(v)}"/><text x="${m.l - 6}" y="${y(v) + 4}" text-anchor="end">${v}%</text>`;
  const step = Math.ceil(pts.length / (W < 420 ? 4 : 7));
  const ticks = pts.map((p, i) => i % step === 0 ? `<text x="${x(i)}" y="${H - 6}" text-anchor="middle">${p.label}</text>` : "").join("");
  const d = pts.map((p, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(p.v).toFixed(1)}`).join(" ");
  el.innerHTML = `<svg viewBox="0 0 ${W} ${H}" aria-hidden="true"><g class="grid">${grid}</g>${ticks}
    <path d="${d}" fill="none" stroke="${color}" stroke-width="2" stroke-linejoin="round"/>
    <line class="cross" y1="${m.t}" y2="${m.t + ih}" stroke="var(--muted)" opacity="0"/>
    <circle class="hd" r="5" fill="${color}" stroke="var(--surface)" stroke-width="2" opacity="0"/>
    <rect class="hit" x="${m.l}" y="0" width="${iw}" height="${H}" fill="transparent"/></svg>`;
  const svg = el.querySelector("svg"), cross = svg.querySelector(".cross"), hd = svg.querySelector(".hd");
  const show = e => {
    const r = svg.getBoundingClientRect(), sx = (e.clientX - r.left) * W / r.width;
    const i = Math.max(0, Math.min(pts.length - 1, Math.round((sx - m.l) / iw * (pts.length - 1)))), p = pts[i];
    cross.setAttribute("x1", x(i)); cross.setAttribute("x2", x(i)); cross.setAttribute("opacity", .5);
    hd.setAttribute("cx", x(i)); hd.setAttribute("cy", y(p.v)); hd.setAttribute("opacity", 1);
    placeTip(p.tip, r.left + x(i) / W * r.width, r.top);
    HIDE = () => { tip.style.opacity = 0; cross.setAttribute("opacity", 0); hd.setAttribute("opacity", 0); };
  };
  const hit = svg.querySelector(".hit");
  hit.addEventListener("pointermove", show); hit.addEventListener("pointerdown", show);
  hit.addEventListener("pointerleave", e => { if (e.pointerType === "mouse") HIDE(); });
}

function barChart(el, bars, color) {
  if (bars.length < 2) { el.innerHTML = `<p class="note" style="padding:8px">Daily bars appear once a couple of days have been recorded.</p>`; return; }
  const W = Math.max(300, el.clientWidth - 16), H = 220, m = { t: 12, r: 12, b: 26, l: 40 };
  const iw = W - m.l - m.r, ih = H - m.t - m.b, slot = iw / bars.length, bw = Math.max(3, Math.min(28, slot - 2));
  const top = Math.max(20, Math.ceil(Math.max(...bars.map(b => b.v)) / 10) * 10);
  const y = v => m.t + ih - v / top * ih;
  let grid = "";
  for (let v = 0; v <= top; v += top > 40 ? 20 : 10) grid += `<line x1="${m.l}" x2="${W - m.r}" y1="${y(v)}" y2="${y(v)}"/><text x="${m.l - 6}" y="${y(v) + 4}" text-anchor="end">${v}%</text>`;
  const step = Math.ceil(bars.length / (W < 420 ? 4 : 8));
  const body = bars.map((b, i) => {
    const cx = m.l + slot * i + slot / 2, h = Math.max(1, ih - (y(b.v) - m.t));
    const r = Math.min(4, bw / 2);
    const top_ = m.t + ih - h;
    const path = `M${cx - bw / 2},${m.t + ih} V${top_ + r} Q${cx - bw / 2},${top_} ${cx - bw / 2 + r},${top_} H${cx + bw / 2 - r} Q${cx + bw / 2},${top_} ${cx + bw / 2},${top_ + r} V${m.t + ih} Z`;
    return `<path d="${path}" fill="${color}"/><rect class="bh" data-i="${i}" x="${m.l + slot * i}" y="${m.t}" width="${slot}" height="${ih}" fill="transparent"/>` +
      (i % step === 0 ? `<text x="${cx}" y="${H - 6}" text-anchor="middle">${b.label}</text>` : "");
  }).join("");
  el.innerHTML = `<svg viewBox="0 0 ${W} ${H}" aria-hidden="true"><g class="grid">${grid}</g>${body}</svg>`;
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

// ---------- Live snapshot ----------
fetch("../../data/trains-now/live.json", { cache: "no-store" }).then(r => r.json()).then(d => {
  const o = d.overall, when = new Date(d.time_local);
  const time = when.toLocaleTimeString("en-IE", { hour: "2-digit", minute: "2-digit" });
  document.getElementById("now").innerHTML =
    stat("", "Trains running", o.running, `at ${time}`) +
    stat("ie", "On time", o.running ? `${pct(o.on_time, o.running)}%` : "–", "under 5 minutes late") +
    stat("ni", "Very late", o.very_late, "10 minutes or more");
  document.getElementById("now-note").textContent = o.running
    ? `Average delay ${o.avg_late_mins} minutes. Updated ${when.toLocaleString("en-IE", { weekday: "short", hour: "2-digit", minute: "2-digit" })}, Irish time.`
    : "No trains are running at the moment. Services usually start around 5am.";
  const rows = Object.entries(d.by_type).map(([k, s]) =>
    `<tr><td>${k}</td><td>${s.running}</td><td>${pct(s.on_time, s.running) ?? "–"}%</td><td>${s.very_late}</td></tr>`).join("");
  document.getElementById("types").innerHTML =
    `<thead><tr><th>Service</th><th>Running</th><th>On time</th><th>Very late</th></tr></thead><tbody>${rows || `<tr><td colspan="4">No trains running.</td></tr>`}</tbody>`;

  const late = d.trains.filter(t => t.late_mins >= 5);
  document.getElementById("delays").innerHTML = late.length
    ? late.slice(0, 8).map(t => delayCard(t, t.late_mins)).join("")
    : `<p class="note">No train is 5 or more minutes late right now.</p>`;

  const ent = d.trains.filter(t => t.type === "X");
  if (ent.length) {
    document.getElementById("enterprise").insertAdjacentHTML("afterend",
      `<div class="delays" style="margin-top:12px">${ent.slice(0, 6).map(t => delayCard(t, t.late_mins)).join("")}</div>`);
  }

  drawMap(d.trains);
}).catch(() => {
  document.getElementById("now").innerHTML = `<p class="note">Live data couldn't be loaded. Try refreshing.</p>`;
});

function drawMap(trains) {
  if (typeof L === "undefined") {
    document.getElementById("map").innerHTML = `<p class="note" style="padding:16px">The map couldn't load. The figures above are still current.</p>`;
    return;
  }
  const map = L.map("map", { scrollWheelZoom: false, attributionControl: true }).setView([53.35, -7.6], 6);
  L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 14,
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
  }).addTo(map);
  const pts = [], groups = new Map();
  trains.forEach(t => {
    if (!t.lat || !t.lon) return;
    const key = `${t.lat.toFixed(4)},${t.lon.toFixed(4)}`;
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(t);
  });
  // Trains reported at the same station get a small ring of pixel offsets, kept on zoom.
  const placed = [];
  groups.forEach(group => {
    group.sort((a, b) => a.late_mins - b.late_mins);
    const n = group.length, ring = n > 1 ? 8 + n * 1.5 : 0;
    group.forEach((t, i) => {
      const angle = -Math.PI / 2 + (2 * Math.PI * i) / n;
      const b = band(t.late_mins);
      const marker = L.circleMarker([t.lat, t.lon], {
        radius: b === "vlate" ? 8 : b === "late" ? 7 : 5.5, color: css("--surface"), weight: 2,
        fillColor: css(b === "vlate" ? "--vlate" : b === "late" ? "--late" : "--ok"), fillOpacity: 1,
      }).bindPopup(`<strong>${esc(t.departs)} ${esc(t.origin)} to ${esc(t.destination)}</strong><br>${LABEL[t.type]} · ${t.late_mins} min ${t.late_mins < 0 ? "early" : "late"}<br>${esc(t.where)}${n > 1 ? `<br><span style="color:var(--muted)">${n} trains reported here</span>` : ""}`);
      placed.push({ marker, base: L.latLng(t.lat, t.lon), dx: Math.cos(angle) * ring, dy: Math.sin(angle) * ring, late: t.late_mins });
      pts.push([t.lat, t.lon]);
    });
  });
  const spread = () => placed.forEach(p => {
    if (!p.dx && !p.dy) { p.marker.setLatLng(p.base); return; }
    const pt = map.latLngToLayerPoint(p.base).add([p.dx, p.dy]);
    p.marker.setLatLng(map.layerPointToLatLng(pt));
  });
  // Draw late trains on top: on time first, very late last.
  placed.sort((a, b) => a.late - b.late).forEach(p => p.marker.addTo(map));
  map.on("zoomend viewreset", spread);
  if (pts.length > 2) map.fitBounds(pts, { padding: [24, 24], maxZoom: 9 });
  spread();
}

// ---------- Today and last 30 days ----------
let SUMMARY = null;
function drawSummary() {
  const s = SUMMARY;
  lineChart(document.getElementById("day-chart"),
    s.today_checks.map(c => ({ v: c.late_pct, label: c.time, tip: `<strong>${c.time}</strong>${c.late_pct}% late · ${c.running} running` })), css("--ni"));
  const days = s.daily.filter(d => d.ALL && d.ALL.trains >= 20);
  barChart(document.getElementById("month-chart"),
    days.map(d => ({ v: d.ALL.late_pct, label: new Date(d.date + "T12:00").getDate(),
      tip: `<strong>${fmtDay(d.date)}</strong>${d.ALL.late_pct}% late · ${d.ALL.very_late} very late · ${d.ALL.trains} trains` })), css("--ie"));
  document.getElementById("month-note").textContent = days.length
    ? `Recording since ${fmtDay(days[0].date)}. Only days with at least 20 trains seen are shown.`
    : "Recording started recently; the first full day appears tomorrow.";
}
fetch("../../data/trains-now/summary.json", { cache: "no-store" }).then(r => r.json()).then(s => {
  SUMMARY = s; drawSummary();
  new ResizeObserver(() => drawSummary()).observe(document.getElementById("day-chart"));
  document.getElementById("worst").innerHTML = s.worst_today.filter(t => t.worst_late_mins >= 5).length
    ? s.worst_today.filter(t => t.worst_late_mins >= 5).map(t => delayCard(t, t.worst_late_mins)).join("")
    : `<p class="note">No train has been 5 or more minutes late at a check today.</p>`;
});

// ---------- NI feed status ----------
fetch("../../data/trains-now/ni-status.json", { cache: "no-store" }).then(r => r.json()).then(n => {
  const since = n.first_failed ? new Date(n.first_failed + "T12:00").toLocaleDateString("en-IE", { day: "numeric", month: "long", year: "numeric" }) : null;
  document.getElementById("ni").innerHTML = n.available
    ? `<h3>The feed is back</h3><p>The NI Railways real-time feed on OpenDataNI responded on ${esc(n.checked_date)}. Northern Ireland trains are next on the list.</p>`
    : `<h3>No open live feed</h3><p>NI Railways' real-time feed on OpenDataNI has returned errors at every daily check${since ? ` since ${since}` : ""}. Translink's own apps show live times, but there's no working open feed to build an all-island view from. This page checks daily and will add Northern Ireland when the feed returns.</p>`;
}).catch(() => {});
