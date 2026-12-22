// Last month vs normal: data/climate/months/<YYYY-MM>.json (pipelines/climate_month.py) on the island map
// from Your area now (data/areas/map.json, with its projection for station dots).
const ROOT = "../../";
const $ = id => document.getElementById(id);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const get = u => fetch(u, { cache: "no-cache" }).then(r => { if (!r.ok) throw new Error(u); return r.json(); });
const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];

// Five bins each, a neutral middle, two hues: brown dry ↔ blue wet; blue cold ↔ red warm.
const RAIN = [
  { max: 70, c: "--dry2", t: "Under 70% of normal" }, { max: 90, c: "--dry1", t: "70–90%" },
  { max: 110, c: "--mid", t: "90–110%: near normal" }, { max: 130, c: "--wet1", t: "110–130%" }, { max: Infinity, c: "--wet2", t: "130% or more" }];
const TEMP = [
  { max: -1, c: "--cold2", t: "1°C or more below" }, { max: -0.5, c: "--cold1", t: "0.5–1°C below" },
  { max: 0.49, c: "--mid", t: "Within 0.5°C: near normal" }, { max: 0.99, c: "--warm1", t: "0.5–1°C above" }, { max: Infinity, c: "--warm2", t: "1°C or more above" }];
const rainBin = v => RAIN.find(b => v < b.max);
const tempBin = v => TEMP.find(b => v <= b.max);
const col = b => `var(${b.c})`;

const pct = c => c ? `${c.pct}%` : "–";
const deg = d => (d > 0 ? "+" : d < 0 ? "−" : "±") + Math.abs(d).toFixed(1) + "°C";
const words = { rain: ["wettest", "driest"], temp: ["warmest", "coldest"], sun: ["sunniest", "dullest"] };

let MAP, REG, DOC, mode = "rain";

function notable(r, year, month) {
  let best = null;
  for (const k of ["rain", "temp", "sun"]) {
    const c = r[k]; if (!c) continue;
    const w = words[k][c.direction === "above" ? 0 : 1];
    if (c.since == null && c.years_of_record >= 30) { const s = { score: 999, text: `${w} ${month} in its record (back to ${c.record_from})` }; if (!best || s.score > best.score) best = s; }
    else if (c.since != null && year - c.since >= 10) { const s = { score: year - c.since, text: `${w} ${month} since ${c.since}` }; if (!best || s.score > best.score) best = s; }
  }
  return best ? best.text[0].toUpperCase() + best.text.slice(1) : "";
}

function sides(d) {
  const ie = d.ireland.summary, ni = d.northern_ireland.region || {};
  const n = ie.stations, near = (a, b) => n - a - b;
  const row = (label, val) => `<div class="row"><span>${label}</span><b>${val}</b></div>`;
  const niBox = ni.temp || ni.rain ? `<div class="side ni"><h3>Northern Ireland</h3>
      ${ni.temp ? row("Temperature", `${deg(ni.temp.diff)} <small>(${ni.temp.value.toFixed(1)}°C)</small>`) : ""}
      ${ni.rain ? row("Rain", `${ni.rain.pct}% of normal`) : ""}
      ${ni.sun ? row("Sunshine", `${ni.sun.pct}% of normal`) : ""}
      <p>Northern Ireland as a whole, from the Met Office's climate grid${d.northern_ireland.stations.some(s => s.provisional) ? "; provisional" : ""}.</p></div>`
    : `<div class="side ni"><h3>Northern Ireland</h3><p>The Met Office hasn't published this month yet.</p></div>`;
  const ieBox = `<div class="side ie"><h3>Ireland</h3>
      ${row("Temperature", ie.warmer ? `warmer at ${ie.warmer} of ${n}` : ie.colder ? `colder at ${ie.colder} of ${n}` : `near normal at all ${n}`)}
      ${row("Rain", ie.wetter ? `wetter at ${ie.wetter} of ${n}` : ie.drier ? `drier at ${ie.drier} of ${n}` : `near normal at all ${n}`)}
      ${row("Counties complete", `${d.counties_complete ?? d.counties_reporting} of 26`)}
      <p>Met Éireann's ${n} main stations; the rest near normal (within 0.5°C, or 90–110% of rain). Rain gauges fill in the counties over the following weeks.</p></div>`;
  $("sides").innerHTML = ieBox + niBox;
}

function drawMap() {
  const d = DOC, [, m] = d.month.split("-").map(Number);
  const P = MAP.proj, xy = (lon, lat) => [(lon * P.k - P.x0) * P.scale, (-lat - P.y0) * P.scale];
  const svg = $("map");
  svg.setAttribute("viewBox", `0 0 ${MAP.width} ${MAP.height}`);
  const ni = d.northern_ireland.region || {};
  let shapes = "";
  for (const a of REG) {
    let fill = "var(--mid)", tip = a.name, cls = "";
    if (a.jurisdiction === "NI") {
      const c = ni[mode];
      if (c) { fill = col(mode === "rain" ? rainBin(c.pct) : tempBin(c.diff)); tip = `${a.name}: Northern Ireland as a whole, ${mode === "rain" ? c.pct + "% of normal rain" : deg(c.diff) + " vs normal"}`; }
      else { cls = "nodata"; tip = `${a.name}: not published yet`; }
    } else if (mode === "rain") {
      const c = d.counties[a.counties[0]];
      if (c) { fill = col(rainBin(c.rain_pct)); tip = `${a.name}: ${c.rain_pct}% of normal rain (${c.stations.length} gauge${c.stations.length === 1 ? "" : "s"})`; }
      else { cls = "nodata"; tip = `${a.name}: rain gauges not in yet`; }
    } else { cls = "nodata"; tip = `${a.name}: temperature at the main stations only (dots)`; }
    shapes += `<path d="${MAP.paths[a.id]}" fill="${cls ? "url(#hatch)" : fill}" class="${cls}"><title>${esc(tip)}</title></path>`;
  }
  let dots = "";
  for (const s of [...d.ireland.stations, ...d.northern_ireland.stations]) {
    const c = s[mode]; if (!c) continue;
    const [x, y] = xy(s.lon, s.lat);
    const f = col(mode === "rain" ? rainBin(c.pct) : tempBin(c.diff));
    dots += `<circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="5" fill="${f}"><title>${esc(s.name)}: ${mode === "rain" ? c.pct + "% of normal rain" : deg(c.diff) + " vs normal"}</title></circle>`;
  }
  svg.innerHTML = `<defs><pattern id="hatch" width="5" height="5" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
      <rect width="5" height="5" fill="var(--surface)"/><line x1="0" y1="0" x2="0" y2="5" stroke="var(--border)" stroke-width="2"/></pattern></defs>` + shapes + dots;
  $("map-desc").textContent = mode === "rain"
    ? `${MONTHS[m - 1]} rain as a share of normal: Ireland's counties from up to three rain gauges each, Northern Ireland as a whole (one colour), and dots for the main stations. Hatched: not in yet.`
    : `${MONTHS[m - 1]} temperature against normal at the main stations (dots), and Northern Ireland as a whole. Temperature isn't measured at the county rain gauges.`;
  const bins = mode === "rain" ? RAIN : TEMP;
  $("legend").innerHTML = bins.map(b => `<li><span style="background:${col(b)}"></span>${esc(b.t)}</li>`).join("") +
    `<li><span style="background:repeating-linear-gradient(45deg,var(--surface) 0 2px,var(--border) 2px 4px)"></span>${mode === "rain" ? "Not in yet" : "Not measured (rain gauges only)"}</li>`;
  for (const id of ["t-rain", "t-temp"]) $(id).setAttribute("aria-selected", String(id === `t-${mode}`));
}

function tables() {
  const d = DOC, [y, m] = d.month.split("-").map(Number), month = MONTHS[m - 1];
  const cell = (c, kind) => !c ? `<td class="n">–</td>` :
    `<td class="n"><span class="sw" style="background:${col(kind === "temp" ? tempBin(c.diff) : rainBin(c.pct))}"></span>${kind === "temp" ? deg(c.diff) : c.pct + "%"}</td>`;
  const rows = [...d.ireland.stations.map(s => ({ ...s, side: "ie" })), ...d.northern_ireland.stations.map(s => ({ ...s, side: "ni" }))];
  $("stations").querySelector("tbody").innerHTML = rows.map(s => `<tr class="${s.side}">
    <td>${esc(s.name)}<br><small>${esc(s.county)}${s.provisional ? ", provisional" : ""}</small></td>
    ${cell(s.temp, "temp")}${cell(s.rain, "rain")}<td class="n">${s.sun ? s.sun.pct + "%" : "–"}</td>
    <td>${esc(notable(s, y, month))}</td></tr>`).join("");
  const ieCounties = REG.filter(a => a.jurisdiction === "IE").map(a => a.counties[0]);
  const list = ieCounties.map(c => ({ c, v: d.counties[c] })).sort((a, b) => (b.v ? b.v.rain_pct : -1) - (a.v ? a.v.rain_pct : -1) || a.c.localeCompare(b.c));
  $("counties").querySelector("tbody").innerHTML = list.map(({ c, v }) => v
    ? `<tr><td>${esc(c)}<br><small>${v.stations.map(s => `${esc(s.name)} ${s.pct}%`).join(" · ")}${v.complete === false ? ` · ${v.stations.length} of ${v.gauges_expected} gauges so far` : ""}</small></td>${cell({ pct: v.rain_pct }, "rain")}</tr>`
    : `<tr><td>${esc(c)}<br><small>${c === "Longford" ? "No rain gauge with a long enough record" : "Not in yet"}</small></td><td class="n">–</td></tr>`).join("") +
    (d.northern_ireland.region && d.northern_ireland.region.rain ? `<tr class="ni"><td>Northern Ireland (all)<br><small>Met Office climate grid</small></td>${cell(d.northern_ireland.region.rain, "rain")}</tr>` : "");
  const done = d.counties_complete ?? d.counties_reporting;
  $("county-note").textContent = done >= 25
    ? `Every county with a long-record rain gauge is in for ${month}.`
    : `${done} of 26 counties complete so far for ${month}${d.counties_reporting > done ? `, ${d.counties_reporting - done} more partly in` : ""}. Rain gauges usually report four to six weeks after the month ends, so this fills in through the following month.`;
}

async function show(month) {
  try { DOC = await get(`${ROOT}data/climate/months/${month}.json`); }
  catch (e) { $("sides").innerHTML = `<p class="note">That month couldn't be loaded. Try refreshing.</p>`; return; }
  $("title").textContent = `${DOC.label} vs normal`;
  document.title = `${DOC.label} vs normal · Ireland Now`;
  sides(DOC);
  const st = DOC.standouts || [];
  $("standouts").innerHTML = st.map(s => `<li>${esc(s)}</li>`).join("");
  $("standouts-wrap").hidden = !st.length;
  drawMap(); tables();
}

async function init() {
  let ix;
  try { [ix, MAP, REG] = await Promise.all([get(`${ROOT}data/climate/index.json`), get(`${ROOT}data/areas/map.json`), get(`${ROOT}data/areas/registry.json`).then(r => r.areas)]); }
  catch (e) { $("sides").innerHTML = `<p class="note">The data couldn't be loaded. Try refreshing.</p>`; return; }
  const sel = $("month");
  sel.innerHTML = ix.months.map(x => `<option value="${esc(x.month)}">${esc(x.label)}</option>`).join("");
  const want = new URLSearchParams(location.search).get("m");
  const start = ix.months.some(x => x.month === want) ? want : ix.months[0].month;
  sel.value = start;
  sel.addEventListener("change", () => { history.replaceState(null, "", `?m=${sel.value}`); show(sel.value); });
  $("t-rain").addEventListener("click", () => { mode = "rain"; drawMap(); });
  $("t-temp").addEventListener("click", () => { mode = "temp"; drawMap(); });
  show(start);
}
init();
