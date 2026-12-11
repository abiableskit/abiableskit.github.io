/* Route optimiser page. Data: data.json, written by build_data.py (scipy MILP). The trip-mix demo is solved here. */
(function () {
  "use strict";
  const C = window.MiniCharts, $ = (id) => document.getElementById(id);
  const pula = (v) => `P${Math.round(v).toLocaleString("en-GB")}`;
  // Every cost in the plan is distance × pula per km, so a different running cost scales all of them in proportion.
  let kScale = 1, redrawSpace = null;
  const pulaK = (v) => pula(v * kScale);

  function plan(d, shapes) {
    const svg = $("pl-map"), W = 560, H = 560, el = C.el;
    // Equirectangular map of the region, corrected for latitude so Botswana keeps its shape.
    const LON0 = 19.4, LON1 = 30.2, LAT0 = -27.4, LAT1 = -17.0, k = Math.cos((22 * Math.PI) / 180);
    const s = Math.min(W / ((LON1 - LON0) * k), H / (LAT1 - LAT0));
    const ox = (W - (LON1 - LON0) * k * s) / 2, oy = (H - (LAT1 - LAT0) * s) / 2;
    const X = (lon) => ox + (lon - LON0) * k * s, Y = (lat) => oy + (LAT1 - lat) * s;
    const ring = (r) => r.map(([lon, lat], i) => `${i ? "L" : "M"}${X(lon).toFixed(1)},${Y(lat).toFixed(1)}`).join("") + "Z";
    const pos = Object.fromEntries(d.towns.map((t) => [t.name, [X(t.lon), Y(t.lat)]]));
    const town = Object.fromEntries(d.towns.map((t) => [t.name, t]));
    const LABEL_LEFT = ["Molepolole", "Serowe", "Mahalapye", "Ghanzi", "Lobatse"];
    const cls = (depot) => (depot === "Gaborone" ? "g" : "f");
    let which = "optimal";

    function base() {
      svg.replaceChildren();
      const defs = el("defs", {}, svg);
      const f = el("filter", { id: "rm-shadow", x: "-10%", y: "-10%", width: "120%", height: "120%" }, defs);
      el("feDropShadow", { dx: 0, dy: 2, stdDeviation: 3, "flood-color": "#0b2341", "flood-opacity": 0.18 }, f);
      ["g", "f"].forEach((c) => {
        const m = el("marker", { id: `rm-arrow-${c}`, viewBox: "0 0 10 10", refX: 9, refY: 5, markerWidth: 9, markerHeight: 9, markerUnits: "userSpaceOnUse", orient: "auto" }, defs);
        el("path", { d: "M0,1 L9,5 L0,9 z", fill: c === "g" ? "#0b2341" : "#c47f17" }, m);
      });
      el("rect", { x: 0, y: 0, width: W, height: H, rx: 6, class: "rm-sea" }, svg);
      const grid = el("g", {}, svg);
      for (let lat = -26; lat <= -18; lat += 2) el("line", { x1: 0, x2: W, y1: Y(lat), y2: Y(lat), class: "rm-grid" }, grid);
      for (let lon = 20; lon <= 30; lon += 2) el("line", { y1: 0, y2: H, x1: X(lon), x2: X(lon), class: "rm-grid" }, grid);
      const c = shapes.countries;
      for (const code in c) if (code !== "BW") c[code].rings.forEach((r) => el("path", { d: ring(r), class: "rm-country" }, svg));
      c.BW.rings.forEach((r) => el("path", { d: ring(r), class: "rm-bw" }, svg));
      [["NAMIBIA", 20.3, -24.6], ["SOUTH AFRICA", 26.8, -26.9], ["ZIMBABWE", 29.0, -19.6], ["ZAMBIA", 26.2, -17.25]]
        .forEach(([n, lon, lat]) => el("text", { x: X(lon), y: Y(lat), class: "rm-cname" }, svg, n));
      el("text", { x: X(23.4), y: Y(-23.3), class: "rm-bwname" }, svg, "BOTSWANA");
    }

    function arc(a, b, bend) {
      const [x1, y1] = a, [x2, y2] = b, mx = (x1 + x2) / 2, my = (y1 + y2) / 2;
      const dx = x2 - x1, dy = y2 - y1, len = Math.hypot(dx, dy) || 1;
      const cx = mx - (dy / len) * len * bend, cy = my + (dx / len) * len * bend;
      return `M${x1.toFixed(1)},${y1.toFixed(1)} Q${cx.toFixed(1)},${cy.toFixed(1)} ${x2.toFixed(1)},${y2.toFixed(1)}`;
    }

    function tip(lines, x, y) {
      const g = el("g", { class: "rm-tip", "pointer-events": "none" }, svg);
      const w = 20 + 6.1 * Math.max(...lines.map((l) => l.length)), h = 18 + lines.length * 15;
      const tx = Math.min(Math.max(x + 14, 8), W - w - 8), ty = Math.min(Math.max(y - h / 2, 8), H - h - 8);
      el("rect", { x: tx, y: ty, width: w, height: h, rx: 6 }, g);
      lines.forEach((l, i) => el("text", { x: tx + 10, y: ty + 18 + i * 15, class: i ? "" : "h" }, g, l));
      return g;
    }

    function draw() {
      const cap = +$("pl-cap").value;
      $("pl-cap-out").textContent = cap;
      const sc = d.scenarios.find((x) => x.francistown_capacity === cap), p = sc[which];
      base();
      const layer = el("g", {}, svg);
      const flows = p.flows.filter((f) => f.depot !== f.town);
      const byTown = {};
      p.flows.forEach((f) => (byTown[f.town] = byTown[f.town] || []).push(f));
      let tipEl = null;
      const clear = () => { layer.classList.remove("rm-dim"); layer.querySelectorAll(".on").forEach((n) => n.classList.remove("on")); if (tipEl) tipEl.remove(); tipEl = null; };
      const focus = (townName, x, y) => {
        clear();
        layer.classList.add("rm-dim");
        layer.querySelectorAll(`[data-town="${townName}"]`).forEach((n) => n.classList.add("on"));
        const t = town[townName], fs = byTown[townName] || [];
        const lines = [`${townName} · ${t.demand} t a week`].concat(fs.map((f) =>
          `${f.depot === f.town ? "Local" : "From " + f.depot}: ${f.tonnes} t, ${f.trucks} truck${f.trucks === 1 ? "" : "s"}, ${pulaK(f.cost)}`));
        tipEl = tip(lines, x, y);
      };
      // Flows: one curved line per depot→town, width by tonnes, an arrow at the town, and a moving dash on top.
      flows.forEach((f, i) => {
        const a = pos[f.depot], b = pos[f.town], c = cls(f.depot);
        const dpath = arc(a, b, c === "g" ? 0.12 : -0.12);
        const g = el("g", { "data-town": f.town, class: "rm-flow-g" }, layer);
        const line = el("path", { d: dpath, class: `rm-flow ${c}`, "stroke-width": (1.5 + f.tonnes / 18).toFixed(1), "marker-end": `url(#rm-arrow-${c})`, "data-town": f.town }, g);
        el("path", { d: dpath, class: "rm-dash", style: `animation-delay:-${(i * 0.17).toFixed(2)}s` }, g);
        const hit = el("path", { d: dpath, class: "rm-hit" }, g);
        hit.addEventListener("pointerenter", (e) => focus(f.town, ...pos[f.town]));
        line.dataset.town = f.town;
      });
      // Towns: circle area proportional to demand, ringed in the colour of the depot(s) that serve it.
      d.towns.forEach((t) => {
        if (t.name in d.depots) return;
        const [x, y] = pos[t.name], r = 3 + Math.sqrt(t.demand) * 0.6;
        const g = el("g", { class: "rm-town", "data-town": t.name }, layer);
        const deps = [...new Set((byTown[t.name] || []).map((f) => cls(f.depot)))];
        if (deps.length === 2) {
          el("circle", { cx: x, cy: y, r, class: "body ring-g" }, g);
          el("path", { d: `M${x},${y - r} A${r},${r} 0 0 1 ${x},${y + r}`, fill: "none", "stroke-width": 2.5, class: "ring-f" }, g);
        } else el("circle", { cx: x, cy: y, r, class: `body ring-${deps[0] || "g"}` }, g);
        const left = LABEL_LEFT.includes(t.name);
        const lab = el("text", { x: x + (left ? -(r + 5) : r + 5), y: y + 4, "text-anchor": left ? "end" : "start", class: "rm-label" }, g, t.name);
        el("tspan", { dx: 4, class: "rm-sub" }, lab, `${t.demand} t`);
        g.addEventListener("pointerenter", () => focus(t.name, x, y));
      });
      // Depots: square markers with a pulse and a bar showing how much of their capacity this plan uses.
      Object.entries(d.depots).forEach(([name]) => {
        const [x, y] = pos[name], c = cls(name);
        const capacity = name === "Francistown" ? cap : d.depots[name];
        const used = p.flows.filter((f) => f.depot === name).reduce((a, f) => a + f.tonnes, 0);
        const g = el("g", { class: `rm-depot ${c} rm-town`, "data-town": name }, layer);
        el("circle", { cx: x, cy: y, r: 9, class: "rm-pulse" }, g);
        el("rect", { x: x - 8, y: y - 8, width: 16, height: 16, rx: 3 }, g);
        const bx = name === "Gaborone" ? x + 14 : x + 14, by = name === "Gaborone" ? y + 10 : y - 30;
        el("text", { x: bx, y: by, class: "rm-label" }, g, `${name} depot`);
        el("rect", { x: bx, y: by + 6, width: 110, height: 6, rx: 3, class: "rm-cap-bg" }, g);
        el("rect", { x: bx, y: by + 6, width: (110 * Math.min(1, used / capacity)).toFixed(1), height: 6, rx: 3, class: `rm-cap-fill ${c}` }, g);
        el("text", { x: bx, y: by + 25, class: "rm-sub" }, g, `${Math.round(used)} / ${capacity} t used · ${town[name].demand} t local`);
        g.addEventListener("pointerenter", () => focus(name, x, y));
      });
      svg.onpointerleave = clear;
      // Legend
      const lg = el("g", { class: "rm-legend" }, svg);
      el("rect", { x: 12, y: 12, width: 168, height: 84, rx: 6, class: "bg" }, lg);
      el("text", { x: 24, y: 31, class: "t" }, lg, which === "optimal" ? "Optimised plan" : "Nearest-depot rule");
      el("text", { x: 24, y: 47 }, lg, `${pulaK(p.cost)} a week · ${p.trucks} trucks`);
      el("line", { x1: 24, x2: 48, y1: 64, y2: 64, stroke: "#0b2341", "stroke-width": 4, "stroke-linecap": "round" }, lg);
      el("text", { x: 54, y: 68 }, lg, "From Gaborone");
      el("line", { x1: 24, x2: 48, y1: 82, y2: 82, stroke: "#c47f17", "stroke-width": 4, "stroke-linecap": "round" }, lg);
      el("text", { x: 54, y: 86 }, lg, "From Francistown");

      $("pl-opt").textContent = pulaK(sc.optimal.cost);
      $("pl-rule").textContent = pulaK(sc.rule.cost);
      const diff = sc.rule.cost - sc.optimal.cost;
      $("pl-diff").textContent = diff ? `${pulaK(diff)} (${(100 * diff / sc.rule.cost).toFixed(1)}%)` : "None";
      $("pl-finding").textContent = diff
        ? `At ${cap} tonnes the optimiser saves ${pulaK(diff)} a week with ${sc.optimal.trucks} truck trips against ${sc.rule.trucks}. It sends the overflow where a part-filled truck costs least, instead of wherever the nearest depot runs out.`
        : `At ${cap} tonnes Francistown can serve every town it is nearest to, so the rule of thumb is already the cheapest plan.`;
      const rows = [...p.flows].sort((a, b) => a.town.localeCompare(b.town) || a.depot.localeCompare(b.depot));
      $("pl-rows").replaceChildren(...rows.map((f) => {
        const tr = document.createElement("tr");
        [f.town, `${f.tonnes} of ${town[f.town].demand}`, f.depot, f.trucks, f.depot === f.town ? "local" : Math.round(f.km_one_way), pulaK(f.cost)].forEach((v, i) => {
          const td = document.createElement(i ? "td" : "th"); if (!i) td.scope = "row";
          if ([1, 3, 4, 5].includes(i)) td.className = "num"; td.textContent = v; tr.appendChild(td);
        });
        return tr;
      }));
    }
    $("pl-cap").addEventListener("input", draw);
    $("pl-km").addEventListener("input", () => { kScale = +$("pl-km").value / d.assumptions.pula_per_km; $("pl-km-out").textContent = `P${(+$("pl-km").value).toFixed(2)}`; draw(); if (redrawSpace) redrawSpace(); });
    C.segmented($("pl-plan"), [{ value: "optimal", label: "Optimised" }, { value: "rule", label: "Nearest depot" }], "optimal", (v) => { which = v; draw(); });
  }

  function space(d) {
    const sc = d.scenarios.filter((s) => s.optimal.feasible);
    const labels = sc.map((s) => `${s.francistown_capacity}`);
    const show = (i) => {
      const s = sc[i];
      $("sp-cap").textContent = `Optimised, ${s.francistown_capacity} t`;
      $("sp-opt").textContent = pulaK(s.optimal.cost);
      $("sp-rule").textContent = pulaK(s.rule.cost);
      $("sp-marg").textContent = i + 1 < sc.length ? pulaK(s.optimal.cost - sc[i + 1].optimal.cost) : "–";
    };
    C.lines($("sp-chart"), [{ cls: "s-amber", values: sc.map((s) => s.rule.cost) }, { cls: "s-navy", values: sc.map((s) => s.optimal.cost) }],
      { labels, fmt: (v) => `${Math.round((v * kScale) / 1000)}k`, tickEvery: 1, onHover: show, onLeave: () => show(sc.findIndex((s) => s.francistown_capacity === 400)) });
    show(sc.findIndex((s) => s.francistown_capacity === 400));
    redrawSpace = () => space(d);
  }

  function trips() {
    const MAXC = 8, MAXF = 15, HC = 4, HF = 2;
    function best(hours, cp, fp) {
      let b = { c: 0, f: 0, p: 0 };
      for (let c = 0; c <= MAXC; c++) for (let f = 0; f <= MAXF; f++) {
        if (c * HC + f * HF > hours) continue;
        const p = c * cp + f * fp;
        if (p > b.p || (p === b.p && c * HC + f * HF < b.c * HC + b.f * HF)) b = { c, f, p };
      }
      return b;
    }
    function greedyCement(hours, cp, fp) {
      const c = Math.min(MAXC, Math.floor(hours / HC)), f = Math.min(MAXF, Math.floor((hours - c * HC) / HF));
      return { c, f, p: c * cp + f * fp };
    }
    const upd = () => {
      const h = +$("tm-hours").value, cp = +$("tm-cp").value, fp = +$("tm-fp").value;
      $("tm-hours-out").textContent = h; $("tm-cp-out").textContent = pula(cp); $("tm-fp-out").textContent = pula(fp);
      const b = best(h, cp, fp), g = greedyCement(h, cp, fp);
      $("tm-best").textContent = `${b.c} cement, ${b.f} food`;
      $("tm-profit").textContent = pula(b.p);
      $("tm-alt-l").textContent = `Cement first (${g.c} cement, ${g.f} food)`;
      $("tm-alt").textContent = pula(g.p);
      const perHour = [cp / HC, fp / HF];
      $("tm-finding").textContent = `Per hour, cement earns ${pula(perHour[0])} and food ${pula(perHour[1])}. ` +
        (b.p > g.p ? `Filling the week with cement first would earn ${pula(b.p - g.p)} less than the best plan.`
          : "Here, filling the week with cement first happens to be as good as the best plan.");
    };
    ["tm-hours", "tm-cp", "tm-fp"].forEach((id) => $(id).addEventListener("input", upd));
    upd();
  }

  trips();
  Promise.all([fetch("data.json").then((r) => r.json()), fetch("map_shapes.json").then((r) => r.json())]).then(([d, shapes]) => {
    C.fillFigures(document, d);
    plan(d, shapes); space(d);
  }).catch(() => { $("pl-finding").textContent = "The data could not be loaded."; });
})();
