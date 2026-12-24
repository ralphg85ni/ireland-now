const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const fmt = n => Number(n).toLocaleString("en-IE");
const pct = (a, b) => b ? Math.round(a / b * 100) : null;
const local = (iso, opts) => new Date(iso).toLocaleString("en-IE", { timeZone: "Europe/Dublin", ...opts });
const timeOf = iso => local(iso, { hour: "2-digit", minute: "2-digit" });
const dayTime = iso => local(iso, { weekday: "short", hour: "2-digit", minute: "2-digit" });
const OPS = [["Dublin Bus", "--op1", "op1"], ["Go-Ahead Ireland", "--op2", "op2"], ["Bus Éireann", "--op3", "op3"]];
const MIN_BUSES = 10;      // fewer running than this: too few to give a share
function stat(title, value, sub) {
  return `<div class="stat"><div class="label">${title}</div><div class="value">${value}</div>${sub ? `<div class="note">${sub}</div>` : ""}</div>`;
}
const share = b => b.running >= MIN_BUSES ? `${pct(b.late, b.running)}%` : "–";

// ---------- Tooltip ----------
const tip = document.getElementById("tip");
let HIDE = () => {};
document.addEventListener("pointerdown", e => { if (!e.target.closest(".chart")) HIDE(); });
function placeTip(html, clientX, clientY) {
  tip.innerHTML = html; tip.style.opacity = 1;
  const tw = tip.offsetWidth, th = tip.offsetHeight;
  tip.style.left = `${Math.min(Math.max(8, clientX + window.scrollX - tw / 2), document.documentElement.clientWidth - tw - 8)}px`;
  tip.style.top = `${clientY + window.scrollY - th - 14}px`;
}

const get = f => fetch(`../../data/buses-now/${f}`, { cache: "no-store" }).then(r => { if (!r.ok) throw new Error(f); return r.json(); });

Promise.all([get("live.json"), get("summary.json").catch(() => null)]).then(([d, sum]) => {
  const A = d.all;
  document.getElementById("now").innerHTML =
    stat("Buses running", fmt(A.running), A.not_left ? `plus ${fmt(A.not_left)} due to have left that haven't yet` : "being tracked now") +
    stat("Late", share(A), A.running ? `${fmt(A.late)} buses 5+ minutes behind` : "") +
    stat("Very late", A.running >= MIN_BUSES ? `${pct(A.very_late, A.running)}%` : "–", `${fmt(A.very_late)} buses 10+ minutes behind`) +
    stat("Early", A.running >= MIN_BUSES ? `${pct(A.early, A.running)}%` : "–", `${fmt(A.early)} buses 2+ minutes ahead`) +
    stat("Cancelled today", fmt(A.cancelled_today), "trips, so far");
  document.getElementById("now-note").textContent = `As of ${timeOf(d.updated_utc)}, Irish time.` +
    (A.running < MIN_BUSES ? " Few buses are running at this hour, so shares aren't shown." : "") + " Ireland only for now.";

  // Operators
  const hist = sum ? sum.last_30_days : {};
  const days = Math.max(0, ...Object.values(hist).map(h => h.days));
  const showHist = days >= 3;
  document.getElementById("operators").innerHTML = `<thead><tr><th>Operator</th><th class="num">Running</th><th class="num">On time</th><th class="num">Late</th><th class="num">Early</th><th class="num">Late now</th><th class="num">Cancelled today</th>${showHist ? `<th class="num">Late, last ${days} days</th>` : ""}</tr></thead>
    <tbody>${OPS.map(([op]) => { const b = d.operators[op] || { running: 0, on_time: 0, late: 0, early: 0, cancelled_today: 0 }; const h = hist[`op:${op}`];
      return `<tr><td>${esc(op)}</td><td class="num">${fmt(b.running)}</td><td class="num">${fmt(b.on_time)}</td><td class="num">${fmt(b.late)}</td><td class="num">${fmt(b.early)}</td><td class="num">${share(b)}</td><td class="num">${fmt(b.cancelled_today)}</td>${showHist ? `<td class="num">${h && h.late_pct != null ? h.late_pct.toFixed(0) + "%" : "–"}</td>` : ""}</tr>`; }).join("")}</tbody>`;

  // Counties
  const rows = Object.entries(d.areas).map(([id, a]) => ({ id, ...a,
    late_pct: a.running >= 5 ? a.late / a.running * 100 : null, avg: showHist && hist[`area:${id}`] ? hist[`area:${id}`].late_pct : null }));
  const cols = [
    ["name", "County or council", r => `<a href="../../area/${r.id}/">${esc(r.name)}</a>` +
      (r.jurisdiction === "NI" ? `<div class="note">Northern Ireland: cross-border Bus Éireann routes only</div>` : ""), false],
    ["running", "Running", r => fmt(r.running), true],
    ["on_time", "On time", r => fmt(r.on_time), true],
    ["late", "Late", r => fmt(r.late), true],
    ["early", "Early", r => fmt(r.early), true],
    ["late_pct", "Late now", r => r.late_pct == null ? "–" : `${r.late_pct.toFixed(0)}%`, true],
    ["cancelled_today", "Cancelled today", r => fmt(r.cancelled_today), true],
  ];
  if (showHist) cols.push(["avg", `Late, last ${days} days`, r => r.avg == null ? "–" : `${r.avg.toFixed(0)}%`, true]);
  let sortKey = "running";
  const table = document.getElementById("counties");
  const draw = () => {
    const sorted = [...rows].sort((a, b) => sortKey === "name" ? a.name.localeCompare(b.name) : (b[sortKey] ?? -1) - (a[sortKey] ?? -1));
    table.innerHTML = `<thead><tr>${cols.map(([k, l, , n]) => `<th class="${n ? "num" : ""}"><button data-k="${k}" ${k === sortKey ? 'aria-sort="descending"' : ""}>${l}</button></th>`).join("")}</tr></thead>
      <tbody>${sorted.map(r => `<tr>${cols.map(([, , f, n]) => `<td class="${n ? "num" : ""}">${f(r)}</td>`).join("")}</tr>`).join("")}</tbody>`;
    table.querySelectorAll("th button").forEach(b => b.addEventListener("click", () => { sortKey = b.dataset.k; draw(); }));
  };
  draw();
  document.getElementById("county-note").textContent = "On time, late and early add up to the buses running, and the rows add up to the island total. A late share needs at least 5 buses running. " +
    "Northern Ireland's council areas appear when a cross-border Bus Éireann bus is there; Translink's buses aren't included yet. " +
    "Cancelled trips count against every county their route serves. Tap a column heading to sort." +
    (showHist ? "" : " A column with each county's record over the last 30 days appears once a few days have built up.");

  // Routes
  const routeCell = r => `<strong>${esc(r.route)}</strong> ${esc(r.name)}<div class="note">${esc(r.operator)}</div>`;
  const lr = d.routes_most_late || [];
  document.getElementById("late-routes").innerHTML = lr.length
    ? `<thead><tr><th>Route</th><th class="num">Running</th><th class="num">Late</th><th class="num">Late now</th></tr></thead><tbody>${lr.map(r =>
      `<tr><td>${routeCell(r)}</td><td class="num">${r.running}</td><td class="num">${r.late}</td><td class="num">${pct(r.late, r.running)}%</td></tr>`).join("")}</tbody>`
    : `<tbody><tr><td class="note">No route has 3 or more buses running right now.</td></tr></tbody>`;
  const cr = d.routes_most_cancelled || [];
  document.getElementById("cancelled-routes").innerHTML = cr.length
    ? `<thead><tr><th>Route</th><th class="num">Trips cancelled today</th></tr></thead><tbody>${cr.map(r =>
      `<tr><td>${routeCell(r)}</td><td class="num">${r.cancelled}</td></tr>`).join("")}</tbody>`
    : `<tbody><tr><td class="note">No trips cancelled so far today.</td></tr></tbody>`;

  if (sum && sum.recent && sum.recent.length) { RECENT = sum.recent; drawRecent(); new ResizeObserver(drawRecent).observe(document.getElementById("recent")); }
  else document.getElementById("recent").innerHTML = `<p class="note" style="padding:8px">The chart fills in as checks build up.</p>`;
}).catch(() => {
  document.getElementById("now").innerHTML = `<p class="note">Bus data isn't available yet. Try again shortly.</p>`;
});

// ---------- 48-hour chart: late share by operator ----------
let RECENT = null;
function drawRecent() {
  const el = document.getElementById("recent");
  const times = [...new Set(RECENT.map(r => r[0]))].sort();
  if (times.length < 2) { el.innerHTML = `<p class="note" style="padding:8px">The chart fills in as checks build up, one every 15 minutes.</p>`; return; }
  const by = {};
  RECENT.forEach(([t, g, running, late]) => { (by[g] ||= {})[t] = running >= MIN_BUSES ? late / running * 100 : null; });
  const W = Math.max(300, el.clientWidth - 16), H = 240, m = { t: 12, r: 16, b: 26, l: 40 };
  const iw = W - m.l - m.r, ih = H - m.t - m.b;
  const t0 = Date.parse(times[0]), t1 = Date.parse(times[times.length - 1]);
  const all = Object.values(by).flatMap(o => Object.values(o)).filter(v => v != null);
  const ymax = Math.min(100, Math.max(20, Math.ceil(Math.max(...all, 0) / 10) * 10));
  const x = t => m.l + (Date.parse(t) - t0) / (t1 - t0) * iw, y = v => m.t + ih - v / ymax * ih;
  let grid = "";
  for (let v = 0; v <= ymax; v += ymax > 50 ? 20 : 10) grid += `<line x1="${m.l}" x2="${m.l + iw}" y1="${y(v)}" y2="${y(v)}"/><text x="${m.l - 6}" y="${y(v) + 4}" text-anchor="end">${v}%</text>`;
  let ticks = "";
  const d0 = new Date(t0); d0.setUTCMinutes(0, 0, 0);
  for (let t = d0.getTime(); t <= t1; t += 3600e3) {
    const h = Number(local(t, { hour: "numeric", hourCycle: "h23" }));
    if (t < t0 || h % 6) continue;
    ticks += `<text x="${m.l + (t - t0) / (t1 - t0) * iw}" y="${H - 6}" text-anchor="middle">${h === 0 ? local(t, { weekday: "short" }) : `${String(h).padStart(2, "0")}:00`}</text>`;
  }
  const path = g => { let s = "", pen = false, prev = null; times.forEach(t => { const v = (by[g] || {})[t];
    if (v == null || (prev && Date.parse(t) - Date.parse(prev) > 45 * 60e3)) pen = false;
    if (v != null) { s += `${pen ? "L" : "M"}${x(t).toFixed(1)},${y(v).toFixed(1)}`; pen = true; } prev = t; }); return s; };
  const present = OPS.filter(([op]) => by[op]);
  document.getElementById("legend").innerHTML = present.map(([op, , c]) => `<span class="${c}">${esc(op)}</span>`).join("");
  el.innerHTML = `<svg viewBox="0 0 ${W} ${H}" aria-hidden="true"><g class="grid">${grid}</g>${ticks}
    ${present.map(([op, v]) => `<path d="${path(op)}" fill="none" stroke="var(${v})" stroke-width="2" stroke-linejoin="round"/>`).join("")}
    <line class="cross" y1="${m.t}" y2="${m.t + ih}" stroke="var(--muted)" opacity="0"/>
    <rect class="hit" x="${m.l}" y="0" width="${iw}" height="${H}" fill="transparent"/></svg>`;
  const svg = el.querySelector("svg"), cross = svg.querySelector(".cross");
  const show = e => {
    const r = svg.getBoundingClientRect(), sx = (e.clientX - r.left) * W / r.width;
    const t = times.reduce((b, q) => Math.abs(x(q) - sx) < Math.abs(x(b) - sx) ? q : b, times[0]);
    cross.setAttribute("x1", x(t)); cross.setAttribute("x2", x(t)); cross.setAttribute("opacity", .5);
    const rowsAt = RECENT.filter(q => q[0] === t);
    placeTip(`<strong>${dayTime(t)}</strong>` + present.map(([op, v]) => { const q = rowsAt.find(z => z[1] === op);
      return q ? `<br><span class="sw" style="background:var(${v})"></span>${esc(op)}: ${q[2] >= MIN_BUSES ? Math.round(q[3] / q[2] * 100) + "% late" : "few running"} (${q[2]} buses)` : ""; }).join(""),
      r.left + x(t) / W * r.width, r.top);
    HIDE = () => { tip.style.opacity = 0; cross.setAttribute("opacity", 0); };
  };
  const hit = svg.querySelector(".hit");
  hit.addEventListener("pointermove", show); hit.addEventListener("pointerdown", show);
  hit.addEventListener("pointerleave", e => { if (e.pointerType === "mouse") HIDE(); });
}
