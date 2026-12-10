/* Route optimiser page. Data: data.json, written by build_data.py (scipy MILP). The trip-mix demo is solved here. */
(function () {
  "use strict";
  const C = window.MiniCharts, $ = (id) => document.getElementById(id);
  const pula = (v) => `P${Math.round(v).toLocaleString("en-GB")}`;

  function plan(d) {
    const svg = $("pl-map"), W = 560, H = 440, pad = 34;
    const lons = d.towns.map((t) => t.lon), lats = d.towns.map((t) => t.lat);
    const [x0, x1, y0, y1] = [Math.min(...lons) - 0.5, Math.max(...lons) + 0.5, Math.min(...lats) - 0.4, Math.max(...lats) + 0.4];
    const sx = (W - 2 * pad) / (x1 - x0), sy = (H - 2 * pad) / (y1 - y0), s = Math.min(sx, sy);
    const X = (lon) => pad + (lon - x0) * s, Y = (lat) => pad + (y1 - lat) * s;
    const pos = Object.fromEntries(d.towns.map((t) => [t.name, [X(t.lon), Y(t.lat)]]));
    let which = "optimal";

    function draw() {
      const cap = +$("pl-cap").value;
      $("pl-cap-out").textContent = cap;
      const sc = d.scenarios.find((x) => x.francistown_capacity === cap), p = sc[which];
      svg.replaceChildren();
      C.el("rect", { x: 6, y: 6, width: W - 12, height: H - 12, rx: 4, class: "map-border" }, svg);
      p.flows.forEach((f) => {
        if (f.depot === f.town) return;
        const [a, b] = [pos[f.depot], pos[f.town]];
        C.el("line", { x1: a[0], y1: a[1], x2: b[0], y2: b[1], "stroke-width": 1 + f.tonnes / 22, class: f.depot === "Gaborone" ? "flow-g" : "flow-f" }, svg);
      });
      d.towns.forEach((t) => {
        const [x, y] = pos[t.name], depot = t.name in d.depots;
        C.el("circle", { cx: x, cy: y, r: depot ? 8 : 5, class: depot ? "map-depot" : "map-town" }, svg);
        const right = !["Molepolole", "Serowe", "Mahalapye", "Francistown"].includes(t.name);
        const lab = C.el("text", { x: x + (right ? 10 : -10), y: y + 4, "text-anchor": right ? "start" : "end", class: "map-label" }, svg, t.name);
        C.el("tspan", { class: "map-sub", dx: 4 }, lab, `${t.demand} t`);
      });
      $("pl-opt").textContent = pula(sc.optimal.cost);
      $("pl-rule").textContent = pula(sc.rule.cost);
      const diff = sc.rule.cost - sc.optimal.cost;
      $("pl-diff").textContent = diff ? `${pula(diff)} (${(100 * diff / sc.rule.cost).toFixed(1)}%)` : "None";
      $("pl-finding").textContent = diff
        ? `At ${cap} tonnes the optimiser saves ${pula(diff)} a week with ${sc.optimal.trucks} truck trips against ${sc.rule.trucks}. It sends the overflow where a part-filled truck costs least, instead of wherever the nearest depot runs out.`
        : `At ${cap} tonnes Francistown can serve every town it is nearest to, so the rule of thumb is already the cheapest plan.`;
      const rows = [...p.flows].sort((a, b) => a.town.localeCompare(b.town) || a.depot.localeCompare(b.depot));
      $("pl-rows").replaceChildren(...rows.map((f) => {
        const tr = document.createElement("tr");
        const town = d.towns.find((t) => t.name === f.town);
        [f.town, `${f.tonnes} of ${town.demand}`, f.depot, f.trucks, f.depot === f.town ? "local" : Math.round(f.km_one_way), pula(f.cost)].forEach((v, i) => {
          const td = document.createElement(i ? "td" : "th"); if (!i) td.scope = "row";
          if ([1, 3, 4, 5].includes(i)) td.className = "num"; td.textContent = v; tr.appendChild(td);
        });
        return tr;
      }));
    }
    $("pl-cap").addEventListener("input", draw);
    C.segmented($("pl-plan"), [{ value: "optimal", label: "Optimised" }, { value: "rule", label: "Nearest depot" }], "optimal", (v) => { which = v; draw(); });
  }

  function space(d) {
    const sc = d.scenarios.filter((s) => s.optimal.feasible);
    const labels = sc.map((s) => `${s.francistown_capacity}`);
    const show = (i) => {
      const s = sc[i];
      $("sp-cap").textContent = `Optimised, ${s.francistown_capacity} t`;
      $("sp-opt").textContent = pula(s.optimal.cost);
      $("sp-rule").textContent = pula(s.rule.cost);
      $("sp-marg").textContent = i + 1 < sc.length ? pula(s.optimal.cost - sc[i + 1].optimal.cost) : "–";
    };
    C.lines($("sp-chart"), [{ cls: "s-amber", values: sc.map((s) => s.rule.cost) }, { cls: "s-navy", values: sc.map((s) => s.optimal.cost) }],
      { labels, fmt: (v) => `${Math.round(v / 1000)}k`, tickEvery: 1, onHover: show, onLeave: () => show(sc.findIndex((s) => s.francistown_capacity === 400)) });
    show(sc.findIndex((s) => s.francistown_capacity === 400));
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
  fetch("data.json").then((r) => r.json()).then((d) => {
    C.fillFigures(document, d);
    plan(d); space(d);
  }).catch(() => { $("pl-finding").textContent = "The data could not be loaded."; });
})();
