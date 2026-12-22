// Accuracy checks: data/checks/index.json and data/checks/results/<month>.json (tools/checks/verify.py).
const $ = id => document.getElementById(id);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const get = u => fetch(u, { cache: "no-cache" }).then(r => { if (!r.ok) throw new Error(u); return r.json(); });
const LABEL = { "station.rain_pct": "rain, % of normal", "station.rain_mm": "rain, mm", "station.temp_diff": "temperature vs normal",
  "station.temp_mean": "mean temperature", "station.sun_hours": "sunshine, hours", "station.sun_pct": "sunshine, % of normal",
  "ni.rain_pct": "rain, % of normal", "ni.rain_mm": "rain, mm", "ni.temp_diff": "temperature vs normal", "ni.temp_mean": "mean temperature",
  "ni.sun_hours": "sunshine, hours", "ni.sun_pct": "sunshine, % of normal" };
const WORD = { match: "Match", close: "Close", differs: "Differs", rejected: "Rejected", "not compared": "Not compared" };
const fmt = (v, u) => v == null ? "–" : u === "%" ? `${v}%` : u === "°C" ? `${v > 0 ? "+" : v < 0 ? "−" : "±"}${Math.abs(v).toFixed(1)}°C` : `${v} ${u}`;

function show(d) {
  $("month-title").textContent = `${d.label}`;
  $("rows").querySelector("tbody").innerHTML = d.rows.map(r => {
    const what = `${esc(r.station || "Northern Ireland as a whole")}<br><small>${esc(LABEL[r.measure] || r.measure)}</small>`;
    const mean = r.measure.endsWith("temp_mean");
    const val = v => v == null ? "–" : mean ? `${Number(v).toFixed(1)}°C` : fmt(v, r.unit);
    const src = `<a href="${esc(r.source.url)}">${esc(r.source.publisher)}</a>, ${esc(r.read_from)}` + (r.quote ? `<br><small>“${esc(r.quote)}”</small>` : "") +
      (r.problem ? `<br><small>${esc(r.problem)}</small>` : "") + (r.note ? `<br><small>${esc(r.note)}</small>` : "");
    return `<tr><td>${what}</td><td class="n">${val(r.official)}</td><td class="n">${val(r.ours)}</td><td><span class="v ${r.verdict.replace(" ", "-")}">${WORD[r.verdict] || r.verdict}</span></td><td>${src}</td></tr>`;
  }).join("");
  $("context").textContent = (d.context || []).map(c => `Context, not scored: ${c.text}`).join(" ");
}

async function init() {
  let ix;
  try { ix = await get("../data/checks/index.json"); } catch (e) { $("summary").innerHTML = "<p>The checks couldn't be loaded. Try refreshing.</p>"; return; }
  const latest = ix.months[0];
  const c = latest.counts, total = Object.values(c).reduce((a, b) => a + b, 0);
  const bad = (c.differs || 0) + (c.rejected || 0);
  $("summary").innerHTML = `<p class="big">${latest.label}: ${c.match} of ${total} official figures match ours${c.close ? `, ${c.close} close` : ""}${bad ? `, ${bad} differ` : ""}.</p>
    <p>${bad ? "Where a figure differs, the reason and any fix are noted in the table." : "Nothing differs this month."} ${ix.months.length > 1 ? `Checked every month since ${ix.months.at(-1).label}.` : "This is the first monthly check."}</p>`;
  const sel = $("month");
  sel.innerHTML = ix.months.map(m => `<option value="${esc(m.month)}">${esc(m.label)}</option>`).join("");
  const load = async m => show(await get(`../data/checks/results/${m}.json`));
  sel.addEventListener("change", () => load(sel.value));
  load(latest.month);
}
init();
