// "What stands out": one line under the page title, from data/unusual.json (pipelines/unusual.py).
// Each page loads this with data-page="<tile id>". If there's no line, nothing is shown.
(() => {
  const me = document.currentScript;
  const id = me && me.dataset.page;
  if (!id) return;
  fetch(new URL("../data/unusual.json", me.src), { cache: "no-store" })
    .then(r => r.ok ? r.json() : null)
    .then(d => {
      const u = d && d.pages && d.pages[id];
      if (!u || !u.line) return;
      const box = document.createElement("aside");
      box.className = `unusual ${u.level || "none"}`;
      box.setAttribute("aria-label", "What stands out");
      const head = document.createElement("strong");
      head.textContent = u.level === "notable" ? "Out of the ordinary" : "What stands out";
      const text = document.createElement("span");
      text.textContent = " " + u.line;
      box.append(head, text);
      if (u.basis) {
        const b = document.createElement("span");
        b.className = "basis";
        b.textContent = `Compared with ${u.basis}.`;
        box.append(b);
      }
      const lede = document.querySelector(".lede") || document.querySelector("h1");
      lede.after(box);
    })
    .catch(() => {});
})();
