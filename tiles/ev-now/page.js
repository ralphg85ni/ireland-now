const css = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const fmt = n => Number(n).toLocaleString("en-IE");
const pct = (a, b, dp = 0) => b ? (a / b * 100).toFixed(dp) : "–";
const local = (iso, opts) => new Date(iso).toLocaleString("en-IE", { timeZone: "Europe/Dublin", ...opts });
const timeOf = iso => local(iso, { hour: "2-digit", minute: "2-digit" });
const dayTime = iso => local(iso, { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
const STATES = [
  ["free", "Free", "--s-free"], ["in_use", "In use", "--s-use"], ["out", "Out of order", "--s-out"], ["unknown", "Not reporting", null],
];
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

const get = f => fetch(`../../data/ev-now/${f}`, { cache: "no-store" }).then(r => { if (!r.ok) throw new Error(f); return r.json(); });

// ---------- Right now, counties, operators, dead sites ----------
Promise.all([get("live.json"), get("summary.json").catch(() => null)]).then(([d, sum]) => {
  const I = d.island, F = d.fast;
  document.getElementById("now").innerHTML =
    stat("Public chargers reporting", fmt(I.total), `at ${fmt(d.sites_reporting)} sites`) +
    stat("Free", fmt(I.free), `${pct(I.free, I.total)}% of chargers`) +
    stat("In use", fmt(I.in_use), `${pct(I.in_use, I.total)}% of chargers`) +
    stat("Out of order", fmt(I.out), `${pct(I.out, I.total, 1)}% of chargers`) +
    stat(`Fast chargers in use`, `${fmt(F.in_use)}`, `of ${fmt(F.total)} rated ${d.fast_kw} kW or more; ${fmt(F.out)} out of order`);

  const bar = document.getElementById("bar");
  bar.setAttribute("aria-label", STATES.map(([k, l]) => `${l} ${I[k]}`).join(", "));
  bar.innerHTML = STATES.filter(([k]) => I[k]).map(([k, l, v]) =>
    `<div title="${l}: ${fmt(I[k])}" style="width:${I[k] / I.total * 100}%;background:${v ? css(v) : "transparent"};${v ? "" : "box-shadow: inset 0 0 0 1px var(--border)"}"></div>`).join("");
  document.getElementById("bar-key").innerHTML = STATES.map(([k, l, v]) =>
    `<span><span class="sw" style="${v ? `background:${css(v)}` : "box-shadow: inset 0 0 0 1px var(--muted)"}"></span>${l} ${fmt(I[k])}</span>`).join("");
  document.getElementById("now-note").textContent =
    `As of ${timeOf(d.updated_utc)}, Irish time. ` +
    (I.long_out ? `${fmt(I.long_out)} chargers have been out of order for ${d.long_out_days} days or more. ` : "") +
    `Ireland only: Northern Ireland's chargers aren't in this feed (see below).`;

  // Counties
  const hist = sum ? sum.last_30_days : {};
  const histDays = Math.max(0, ...Object.values(hist).map(h => h.days));
  const showHist = histDays >= 3;
  const rows = Object.entries(d.areas).map(([id, a]) => ({ id, ...a, out_pct: a.out / a.total * 100,
    avg: showHist && hist[id] ? hist[id].out_pct : null }));
  const cols = [
    ["name", "County", r => `<a href="../../area/${r.id}/">${esc(r.name)}</a>`, false],
    ["total", "Chargers", r => fmt(r.total), true],
    ["free", "Free", r => fmt(r.free), true],
    ["in_use", "In use", r => fmt(r.in_use), true],
    ["out", "Out of order", r => fmt(r.out), true],
    ["unknown", "Not reporting", r => fmt(r.unknown), true],
    ["out_pct", "Out of order now", r => `${r.out_pct.toFixed(1)}%`, true],
  ];
  if (showHist) cols.push(["avg", `Average, last ${histDays} days`, r => r.avg == null ? "–" : `${r.avg.toFixed(1)}%`, true]);
  let sortKey = "out_pct";
  const table = document.getElementById("counties");
  const draw = () => {
    const sorted = [...rows].sort((a, b) => sortKey === "name" ? a.name.localeCompare(b.name) : (b[sortKey] ?? -1) - (a[sortKey] ?? -1));
    table.innerHTML = `<thead><tr>${cols.map(([k, l, , n]) => `<th class="${n ? "num" : ""}"><button data-k="${k}" ${k === sortKey ? 'aria-sort="descending"' : ""}>${l}</button></th>`).join("")}</tr></thead>
      <tbody>${sorted.map(r => `<tr>${cols.map(([, , f, n]) => `<td class="${n ? "num" : ""}">${f(r)}</td>`).join("")}</tr>`).join("")}</tbody>`;
    table.querySelectorAll("th button").forEach(b => b.addEventListener("click", () => { sortKey = b.dataset.k; draw(); }));
  };
  draw();
  document.getElementById("county-note").textContent = "Free, in use, out of order and not reporting add up to each county's chargers. Tap a column heading to sort. " + (showHist
    ? `The average is the share out of order across every 15-minute check over the last ${histDays} days.`
    : "A column with each county's average over the last 30 days appears once a few days of checks have built up.");

  // Dead sites
  const dead = d.sites_all_out || [];
  const started = new Date(d.out_record_started_utc || d.updated_utc);
  document.getElementById("dead-note").textContent = dead.length
    ? `${dead.length} site${dead.length === 1 ? "" : "s"} where no charger works right now. "Since" is when we first saw the last of its chargers out of order` +
      ` (our record began ${local(started, { day: "numeric", month: "long" })}).`
    : "None right now.";
  const item = s => `<div class="item"><div>
      <div class="name">${esc(s.name)}</div>
      <div class="meta">${esc([s.town, d.areas[s.area]?.name].filter(Boolean).filter((x, i, a) => a.indexOf(x) === i).join(", "))} · ${esc(s.operator)} · ${s.chargers} charger${s.chargers === 1 ? "" : "s"}</div></div>
      <div class="meta" style="white-space:nowrap">since ${s.since_utc ? dayTime(s.since_utc) : "–"}</div></div>`;
  const deadEl = document.getElementById("dead");
  const showDead = all => {
    deadEl.innerHTML = (all ? dead : dead.slice(0, 8)).map(item).join("") +
      (!all && dead.length > 8 ? `<button class="more" type="button">Show all ${dead.length}</button>` : "");
    deadEl.querySelector(".more")?.addEventListener("click", () => showDead(true));
  };
  showDead(false);

  // Operators
  const ops = d.operators.filter(o => o.total);
  document.getElementById("operators").innerHTML = `<thead><tr><th>Operator</th><th class="num">Chargers</th><th class="num">Free</th><th class="num">In use</th><th class="num">Out of order</th><th class="num">Not reporting</th><th class="num">Share out of order</th></tr></thead>
    <tbody>${ops.map(o => `<tr><td>${esc(o.name)}</td><td class="num">${fmt(o.total)}</td><td class="num">${fmt(o.free)}</td><td class="num">${fmt(o.in_use)}</td><td class="num">${fmt(o.out)}</td><td class="num">${fmt(o.unknown)}</td><td class="num">${pct(o.out, o.total, 1)}%</td></tr>`).join("")}</tbody>`;

  // Recent chart
  if (sum && sum.recent) { RECENT = sum.recent; drawRecent(); new ResizeObserver(drawRecent).observe(document.getElementById("recent")); }
  else document.getElementById("recent").innerHTML = `<p class="note" style="padding:8px">The chart fills in as checks build up.</p>`;
}).catch(() => {
  document.getElementById("now").innerHTML = `<p class="note">Couldn't load the charger data. Try refreshing.</p>`;
});

// ---------- 48-hour chart ----------
let RECENT = null;
function drawRecent() {
  const el = document.getElementById("recent");
  const pts = RECENT.map(r => ({ t: Date.parse(r[0]), iso: r[0], total: r[1], in_use: r[3], out: r[4] }));
  if (pts.length < 2) { el.innerHTML = `<p class="note" style="padding:8px">The chart fills in as checks build up, one every 15 minutes.</p>`; return; }
  const W = Math.max(300, el.clientWidth - 16), H = 230, m = { t: 12, r: 96, b: 26, l: 44 };
  const iw = W - m.l - m.r, ih = H - m.t - m.b;
  const t0 = pts[0].t, t1 = pts[pts.length - 1].t;
  const top = Math.max(10, ...pts.map(p => Math.max(p.in_use, p.out)));
  const step = [10, 25, 50, 100, 200, 250, 500, 1000].find(s => top / s <= 5) || 2000;
  const ymax = Math.ceil(top / step) * step;
  const x = t => m.l + (t - t0) / (t1 - t0) * iw, y = v => m.t + ih - v / ymax * ih;
  let grid = "";
  for (let v = 0; v <= ymax; v += step) grid += `<line x1="${m.l}" x2="${m.l + iw}" y1="${y(v)}" y2="${y(v)}"/><text x="${m.l - 6}" y="${y(v) + 4}" text-anchor="end">${fmt(v)}</text>`;
  let ticks = "";
  const d0 = new Date(t0); d0.setUTCMinutes(0, 0, 0);
  for (let t = d0.getTime(); t <= t1; t += 3600e3) {
    const h = Number(local(t, { hour: "numeric", hourCycle: "h23" }));
    if (t < t0 || h % 6) continue;
    ticks += `<text x="${x(t)}" y="${H - 6}" text-anchor="middle">${h === 0 ? local(t, { weekday: "short" }) : `${String(h).padStart(2, "0")}:00`}</text>`;
  }
  // gaps over 45 minutes break the line rather than drawing across a missing stretch
  const path = k => pts.map((p, i) => `${i && p.t - pts[i - 1].t <= 45 * 60e3 ? "L" : "M"}${x(p.t).toFixed(1)},${y(p[k]).toFixed(1)}`).join("");
  const last = pts[pts.length - 1];
  let ly = { in_use: y(last.in_use), out: y(last.out) };
  if (Math.abs(ly.in_use - ly.out) < 16) { const mid = (ly.in_use + ly.out) / 2, up = ly.in_use <= ly.out; ly.in_use = mid + (up ? -8 : 8); ly.out = mid + (up ? 8 : -8); }
  el.innerHTML = `<svg viewBox="0 0 ${W} ${H}" aria-hidden="true"><g class="grid">${grid}</g>${ticks}
    <path d="${path("in_use")}" fill="none" stroke="var(--l-use)" stroke-width="2" stroke-linejoin="round"/>
    <path d="${path("out")}" fill="none" stroke="var(--l-out)" stroke-width="2" stroke-linejoin="round"/>
    <text x="${x(last.t) + 8}" y="${ly.in_use + 4}" style="fill:var(--text);font-weight:500">In use ${fmt(last.in_use)}</text>
    <text x="${x(last.t) + 8}" y="${ly.out + 4}" style="fill:var(--text);font-weight:500">Out ${fmt(last.out)}</text>
    <line class="cross" y1="${m.t}" y2="${m.t + ih}" stroke="var(--muted)" opacity="0"/>
    <rect class="hit" x="${m.l}" y="0" width="${iw}" height="${H}" fill="transparent"/></svg>`;
  const svg = el.querySelector("svg"), cross = svg.querySelector(".cross");
  const show = e => {
    const r = svg.getBoundingClientRect(), sx = (e.clientX - r.left) * W / r.width;
    const p = pts.reduce((b, q) => Math.abs(x(q.t) - sx) < Math.abs(x(b.t) - sx) ? q : b, pts[0]);
    cross.setAttribute("x1", x(p.t)); cross.setAttribute("x2", x(p.t)); cross.setAttribute("opacity", .5);
    placeTip(`<strong>${dayTime(p.iso)}</strong><br><span class="sw" style="background:var(--l-use)"></span>In use ${fmt(p.in_use)}` +
      `<br><span class="sw" style="background:var(--l-out)"></span>Out of order ${fmt(p.out)}<br>of ${fmt(p.total)} reporting`, r.left + x(p.t) / W * r.width, r.top);
    HIDE = () => { tip.style.opacity = 0; cross.setAttribute("opacity", 0); };
  };
  const hit = svg.querySelector(".hit");
  hit.addEventListener("pointermove", show); hit.addEventListener("pointerdown", show);
  hit.addEventListener("pointerleave", e => { if (e.pointerType === "mouse") HIDE(); });
}

// ---------- Map ----------
const CLASSES = [
  ["all out", "Every charger out of order", "--s-out", s => s.n && s.out === s.n],
  ["some out", "Some out of order", "--s-some", s => s.out > 0],
  ["in use", "Some in use", "--s-use", s => s.in_use > 0],
  ["free", "All free or not reporting", "--s-free", () => true],
];
get("map.json").then(m => {
  const map = L.map("map", { scrollWheelZoom: false, attributionControl: true }).setView([53.4, -8.0], 7);
  L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 16, attribution: "© OpenStreetMap contributors" }).addTo(map);
  const sites = m.sites.map(r => { const s = Object.fromEntries(m.fields.map((f, i) => [f, r[i]])); s.n = s.free + s.in_use + s.out + s.unknown;
    s.cls = CLASSES.findIndex(c => c[3](s)); return s; });
  sites.sort((a, b) => b.cls - a.cls);     // problems drawn last, on top
  for (const s of sites) {
    const c = CLASSES[s.cls];
    L.circleMarker([s.lat, s.lon], { radius: s.cls <= 1 ? 6 : 4.5, weight: 1.5, color: css("--surface"), fillColor: css(c[2]), fillOpacity: s.cls === 3 ? .7 : .95 })
      .bindPopup(`<strong>${esc(s.name)}</strong><br>${esc(s.town)} · ${esc(s.operator)}<br>` +
        [["free", "free"], ["in_use", "in use"], ["out", "out of order"], ["unknown", "not reporting"]].filter(([k]) => s[k]).map(([k, l]) => `${s[k]} ${l}`).join(" · "))
      .addTo(map);
  }
  const counts = CLASSES.map((c, i) => sites.filter(s => s.cls === i).length);
  document.getElementById("map-key").innerHTML = CLASSES.map((c, i) => `<span><span class="sw" style="background:${css(c[2])}"></span>${c[1]} (${fmt(counts[i])})</span>`).join("");
}).catch(() => { document.getElementById("map").innerHTML = `<p class="note" style="padding:12px">Couldn't load the map.</p>`; });
