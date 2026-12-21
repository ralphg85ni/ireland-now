// Fewer children: primary school intake against births, north and south.
const esc = s => String(s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const f = n => Math.round(n).toLocaleString("en-IE");
const pct = (a, b) => (a / b - 1) * 100;
const signed = (n, d = 0) => { const r = Math.abs(n).toFixed(d); return `${+r === 0 ? "" : n > 0 ? "+" : "−"}${r}%`; };
const last = a => a[a.length - 1];
const CLS = { NI: "ni", IE: "ie" };
const $ = id => document.getElementById(id);

// ---------- Tooltip ----------
const tip = $("tip");
function placeTip(html, x, y) {
  tip.innerHTML = html; tip.style.opacity = 1;
  const tw = tip.offsetWidth, th = tip.offsetHeight;
  tip.style.left = `${Math.min(Math.max(8, x + window.scrollX - tw / 2), document.documentElement.clientWidth - tw - 8)}px`;
  tip.style.top = `${y + window.scrollY - th - 14}px`;
}
const hideTip = () => { tip.style.opacity = 0; };
document.addEventListener("pointerdown", e => { if (!e.target.closest(".chart")) hideTip(); });

// ---------- Indexed line chart with an outlook ----------
// series: [{cls, label, years, values, outYears, outValues, main}]
function indexChart(el, series, tipTitle) {
  const all = [...new Set(series.flatMap(s => [...s.years, ...s.outYears]))].sort();
  const base = s => s.values[0];
  const idx = series.map(s => {
    const m = new Map();
    s.years.forEach((y, i) => m.set(y, s.values[i] / base(s) * 100));
    s.outYears.forEach((y, i) => m.set(y, s.outValues[i] / base(s) * 100));
    return m;
  });
  const vals = idx.flatMap(m => [...m.values()]);
  const lo = Math.floor(Math.min(...vals, 100) / 5) * 5, hi = Math.ceil(Math.max(...vals, 100) / 5) * 5;
  const W = Math.max(300, el.clientWidth - 16), H = 250, m = { t: 14, r: 64, b: 26, l: 34 };
  const n = all.length - 1, x = i => m.l + i / n * (W - m.l - m.r), y = v => m.t + (hi - v) / (hi - lo) * (H - m.t - m.b);
  const main = series.find(s => s.main) || series[0];
  const split = all.indexOf(last(main.years));
  let g = "";
  if (split < n) g += `<rect x="${x(split)}" y="${m.t}" width="${x(n) - x(split)}" height="${H - m.t - m.b}" fill="var(--bg)"/><text x="${(x(split) + x(n)) / 2}" y="${m.t + 14}" text-anchor="middle">outlook</text>`;
  const step = hi - lo > 40 ? 10 : 5;
  g += `<g class="grid">`;
  for (let v = lo; v <= hi; v += step) g += `<line x1="${m.l}" x2="${x(n)}" y1="${y(v)}" y2="${y(v)}"${v === 100 ? ' style="stroke:var(--muted);stroke-opacity:.5"' : ""}/><text x="${m.l - 6}" y="${y(v) + 4}" text-anchor="end">${v}</text>`;
  g += `</g>`;
  const every = Math.ceil(all.length / (W < 500 ? 4 : 7));
  all.forEach((yr, i) => {
    const room = x(n) - x(i) > 70;   // keep clear of the last label
    if ((i % every === 0 && room) || i === n) g += `<text x="${x(i)}" y="${H - 6}" text-anchor="${i === n ? "end" : i === 0 ? "start" : "middle"}">${yr}</text>`;
  });
  const ends = [];
  series.slice().reverse().forEach((s, k) => {
    const mI = idx[series.length - 1 - k];
    const col = s.cls === "ctx" ? "var(--muted)" : `var(--${s.cls})`;
    const path = ys => ys.map((yr, j) => `${j ? "L" : "M"}${x(all.indexOf(yr)).toFixed(1)},${y(mI.get(yr)).toFixed(1)}`).join(" ");
    const dash = s.cls === "ctx" ? ' stroke-dasharray="5 4"' : "";
    g += `<path d="${path(s.years)}" fill="none" stroke="${col}" stroke-width="${s.cls === "ctx" ? 1.5 : 2}"${dash} stroke-linejoin="round"/>`;
    if (s.outYears.length) g += `<path d="${path([last(s.years), ...s.outYears])}" fill="none" stroke="${col}" stroke-width="2" stroke-dasharray="2 4" stroke-linecap="round"/>`;
    const ly = s.outYears.length ? last(s.outYears) : last(s.years);
    g += `<circle cx="${x(all.indexOf(ly))}" cy="${y(mI.get(ly))}" r="4" fill="var(--surface)" stroke="${col}" stroke-width="2"/>`;
    ends.push({ x: x(all.indexOf(ly)) + 8, y: y(mI.get(ly)) + 4, text: `${s.short || s.label} ${Math.round(mI.get(ly))}` });
  });
  ends.sort((a, b) => a.y - b.y);
  for (let i = 1; i < ends.length; i++) if (ends[i].y - ends[i - 1].y < 14) { const mid = (ends[i].y + ends[i - 1].y) / 2; ends[i - 1].y = mid - 7; ends[i].y = mid + 7; }
  g += ends.map(e => `<text x="${e.x}" y="${e.y}" style="fill:var(--text);font-weight:500">${esc(e.text)}</text>`).join("");
  g += `<line id="${el.id}-x" y1="${m.t}" y2="${H - m.b}" stroke="var(--muted)" stroke-width="1" opacity="0"/>`;
  el.innerHTML = `<svg viewBox="0 0 ${W} ${H}" aria-hidden="true">${g}</svg>`;
  const svg = el.querySelector("svg"), cross = el.querySelector("line[id$='-x']");
  const move = e => {
    const r = svg.getBoundingClientRect(), px = (e.clientX - r.left) * W / r.width;
    const i = Math.max(0, Math.min(n, Math.round((px - m.l) / (W - m.l - m.r) * n)));
    cross.setAttribute("x1", x(i)); cross.setAttribute("x2", x(i)); cross.setAttribute("opacity", .5);
    placeTip(`<strong>${all[i]}${i > split ? " outlook" : ""}</strong>` + series.map((s, k) => {
      const v = idx[k].get(all[i]); if (v == null) return "";
      const raw = s.years.includes(all[i]) ? s.values[s.years.indexOf(all[i])] : s.outValues[s.outYears.indexOf(all[i])];
      const col = s.cls === "ctx" ? "var(--muted)" : `var(--${s.cls})`;
      return `<span class="sw" style="background:${col}"></span>${esc(s.label)}: ${i > split ? "about " : ""}${f(raw)} (${Math.round(v)})`;
    }).filter(Boolean).join("<br>"), r.left + x(i) * r.width / W, r.top + m.t * r.height / H);
  };
  svg.addEventListener("pointermove", move);
  svg.addEventListener("pointerdown", move);
  svg.addEventListener("pointerleave", () => { cross.setAttribute("opacity", 0); hideTip(); });
}

// ---------- Vertical bars ----------
function barChart(el, items) {
  const W = Math.max(280, el.clientWidth - 16), H = 190, m = { t: 12, r: 8, b: 24, l: 44 };
  const top = Math.max(...items.map(d => d.v)) * 1.08;
  const step = (W - m.l - m.r) / items.length, bw = Math.max(4, step - 4);
  const y = v => m.t + (1 - v / top) * (H - m.t - m.b);
  const nice = Math.pow(10, Math.floor(Math.log10(top))) * (top / Math.pow(10, Math.floor(Math.log10(top))) > 5 ? 2 : top / Math.pow(10, Math.floor(Math.log10(top))) > 2 ? 1 : .5);
  let g = `<g class="grid">`;
  for (let v = 0; v <= top; v += nice) g += `<line x1="${m.l}" x2="${W - m.r}" y1="${y(v)}" y2="${y(v)}"/><text x="${m.l - 6}" y="${y(v) + 4}" text-anchor="end">${f(v)}</text>`;
  g += `</g>`;
  const every = Math.ceil(items.length / (W < 420 ? 5 : 11));
  items.forEach((d, i) => {
    const cx = m.l + i * step + step / 2;
    g += `<path d="M${cx - bw / 2},${H - m.b} V${y(d.v) + 3} q0,-3 3,-3 h${bw - 6} q3,0 3,3 V${H - m.b} Z" fill="var(--${d.cls})" opacity="${d.hi ? 1 : .45}" data-i="${i}"/>`;
    if (i % every === 0 || i === items.length - 1) g += `<text x="${cx}" y="${H - 6}" text-anchor="middle">${esc(d.label)}</text>`;
  });
  el.innerHTML = `<svg viewBox="0 0 ${W} ${H}" aria-hidden="true">${g}</svg>`;
  const svg = el.querySelector("svg");
  const move = e => {
    const r = svg.getBoundingClientRect(), px = (e.clientX - r.left) * W / r.width;
    const i = Math.max(0, Math.min(items.length - 1, Math.floor((px - m.l) / step)));
    placeTip(items[i].tip, r.left + (m.l + i * step + step / 2) * r.width / W, r.top + y(items[i].v) * r.height / H);
  };
  svg.addEventListener("pointermove", move);
  svg.addEventListener("pointerdown", move);
  svg.addEventListener("pointerleave", hideTip);
}

// ---------- Horizontal bars (HTML) ----------
function hbars(el, rows) {
  const mx = Math.max(...rows.map(r => r.v), 1);
  el.innerHTML = rows.map(r => `<div class="r ${r.cls} ${r.hi ? "hi" : ""}"><span>${esc(r.label)}</span><div class="t"><div style="width:${r.v / mx * 100}%"></div></div><span>${f(r.v)}</span></div>`).join("");
}

// ---------- Page ----------
let D, J, AREAS = [], current;
const ordinal = n => n === 1 ? "" : n === 2 ? "second-" : n === 3 ? "third-" : `${n}th-`;

function areaData(key) {
  const [j, name] = key.split("|");
  const jur = J[j];
  return { j, jur, name: name || jur.label, a: name ? jur.areas[name] : jur.total, whole: !name };
}

// Areas may cover fewer years than their jurisdiction (Ireland's counties start in 2020/21).
const yearsOf = (j, a) => a.years || J[j].years;
const since = (j, a, from) => { const ys = yearsOf(j, a), i = ys.indexOf(from); return i < 0 ? null : pct(last(a.intake), a.intake[i]); };
const CMP_FROM = "2020/21";

function seriesFor(j, a, opts = {}) {
  let years = yearsOf(j, a), values = a.intake;
  if (opts.from) { const i = Math.max(0, years.indexOf(opts.from)); years = years.slice(i); values = values.slice(i); }
  return { cls: opts.cls || CLS[j], label: opts.label || a.name, short: opts.short, years, values,
           outYears: a.outlook.years, outValues: a.outlook.intake, main: opts.main };
}

function headline() {
  $("headline").innerHTML = Object.entries(J).map(([j, jur]) => {
    const t = jur.total, now = last(t.intake), ahead = last(t.outlook.intake);
    return `<div class="stat ${CLS[j]}"><div class="label">${esc(jur.label)}: children starting ${esc(jur.entry_class)}, ${esc(last(jur.years))}</div>
      <div class="value">${f(now)}</div>
      <div class="note">${signed(pct(now, t.peak.intake))} since the ${esc(t.peak.year)} peak. About ${f(Math.round(ahead / 100) * 100)} by ${esc(last(t.outlook.years))} on births already registered (${signed(pct(ahead, now))}).</div></div>`;
  }).join("");
  const pending = !J.IE || !Object.keys(J.IE.areas).length;
  $("ie-pending").hidden = !pending;
  $("ie-pending").textContent = J.IE ? "Ireland is shown as a whole for now. Its counties are being added from the Department of Education's school-level files." : $("ie-pending").textContent;
  const fell = t => Math.abs(pct(last(t.intake), t.peak.intake)).toFixed(0), more = t => Math.abs(pct(last(t.outlook.intake), last(t.intake))).toFixed(0);
  const sentence = jur => `${jur.label}'s ${jur.entry_class} intake peaked in ${jur.total.peak.year} and is ${fell(jur.total)}% lower now`;
  if (J.NI && J.IE) {
    const [a, b] = [J.IE, J.NI].sort((p, q) => p.total.peak.year.localeCompare(q.total.peak.year));
    const faster = +more(J.NI.total) > +more(J.IE.total) ? J.NI : J.IE, slower = faster === J.NI ? J.IE : J.NI;
    $("intake-best").textContent = `${sentence(a)}. ${sentence(b)}. On children already born, ${faster.label} falls faster from here: about ${more(faster.total)}% more by ${last(faster.total.outlook.years)}, against ${more(slower.total)}% in ${slower.label}.`;
  } else if (J.NI) {
    $("intake-best").textContent = `${sentence(J.NI)}. Children already born take it down about another ${more(J.NI.total)}% by ${last(J.NI.total.outlook.years)}.`;
  }
  $("intake-note").textContent = `Children starting primary school each year (${Object.values(J).map(j => j.entry_class).join(" / ")}), indexed so the first year = 100. Dotted lines: the outlook from births already registered, not a forecast.`;
  $("intake-legend").innerHTML = Object.entries(J).map(([j, jur]) => `<span class="${CLS[j]}">${esc(jur.label)}</span>`).join("");
}

function stairs() {
  $("stairs").innerHTML = Object.keys(J).map(j => `<div><h3>${esc(J[j].label)}, ${esc(last(J[j].years))}</h3><div class="hb" id="stair-${j}"></div></div>`).join("");
  Object.entries(J).forEach(([j, jur]) => {
    const yg = jur.total.year_groups;
    hbars($(`stair-${j}`), yg.map((v, i) => ({ label: jur.class_labels[i], v, cls: CLS[j], hi: i === 0 })).reverse());
  });
  const ni = J.NI;
  if (ni) {
    const yg = ni.total.year_groups;
    $("stair-text").innerHTML = `This year's census reads like a staircase. In ${esc(ni.label)}, ${esc(last(ni.class_labels))} has <strong>${f(last(yg))}</strong> pupils and ${esc(ni.class_labels[0])} has <strong>${f(yg[0])}</strong>. When this ${esc(last(ni.class_labels))} group leaves next summer, about ${f(last(yg) - yg[0])} fewer children replace it at the bottom. The dip then moves up a year at a time, into post-primary from around 2028.`;
  }
}

function rankings() {
  return AREAS.filter(k => !areaData(k).whole).map(k => {
    const { a, j } = areaData(k);
    return { k, j, name: a.name, so: pct(last(a.intake), a.peak.intake), py: a.peak.year, s20: since(j, a, CMP_FROM),
             start: !!a.years, s0: pct(last(a.intake), a.intake[0]), o: pct(last(a.outlook.intake), last(a.intake)) };
  });
}

function render(key) {
  current = key;
  const { j, jur, a, name, whole } = areaData(key);
  const yrs = yearsOf(j, a), L = a.intake.length - 1, cls = CLS[j], short = !!a.years;
  const R = rankings(), mine = R.filter(r => r.j === j);
  const basis = r => short ? r.s0 : r.so;     // short histories: change since the first year, not since a peak
  const bySo = mine.slice().sort((p, q) => basis(q) - basis(p)), byO = mine.slice().sort((p, q) => p.o - q.o);
  const so = pct(a.intake[L], short ? a.intake[0] : a.peak.intake), o = pct(last(a.outlook.intake), a.intake[L]);
  const fromTxt = short ? `since ${yrs[0]}` : `since its ${a.peak.year} peak`;
  const by = Object.keys(a.births).map(Number), bFirst = a.births[by[0]], bLast = a.births[last(by)];
  const share = a.small_schools[L] / a.schools[L] * 100, wShare = last(jur.total.small_schools) / last(jur.total.schools) * 100;
  let t;
  if (whole) {
    t = `${jur.entry_class} intake across ${jur.label} peaked in ${a.peak.year} and is now ${Math.abs(so).toFixed(0)}% lower. Births fell ${Math.abs(pct(bLast, bFirst)).toFixed(0)}% between ${by[0]} and ${last(by)}, so on children already born, intake falls about another ${Math.abs(o).toFixed(0)}% by ${last(a.outlook.years)}. Total primary numbers are ${signed(pct(a.pupils[L], a.pupils[0]), 1)} on ${jur.years[0]}: the larger classes are still moving through.`;
  } else {
    const rs = bySo.findIndex(r => r.k === key) + 1, ro = byO.findIndex(r => r.k === key) + 1, N = mine.length;
    const W = jur.total, wso = short ? since(j, W, yrs[0]) : pct(last(W.intake), W.peak.intake), wo = pct(last(W.outlook.intake), last(W.intake));
    const dir = so <= 0 ? "below" : "above", where = short ? `${yrs[0]} level` : `${a.peak.year} peak`;
    t = `So far, ${jur.entry_class} intake in ${name} is ${Math.abs(so).toFixed(1)}% ${dir} its ${where}, against ${Math.abs(wso).toFixed(1)}% ${wso <= 0 ? "down" : "up"} across ${jur.label}: ${so > 0 ? `one of ${mine.filter(r => basis(r) > 0).length} ${jur.area_kind === "council" ? "councils" : "counties"} where it has risen` : `the ${rs === 1 ? "smallest" : rs === N ? "largest" : ordinal(rs) + "smallest"} fall of the ${N} ${jur.area_kind === "council" ? "councils" : "counties"}`}. `;
    t += `Births to mothers living here fell ${Math.abs(pct(bLast, bFirst)).toFixed(0)}% between ${by[0]} and ${last(by)}, so on children already born, intake falls about ${Math.abs(o).toFixed(0)}% by ${last(a.outlook.years)}: ${ro === 1 ? "the steepest drop" : ro === N ? "the gentlest drop" : "the " + ordinal(ro) + "steepest"} of the ${N} (${jur.label}: ${Math.abs(wo).toFixed(0)}%). `;
    t += `${a.small_schools[L]} of its ${a.schools[L]} primaries (${share.toFixed(0)}%) have fewer than ${jur.small_threshold} pupils, against ${wShare.toFixed(0)}% across ${jur.label}${share > wShare + 5 ? ", so smaller intakes land on schools that are already small" : ""}.`;
  }
  $("area-text").textContent = t;
  const pl = a.places, empty = pl.years.length ? (1 - last(pl.actual) / last(pl.approved)) * 100 : null;
  const K = [
    [signed(so, 1), `${jur.entry_class} change ${short ? `since ${yrs[0]}` : `since the ${a.peak.year} peak`}`],
    [signed(o), `${jur.entry_class} outlook to ${last(a.outlook.years)}, from births`],
    [f(a.intake[L]), `children starting ${jur.entry_class}, ${yrs[L]}`],
    [`${f(a.small_schools[L])} of ${f(a.schools[L])}`, `schools with fewer than ${jur.small_threshold} pupils`],
  ];
  if (a.intake_under_10) K.push([String(a.intake_under_10[L]), `schools taking fewer than 10 into ${jur.entry_class}`]);
  if (empty != null) K.push([`${empty.toFixed(0)}%`, "of approved places empty"]);
  $("kpis").innerHTML = K.map(([v, l]) => `<div class="stat"><div class="value">${esc(v)}</div><div class="note">${esc(l)}</div></div>`).join("");

  $("area-line-title").textContent = `Starting school, ${name}`;
  $("area-line-note").textContent = whole ? `Indexed to ${yrs[0]} = 100. Dotted: outlook from births.` : `Indexed to ${yrs[0]} = 100. Dashed grey: ${jur.label}. Dotted: outlook from births.`;
  indexChart($("area-line"), whole ? [seriesFor(j, a, { main: true, short: jur.label === "Northern Ireland" ? "NI" : jur.label })]
    : [seriesFor(j, a, { main: true, short: name.split(/,| and /)[0] }), seriesFor(j, jur.total, { cls: "ctx", label: jur.label, short: j, from: yrs[0] })]);

  $("births-title").textContent = `Babies born each year, ${name}`;
  const bmin = Math.min(...by.map(y => a.births[y]));
  barChart($("births"), by.map(y => ({ label: `'${String(y).slice(2)}`, v: a.births[y], cls, hi: a.births[y] === bmin, tip: `<strong>${y}</strong>${f(a.births[y])} births` })));

  $("area-stair-title").textContent = `Pupils by year group, ${name}, ${yrs[L]}`;
  hbars($("area-stair"), a.year_groups.map((v, i) => ({ label: jur.class_labels[i], v, cls, hi: i === 0 })).reverse());
  $("sizes-note").textContent = `Pupils in ${jur.class_labels[0]} to ${last(jur.class_labels)}, ${yrs[L]}. Highlighted: ${jur.small_label}.`;
  hbars($("sizes"), (jur.size_bands || D.size_bands).map((b, i) => ({ label: b, v: a.sizes[i], cls, hi: i < 2 })));

  // Comparison across every area
  // Same window for every area: the change since 2020/21 (the first year Ireland's counties have), then the outlook.
  const cm = Math.max(...R.flatMap(r => [-(r.s20 ?? 0), -r.o]), 1);
  $("cmp").innerHTML = R.slice().sort((p, q) => p.o - q.o).map(r => `<button type="button" class="${r.k === key ? "on" : ""}" aria-pressed="${r.k === key}" data-k="${esc(r.k)}">
      <span>${esc(r.name)}</span><span class="bars"><div class="so" style="width:${Math.max(0, -(r.s20 ?? 0)) / cm * 100}%"></div><div class="ou ${CLS[r.j]}" style="width:${Math.max(0, -r.o) / cm * 100}%"></div></span>
      <span class="nums">${r.s20 == null ? "–" : signed(r.s20)}<br>${signed(r.o)}</span></button>`).join("");

  // Table view
  const rows = yrs.map((y, i) => `<tr><td>${y}</td><td>${f(a.intake[i])}</td><td>${f(a.pupils[i])}</td><td>${a.schools[i]}</td><td>${a.small_schools[i]}</td></tr>`).join("") +
    a.outlook.years.map((y, i) => `<tr><td>${y} outlook</td><td>~${f(a.outlook.intake[i])}</td><td>–</td><td>–</td><td>–</td></tr>`).join("");
  $("table").innerHTML = `<tr><th>Year</th><th>${esc(jur.entry_class)}</th><th>All primary pupils</th><th>Schools</th><th>Under ${jur.small_threshold} pupils</th></tr>${rows}` +
    `<tr><th>Birth year</th><th colspan="4" style="text-align:left">Births</th></tr>` + by.map(y => `<tr><td>${y}</td><td>${f(a.births[y])}</td><td colspan="3"></td></tr>`).join("");
  try { history.replaceState(null, "", "#" + slug(key)); } catch (e) {}
}

const slug = k => k.toLowerCase().replace(/[^a-z]+/g, "-").replace(/^-|-$/g, "");

function places() {
  const ni = J.NI?.total.places;
  if (!ni || !ni.years.length) return;
  const empty = ni.approved.map((a, i) => a - ni.actual[i]);
  $("places-best").textContent = `About ${f(Math.round(last(empty) / 100) * 100)} approved primary places in Northern Ireland are empty, roughly 1 in ${Math.round(last(ni.approved) / last(empty))}.`;
  $("places-note").textContent = `Approved enrolment minus pupils enrolled, all grant-aided primary schools, ${ni.years[0]} to ${last(ni.years)}.`;
  barChart($("places"), ni.years.map((y, i) => ({ label: y.slice(2), v: empty[i], cls: "ni", hi: i === ni.years.length - 1,
    tip: `<strong>${y}</strong>${f(empty[i])} empty of ${f(ni.approved[i])} approved places (${(empty[i] / ni.approved[i] * 100).toFixed(0)}%)` })));
}

function draw() {
  indexChart($("intake"), Object.entries(J).map(([j, jur]) => seriesFor(j, jur.total, { label: jur.label, short: j, main: j === "NI" })));
  places();
  if (current) render(current);
}

fetch("../../data/fewer-children/data.json", { cache: "no-store" }).then(r => r.json()).then(d => {
  D = d; J = d.jurisdictions;
  const sel = $("area");
  sel.innerHTML = Object.entries(J).map(([j, jur]) => {
    const keys = [`${j}|`, ...Object.keys(jur.areas).sort().map(n => `${j}|${n}`)];
    AREAS.push(...keys);
    return `<optgroup label="${esc(jur.label)}">` + keys.map(k => `<option value="${esc(k)}">${esc(k.endsWith("|") ? `All of ${jur.label}` : k.split("|")[1])}</option>`).join("") + `</optgroup>`;
  }).join("");
  const fromHash = () => AREAS.find(k => slug(k) === location.hash.slice(1));
  const start = fromHash() || "NI|Mid Ulster";
  sel.value = start;
  headline(); stairs();
  current = start;
  draw();
  sel.addEventListener("change", () => render(sel.value));
  $("cmp").addEventListener("click", e => { const b = e.target.closest("button"); if (b) { sel.value = b.dataset.k; render(b.dataset.k); } });
  addEventListener("hashchange", () => { const k = fromHash(); if (k && k !== current) { sel.value = k; render(k); } });
  $("cmp-key").innerHTML = `<span><i style="background:var(--muted);opacity:.45"></i>Change since ${CMP_FROM}</span>` +
    Object.entries(J).map(([j, jur]) => `<span><i style="background:var(--${CLS[j]})"></i>Outlook, ${esc(jur.label)}</span>`).join("");
  const srcs = Object.values(J).flatMap(j => j.sources);
  $("sources").innerHTML = "Sources: " + srcs.map(s => `<a href="${esc(s.url)}">${esc(s.name)}</a> (${esc(s.licence)})`).join(" · ");
  $("about").textContent = `Why it exists: the school census and birth registrations are published every year, but in separate spreadsheets on each side of the border. This page lines them up so anyone can see how far the fall in school intake has gone in their area, and how much is already locked in by births. Enrolments are counted on census day each autumn, not admissions applications. Checked monthly for new releases.`;
  let w = innerWidth;
  addEventListener("resize", () => { if (Math.abs(innerWidth - w) > 20) { w = innerWidth; draw(); } });
}).catch(err => {
  $("headline").innerHTML = `<p class="note">The figures couldn't be loaded. Try refreshing.</p>`;
  console.error(err);
});
