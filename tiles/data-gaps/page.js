const BADGE = { open: ["Open", ""], partial: ["Partial", "planned"], missing: ["Missing", "ni"] };
function cell(c) {
  const [label, cls] = BADGE[c.status] || [c.status, "planned"];
  return `<td><span class="pill ${cls}">${label}</span><br><span class="note">${c.detail}</span></td>`;
}
fetch("../../data/data-gaps.json").then(r => r.json()).then(d => {
  document.getElementById("rows").innerHTML = d.rows
    .map(r => `<tr><td>${r.topic}</td>${cell(r.ireland)}${cell(r.northern_ireland)}</tr>`).join("");
  document.getElementById("updated").textContent = `Last reviewed ${d.updated}. ${d.note}`;
});
