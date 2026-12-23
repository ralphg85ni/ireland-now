// Storms: every named storm since 2015 (data/storms/history.json, built by pipelines/storms.py),
// plus storm mode: when an orange/amber or red warning is in force anywhere on the island, measure the
// live warnings the same way and show where they'd rank, with rivers, wind and trains alongside.
const API = "https://api.irelandnow.org/warnings";
const ROOT = "../../";
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const $ = id => document.getElementById(id);
const LV = { yellow: 1, orange: 2, amber: 2, red: 3 };
const NORM = l => (l === "amber" ? "orange" : l);
const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const MONTH = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
const IE_N = 26, NI_N = 6;
let H = null, showAll = false, liveRow = null;

const get = u => fetch(u + (u.includes("?") ? "&" : "?") + Date.now(), { cache: "no-store" }).then(r => { if (!r.ok) throw new Error(u); return r.json(); });

function dates(a, b) {
  const [ya, ma, da] = a.split("-").map(Number), [yb, mb, db] = b.split("-").map(Number);
  if (a === b) return `${da} ${MON[ma - 1]} ${ya}`;
  if (ya === yb && ma === mb) return `${da}–${db} ${MON[ma - 1]} ${ya}`;
  if (ya === yb) return `${da} ${MON[ma - 1]} – ${db} ${MON[mb - 1]} ${ya}`;
  return `${da} ${MON[ma - 1]} ${ya} – ${db} ${MON[mb - 1]} ${yb}`;
}
const monthYear = d => { const [y, m] = d.split("-").map(Number); return `${MONTH[m - 1]} ${y}`; };
const key = m => [m.counties_red, m.counties_orange_or_red, m.counties_any, m.hours || 0];
const cmp = (a, b) => { for (let i = 0; i < a.length; i++) if (a[i] !== b[i]) return b[i] - a[i]; return 0; };  // larger first
const ordinal = n => n + (n % 100 >= 11 && n % 100 <= 13 ? "th" : ({ 1: "st", 2: "nd", 3: "rd" }[n % 10] || "th"));
const counties = n => `${n} ${n === 1 ? "county" : "counties"}`;

// ---------- the table ----------
function drawTable() {
  const ranked = H.storms.filter(s => s.rank).sort((a, b) => a.rank - b.rank);
  let rows = ranked.map(s => ({ ...s.ie, name: s.name, when: dates(s.start, s.end), rank: s.rank, matched: s.matched }));
  if (liveRow) {
    rows = rows.filter(r => r.name !== liveRow.name);
    const at = rows.findIndex(r => cmp(key(r), key(liveRow)) > 0);
    rows.splice(at < 0 ? rows.length : at, 0, liveRow);
    rows.forEach((r, i) => { r.pos = i + 1; });
  } else rows.forEach(r => { r.pos = r.rank; });
  const liveAt = liveRow ? rows.indexOf(liveRow) : -1;
  const shown = showAll ? rows : rows.filter((r, i) => i < 15 || (liveAt >= 0 && Math.abs(i - liveAt) <= 1));
  $("table").querySelector("tbody").innerHTML = shown.map(r => `<tr class="${r === liveRow ? "live" : ""}">
    <td>${r.pos}</td><td>${esc(r.name)}${r === liveRow ? " (now)" : ""}</td><td>${esc(r.when)}</td>
    <td><span class="lv ${esc(r.highest)}"></span>${esc(r.highest[0].toUpperCase() + r.highest.slice(1))}</td>
    <td class="n">${r.counties_red}</td><td class="n">${r.counties_orange_or_red}</td><td class="n">${r.counties_any}</td>
    <td class="n">${r.hours ?? "–"}</td></tr>`).join("");
  $("more").textContent = showAll ? "Show the top 15" : `Show all ${rows.length} storms`;
  const none = H.storms.filter(s => s.status === "no warnings").map(s => s.name);
  const wait = H.storms.filter(s => s.status === "awaiting").map(s => s.name);
  $("unmeasured").textContent = [
    none.length ? `Named storms that brought no Met Éireann warnings: ${none.join(", ")}.` : "",
    wait.length ? `Waiting for Met Éireann's 2026 archive: ${wait.join(", ")}.` : "",
  ].filter(Boolean).join(" ");
}
$("more").addEventListener("click", () => { showAll = !showAll; drawTable(); });

// ---------- measuring the live warnings the same way ----------
function measure(ws) {
  const by = { yellow: new Set(), orange: new Set(), red: new Set() };
  for (const w of ws) for (const c of w.counties || []) (by[NORM(w.level)] || by.yellow).add(c);
  const red = by.red, orange = new Set([...by.orange, ...red]), any = new Set([...by.yellow, ...orange]);
  const on = ws.map(w => Date.parse(w.onset)).filter(x => !isNaN(x)), off = ws.map(w => Date.parse(w.expiry)).filter(x => !isNaN(x));
  const hours = on.length && off.length && Math.max(...off) > Math.min(...on) ? Math.round((Math.max(...off) - Math.min(...on)) / 36e5) : null;
  return { counties_red: red.size, counties_orange_or_red: orange.size, counties_any: any.size, hours,
           highest: red.size ? "red" : orange.size ? "orange" : "yellow", red: [...red].sort(), orange: [...orange].filter(c => !red.has(c)).sort() };
}

function since(live) {
  // the most recent past storm that reached at least this much
  const past = H.storms.filter(s => s.ie && s.name !== live.name && cmp(key(s.ie), key(live)) <= 0)
    .sort((a, b) => b.start.localeCompare(a.start));
  return past[0];
}

function list(names, n = 6) {
  if (names.length <= n) return names.length > 1 ? names.slice(0, -1).join(", ") + " and " + names.at(-1) : names.join("");
  return names.slice(0, n).join(", ") + ` and ${names.length - n} more`;
}

function drawLive(d) {
  const me = d.warnings.filter(w => w.source === "met-eireann"), mo = d.warnings.filter(w => w.source === "met-office");
  const named = me.map(w => (w.headline || "").match(/Storm\s+([A-ZÁÉÍÓÚ][a-záéíóú]+)/)).find(Boolean);
  const ie = measure(me), ni = measure(mo);
  const name = named ? `Storm ${named[1]}` : "Warnings in force now";
  liveRow = { ...ie, name: named ? named[1] : "This storm", when: "now" };
  $("mode").textContent = "Storm mode"; $("mode").classList.add("on");
  $("title").textContent = name;
  $("lede").textContent = "Orange or red warnings are in force. Below: how widespread they are, where that ranks among every named storm since 2015, and what the rivers, wind and trains are doing. This page refreshes itself every two minutes.";
  const bits = [];
  if (ie.counties_red) bits.push(`red for ${counties(ie.counties_red)} (${list(ie.red)})`);
  if (ie.counties_orange_or_red - ie.counties_red) bits.push(`orange for ${counties(ie.counties_orange_or_red - ie.counties_red)}`);
  const ieLine = bits.length ? `In Ireland, Met Éireann's warnings are ${bits.join(" and ")}, and ${ie.counties_any} of ${IE_N} counties are under some warning.`
    : ie.counties_any ? `In Ireland, ${ie.counties_any} of ${IE_N} counties are under yellow warnings.` : "No Met Éireann warnings in Ireland.";
  const niBits = [];
  if (ni.counties_red) niBits.push(`red for ${counties(ni.counties_red)}`);
  if (ni.counties_orange_or_red - ni.counties_red) niBits.push(`amber for ${counties(ni.counties_orange_or_red - ni.counties_red)}`);
  const niLine = niBits.length ? `In Northern Ireland, the Met Office's warnings are ${niBits.join(" and ")}.`
    : ni.counties_any ? `In Northern Ireland, ${ni.counties_any} of ${NI_N} counties are under yellow warnings.` : "No Met Office warnings for Northern Ireland.";
  let rankLine = "";
  if (ie.counties_any) {
    const ranked = H.storms.filter(s => s.ie && s.name !== liveRow.name);
    const above = ranked.filter(s => cmp(key(s.ie), key(ie)) < 0).length;
    const prev = since(ie);
    rankLine = `On Ireland's warnings so far, this ranks ${ordinal(above + 1)} of ${ranked.length + 1} named storms since 2015` +
      (prev ? `: the biggest by this measure since Storm ${prev.name} (${monthYear(prev.start)}).` : ": bigger by this measure than any of them.");
  }
  $("live-head").innerHTML = `${esc(ieLine)}<span class="sub">${esc(niLine)}</span>`;
  $("live-note").textContent = rankLine + (rankLine ? " Warnings can still be upgraded or extended, so this can change." : "");
  $("live").hidden = false; $("quiet").hidden = true;
  panels(ie, ni);
}

async function panels(ie, ni) {
  const box = [];
  box.push(`<div class="panel"><h3>Warnings</h3><div class="v">${ie.counties_orange_or_red + ni.counties_orange_or_red} of 32</div>
    <p>counties under orange, amber or red, ${ie.counties_red + ni.counties_red} of them red.</p><a href="../warnings-now/">Every warning, county by county →</a></div>`);
  const [rv, wind, trains] = await Promise.allSettled([get("../rivers-now/data.json"), get(ROOT + "data/wasted-wind/live.json"), get(ROOT + "data/trains-now/summary.json")]);
  if (rv.status === "fulfilled") {
    const g = rv.value.gauges.filter(x => !x.stale && x.band != null);
    const high = g.filter(x => x.band >= 3).length, vhigh = g.filter(x => x.band >= 4).length, rising = g.filter(x => (x.d3 || 0) > 0.05).length;
    box.push(`<div class="panel"><h3>Rivers (Ireland)</h3><div class="v">${high} of ${g.length}</div>
      <p>OPW gauges high or above for the time of year${vhigh ? `, ${vhigh} very high or more` : ""}; ${rising} rising.</p><a href="../rivers-now/">Rivers now →</a></div>`);
  }
  if (wind.status === "fulfilled") {
    const r = wind.value.regions || {}, ie2 = r.ireland || {}, ni2 = r.northern_ireland || {};
    const age = (Date.now() - Date.parse(wind.value.generated_utc)) / 36e5;
    box.push(`<div class="panel"><h3>Wind power</h3><div class="v">${ie2.wind_share_pct != null ? Math.round(ie2.wind_share_pct) + "%" : "–"}</div>
      <p>of demand met by wind in Ireland${ni2.wind_share_pct != null ? `, ${Math.round(ni2.wind_share_pct)}% in Northern Ireland` : ""}. In the strongest gusts turbines shut down for safety, and the grid can't always take what's generated.${age > 6 ? " EirGrid's figures are more than six hours old." : ""}</p>
      <a href="../wasted-wind/">Wind turned away →</a></div>`);
  }
  if (trains.status === "fulfilled") {
    const c = (trains.value.today_checks || []).at(-1);
    const fresh = (Date.now() - Date.parse(trains.value.generated_local)) / 36e5 < 3;
    if (c && fresh && c.running >= 10) box.push(`<div class="panel"><h3>Trains (Ireland)</h3><div class="v">${Math.round(c.late_pct)}%</div>
      <p>of ${c.running} trains running were 5 minutes or more late at ${esc(c.time)}. Northern Ireland's live feed is down.</p><a href="../trains-now/">Trains now →</a></div>`);
  }
  $("panels").innerHTML = box.join("");
}

function drawQuiet(d) {
  liveRow = null;
  $("mode").textContent = "Storms"; $("mode").classList.remove("on");
  $("title").textContent = "Storms since 2015";
  $("live").hidden = true; $("quiet").hidden = false;
  const yellow = d ? d.warnings.length : 0;
  $("quiet-head").textContent = d == null ? "Live warnings couldn't be checked just now."
    : yellow ? `No orange or red warnings in force. ${yellow} yellow warning${yellow === 1 ? " is" : "s are"} in force.` : "No weather warnings in force anywhere on the island.";
  const ranked = H.storms.filter(s => s.ie);
  const allRed = ranked.filter(s => s.ie.counties_red === IE_N).map(s => `${s.name} (${monthYear(s.start)})`);
  const last = ranked.sort((a, b) => b.start.localeCompare(a.start))[0];
  $("quiet-note").textContent = `${H.measured} named storms measured since 2015. ` +
    (allRed.length ? `Only ${list(allRed)} brought red warnings for all ${IE_N} counties. ` : "") +
    (last ? `The most recent measured, Storm ${last.name} (${monthYear(last.start)}), ranks ${ordinal(last.rank)} of ${H.measured}.` : "");
}

// ---------- storms recorded as they happened (data/storms/as-it-happened.json, pipelines/storm_record.py) ----------
const at = t => new Date(t).toLocaleString("en-IE", { weekday: "short", hour: "2-digit", minute: "2-digit", timeZone: "Europe/Dublin" });
const pk = (p, unit = "") => p && p.value != null ? `${Math.round(p.value)}${unit}<br><small>${at(p.t)}</small>` : "–";
function recordRow(e) {
  const p = e.peaks || {};
  const top = (p.top_rivers || [])[0];
  const name = e.name ? `Storm ${e.name}` : `Storm of ${new Date(e.started).toLocaleDateString("en-IE", { day: "numeric", month: "short" })}`;
  const days = e.ended ? dates(e.started.slice(0, 10), e.ended.slice(0, 10)) : `since ${at(e.started)}`;
  return `<tr><td>${esc(name)}${e.ended ? "" : " (now)"}</td><td>${esc(days)}</td>
    <td class="n">${p.ie_red ? Math.round(p.ie_red.value) : "–"} / ${p.ie_orange_or_red ? Math.round(p.ie_orange_or_red.value) : "–"}</td>
    <td class="n">${pk(p.rivers_high)}${p.rivers_very_high && p.rivers_very_high.value ? `<br><small>${Math.round(p.rivers_very_high.value)} very high</small>` : ""}</td>
    <td class="n">${pk(p.wind_ie_share_pct, "%")}</td><td class="n">${pk(p.trains_late_pct, "%")}</td>
    <td>${top ? `${esc(top.name)}, ${esc(top.river)}<br><small>${esc(top.band.toLowerCase())}, ${at(top.t)}</small>` : "–"}</td></tr>`;
}
async function drawRecord() {
  let r;
  try { r = await get(ROOT + "data/storms/as-it-happened.json"); } catch (e) { return; }
  const rows = [...(r.current ? [r.current] : []), ...[...(r.episodes || [])].reverse()];
  if (!rows.length) return;
  $("record").hidden = false;
  $("record-title").textContent = r.current ? "As it happens" : "As it happened";
  $("record-note").textContent = (r.current
    ? `Recording since ${at(r.current.started)}: ${r.current.snapshots.length} snapshot${r.current.snapshots.length === 1 ? "" : "s"} so far. Each figure is the peak so far, with when it happened. `
    : "") + "Every 15 minutes while orange or red warnings are in force, the site records its own measures: counties under warnings, river gauges high for the time of year (OPW), wind's share of demand in Ireland (EirGrid), and the share of trains running five minutes or more late (Irish Rail). Recording began on 23 December 2026.";
  $("record-table").querySelector("tbody").innerHTML = rows.map(recordRow).join("");
}

async function load() {
  if (!H) {
    try { H = await get(ROOT + "data/storms/history.json"); }
    catch (e) { $("quiet-head").textContent = "The storm history couldn't be loaded. Try refreshing."; return; }
  }
  let d = null;
  try { d = await get(API); } catch (e) { d = null; }
  const strong = d ? d.warnings.filter(w => (LV[w.level] || 0) >= 2) : [];
  if (strong.length) drawLive(d); else drawQuiet(d);
  drawTable();
  drawRecord();
}

load();
setInterval(() => { if (!document.hidden) load(); }, 120000);
document.addEventListener("visibilitychange", () => { if (!document.hidden) load(); });
