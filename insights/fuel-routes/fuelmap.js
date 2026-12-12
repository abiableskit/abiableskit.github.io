/* Year buttons for the fuel map: resize each country's line to that year's tonnes. 2024 is drawn into the HTML. */
(function () {
  "use strict";
  const fig = document.querySelector(".fuelmap");
  if (!fig) return;
  const data = JSON.parse(document.getElementById("fm-data").textContent);
  fig.querySelector(".fm-years").hidden = false; // the year buttons only work with JavaScript, so they appear with it
  const names = { "710": "South Africa", "516": "Namibia", "508": "Mozambique", "716": "Zimbabwe" };
  const width = (t) => Math.round((2 + 22 * t / 900000) * 10) / 10;
  const fmt = (t) => Math.round(t / 1000).toLocaleString("en-GB") + "k t";
  function show(year) {
    const d = data[year];
    fig.querySelectorAll(".flow").forEach((p) => {
      const v = d[p.dataset.k];
      p.setAttribute("stroke-width", v ? width(v.t) : 0);
      p.setAttribute("opacity", v ? 1 : 0);
    });
    fig.querySelectorAll(".fm-dot").forEach((c) => c.setAttribute("opacity", d[c.dataset.k] ? 1 : 0));
    fig.querySelectorAll(".lab").forEach((t) => {
      const v = d[t.dataset.k];
      t.querySelector(".v").textContent = v ? `${Math.round(v.s)}% · ${fmt(v.t)}` : "";
      t.setAttribute("opacity", v ? 1 : 0);
    });
    fig.querySelectorAll(".fm-years button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.y === year)));
    fig.querySelector("#fm-desc").textContent = `In ${year}: ` + Object.keys(names).filter((k) => d[k])
      .map((k) => `${names[k]} ${Math.round(d[k].s)}%`).join(", ") + ".";
  }
  fig.querySelectorAll(".fm-years button").forEach((b) => b.addEventListener("click", () => show(b.dataset.y)));
})();
