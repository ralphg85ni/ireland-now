const css = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const fmt = n => Number(n).toLocaleString("en-IE");
const pct = (a, b, dp = 0) => b ? (a / b * 100).toFixed(dp) : "–";
const local = (iso, opts) => new Date(iso).toLocaleString("en-IE", { timeZone: "Europe/Dublin", ...opts });
const timeOf = iso => local(iso, { hour: "2-digit", minute: "2-digit" });
const dayTime = iso => local(iso, { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
function stat(title, value, sub) {
  return `<div class="stat"><div class="label">${title}</div><div class="value">${value}</div>${sub ? `<div class="note">${sub}</div>` : ""}</div>`;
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

const get = f => fetch(`../../data/bikes-now/${f}`, { cache: "no-store" }).then(r => { if (!r.ok) throw new Error(f); return r.json(); });
const CITIES = { dublin: ["Dublin", "--l-dub"], belfast: ["Belfast", "--l-bel"] };
const MIN_DAYS = 7;
const CLASSES = [
  ["Empty: no bike to take", "--s-empty", s => s.bikes === 0],
  ["Full: no space to leave one", "--s-full", s => s.spaces === 0],
  ["Bikes and spaces", "--s-ok", () => true],
];

// ---------- Line chart: one line per city, share of stations or checks ----------
function lines(el, series, { xLabel, ticks, gap, empty }) {
  const all = series.flatMap(s => s.pts);
  if (all.length < 2 || series.every(s => s.pts.length < 2)) { el.innerHTML = `<p class="note" style="padding:8px">${empty}</p>`; return; }
  const W = Math.max(300, el.clientWidth - 16), H = 230, m = { t: 12, r: 12, b: 26, l: 44 };
  const iw = W - m.l - m.r, ih = H - m.t - m.b;
  const x0 = Math.min(...all.map(p => p.x)), x1 = Math.max(...all.map(p => p.x));
  const top = Math.max(10, ...all.map(p => p.y)), step = top > 50 ? 25 : top > 20 ? 10 : 5, ymax = Math.ceil(top / step) * step;
  const x = v => m.l + (v - x0) / (x1 - x0 || 1) * iw, y = v => m.t + ih - v / ymax * ih;
  let grid = "";
  for (let v = 0; v <= ymax; v += step) grid += `<line x1="${m.l}" x2="${m.l + iw}" y1="${y(v)}" y2="${y(v)}"/><text x="${m.l - 6}" y="${y(v) + 4}" text-anchor="end">${v}%</text>`;
  const marks = ticks(x0, x1).map(([v, l]) => `<text x="${x(v)}" y="${H - 6}" text-anchor="middle">${l}</text>`).join("");
  const path = pts => pts.map((p, i) => `${i && p.x - pts[i - 1].x <= gap ? "L" : "M"}${x(p.x).toFixed(1)},${y(p.y).toFixed(1)}`).join("");
  el.innerHTML = `<svg viewBox="0 0 ${W} ${H}" aria-hidden="true"><g class="grid">${grid}</g>${marks}
    ${series.map(s => `<path d="${path(s.pts)}" fill="none" stroke="var(${s.colour})" stroke-width="2" stroke-linejoin="round"/>`).join("")}
    <line class="cross" y1="${m.t}" y2="${m.t + ih}" stroke="var(--muted)" opacity="0"/>
    <rect class="hit" x="${m.l}" y="0" width="${iw}" height="${H}" fill="transparent"/></svg>`;
  const svg = el.querySelector("svg"), cross = svg.querySelector(".cross");
  const show = e => {
    const r = svg.getBoundingClientRect(), sx = (e.clientX - r.left) * W / r.width;
    const at = all.reduce((b, q) => Math.abs(x(q.x) - sx) < Math.abs(x(b.x) - sx) ? q : b, all[0]).x;
    cross.setAttribute("x1", x(at)); cross.setAttribute("x2", x(at)); cross.setAttribute("opacity", .5);
    const rows = series.map(s => [s, s.pts.find(p => Math.abs(p.x - at) <= gap / 3)]).filter(([, p]) => p)
      .map(([s, p]) => `<br><span class="sw" style="background:var(${s.colour})"></span>${s.name} ${p.y}%`).join("");
    placeTip(`<strong>${xLabel(at)}</strong>${rows}`, r.left + x(at) / W * r.width, r.top);
    HIDE = () => { tip.style.opacity = 0; cross.setAttribute("opacity", 0); };
  };
  const hit = svg.querySelector(".hit");
  hit.addEventListener("pointermove", show); hit.addEventListener("pointerdown", show);
  hit.addEventListener("pointerleave", e => { if (e.pointerType === "mouse") HIDE(); });
}
const responsive = (el, draw) => { draw(); new ResizeObserver(draw).observe(el); };

// ---------- Right now, map and station table ----------
let map, dots, DATA, city = "dublin", showAll = false;
function drawCity() {
  const c = DATA.cities[city], list = c?.station_list || [];
  document.querySelectorAll("#pick button").forEach(b => b.setAttribute("aria-pressed", b.dataset.city === city));
  const table = document.getElementById("stations");
  table.innerHTML = list.length
    ? `<thead><tr><th>Station</th><th class="num">Bikes</th><th class="num">Electric</th><th class="num">Spaces</th></tr></thead><tbody>${
        [...list].sort((a, b) => a.bikes - b.bikes || a.name.localeCompare(b.name)).slice(0, showAll ? list.length : 15).map(s =>
          `<tr><td>${esc(s.name)}</td><td class="num">${fmt(s.bikes)}</td><td class="num">${fmt(s.ebikes)}</td><td class="num">${fmt(s.spaces)}</td></tr>`).join("")}</tbody>`
    : `<tbody><tr><td>${c?.closed ? "The scheme is closed right now." : "No reading yet."}</td></tr></tbody>`;
  const more = document.getElementById("more");
  more.hidden = showAll || list.length <= 15;
  more.textContent = `Show all ${list.length} stations`;
  const cls = s => CLASSES.findIndex(k => k[2](s));
  document.getElementById("map-key").innerHTML = CLASSES.map((k, i) =>
    `<span><span class="sw" style="background:${css(k[1])}"></span>${k[0]} (${list.filter(s => cls(s) === i).length})</span>`).join("");
  if (!map) return;
  dots.clearLayers();
  const placed = list.filter(s => s.lat != null);
  for (const s of [...placed].sort((a, b) => cls(b) - cls(a))) {
    L.circleMarker([s.lat, s.lon], { radius: 6, weight: 1.5, color: css("--surface"), fillColor: css(CLASSES[cls(s)][1]), fillOpacity: .95 })
      .bindPopup(`<strong>${esc(s.name)}</strong><br>${s.bikes} bike${s.bikes === 1 ? "" : "s"} (${s.ebikes} electric) · ${s.spaces} space${s.spaces === 1 ? "" : "s"}`)
      .addTo(dots);
  }
  if (placed.length) map.fitBounds(placed.map(s => [s.lat, s.lon]), { padding: [20, 20] });
}

get("live.json").then(d => {
  DATA = d;
  document.getElementById("now").innerHTML = Object.entries(CITIES).map(([k, [name]]) => {
    const c = d.cities[k];
    if (!c) return stat(name, "–", "No reading yet");
    if (c.closed) return stat(name, "Closed", `As of ${timeOf(c.updated_utc)}`);
    return stat(`Bikes in ${name}`, fmt(c.bikes), `${fmt(c.ebikes)} electric, at ${fmt(c.stations)} stations`) +
      stat(`${name}: empty or full`, `${fmt(c.empty)} / ${fmt(c.full)}`, `stations with no bike / no space`);
  }).join("");
  document.getElementById("now-note").textContent = Object.entries(CITIES).filter(([k]) => d.cities[k])
    .map(([k, [name]]) => `${name} as of ${dayTime(d.cities[k].updated_utc)}`).join("; ") + ".";
  try {
    map = L.map("map", { scrollWheelZoom: false }).setView([53.35, -6.26], 12);
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 18, attribution: "© OpenStreetMap contributors" }).addTo(map);
    dots = L.layerGroup().addTo(map);
  } catch { map = null; }
  document.querySelectorAll("#pick button").forEach(b => b.addEventListener("click", () => { city = b.dataset.city; showAll = false; drawCity(); }));
  document.getElementById("more").addEventListener("click", () => { showAll = true; drawCity(); });
  drawCity();
}).catch(() => {
  document.getElementById("now").innerHTML = `<p class="note">Couldn't load the bike data. Try refreshing.</p>`;
});

// ---------- The record ----------
get("summary.json").then(s => {
  const recent = document.getElementById("recent");
  responsive(recent, () => lines(recent, Object.entries(CITIES).map(([k, [name, colour]]) => ({ name, colour,
    pts: s.recent.filter(r => r[1] === k && r[2]).map(r => ({ x: Date.parse(r[0]), y: +(r[4] / r[2] * 100).toFixed(1) })) })), {
    gap: 45 * 60e3, xLabel: t => dayTime(t), empty: "The chart fills in as readings build up, one every 15 minutes.",
    ticks: (a, b) => {
      const out = [];
      for (let t = Math.ceil(a / 36e5) * 36e5; t <= b; t += 36e5) {
        const h = Number(local(t, { hour: "numeric", hourCycle: "h23" }));
        if (h % 6 === 0) out.push([t, h === 0 ? local(t, { weekday: "short" }) : `${String(h).padStart(2, "0")}:00`]);
      }
      return out;
    } }));

  const days = Math.max(0, ...Object.values(s.cities).map(c => c.days));
  const ready = days >= MIN_DAYS;
  const so = `${days} day${days === 1 ? "" : "s"} recorded so far`;
  document.getElementById("hours-note").textContent = ready
    ? `Share of readings that found a station empty, by hour, on weekdays over the last one to two months.`
    : `This shows which hours stations run out, once there are ${MIN_DAYS} days of readings (${so}).`;
  const hours = document.getElementById("hours");
  if (ready) responsive(hours, () => lines(hours, Object.entries(CITIES).map(([k, [name, colour]]) => ({ name, colour,
    pts: s.hours.filter(r => r[0] === k && r[1] === "weekday").map(r => ({ x: r[2], y: r[3] })) })), {
    gap: 1, xLabel: h => `${String(h).padStart(2, "0")}:00`, empty: "No weekday readings yet.",
    ticks: () => [0, 6, 12, 18, 23].map(h => [h, `${String(h).padStart(2, "0")}:00`]) }));
  else hours.hidden = true;
  if (!ready) hours.previousElementSibling.hidden = true;

  document.getElementById("rank-note").textContent = ready
    ? `Share of readings over the last 30 days. ${so[0].toUpperCase() + so.slice(1)}, so treat it as an early picture.`
    : `Appears once there are ${MIN_DAYS} days of readings (${so}).`;
  if (!ready) return;
  for (const [id, key, field, head] of [["empty", "most_empty", "empty_pct", "Often empty"], ["full", "most_full", "full_pct", "Often full"]]) {
    const rows = Object.entries(CITIES).flatMap(([k, [name]]) => (s.cities[k]?.[key] || []).filter(x => x[field] > 0).map(x => ({ ...x, city: name })))
      .sort((a, b) => b[field] - a[field]).slice(0, 10);
    document.getElementById(id).innerHTML = `<thead><tr><th>${head}</th><th>City</th><th class="num">Share of readings</th></tr></thead>
      <tbody>${rows.map(x => `<tr><td>${esc(x.name)}</td><td>${x.city}</td><td class="num">${x[field]}%</td></tr>`).join("")}</tbody>`;
  }
}).catch(() => {
  document.getElementById("recent").innerHTML = `<p class="note" style="padding:8px">The chart fills in as readings build up.</p>`;
});
