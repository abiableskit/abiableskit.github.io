/* Botswana Economy Monitor: renders data.json (built by build_data.py).
   Four panels, each with its numbers on top and the one chart that answers its question:
   prices (what's driving inflation), trade (what Botswana sells against what it buys),
   costs (freight and where fuel comes from) and growth (mining against everything else). */
(function () {
  "use strict";
  const NS = "http://www.w3.org/2000/svg";
  const C = { navy: "#0b2341", amber: "#c47f17", blue: "#0063a6", grey: "#b7c0cc", tick: "#5a6472", grid: "#e3e7ec", gap: "#f2d9d4" };
  const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  const $ = (id) => document.getElementById(id);
  const el = (tag, attrs, text) => {
    const n = document.createElement(tag);
    Object.entries(attrs || {}).forEach(([k, v]) => n.setAttribute(k, v));
    if (text != null) n.textContent = text;
    return n;
  };
  const s = (tag, attrs, text) => {
    const n = document.createElementNS(NS, tag);
    Object.entries(attrs || {}).forEach(([k, v]) => n.setAttribute(k, v));
    if (text != null) n.textContent = text;
    return n;
  };
  const r1 = (v) => Math.round(v * 10) / 10;

  function fmt(v, unit, d) {
    if (unit === "%") return v.toFixed(d) + "%";
    if (unit === "points") return v.toFixed(d) + " pts";
    if (unit === "P bn") return (v < 0 ? "−P" : "P") + Math.abs(v).toFixed(d) + " bn";
    return v.toFixed(d);
  }
  const monthLabel = (m) => MONTHS[+m.slice(5, 7) - 1] + " " + m.slice(0, 4);

  /* ---------- a small chart frame: scales, gridlines, y ticks, x labels ---------- */
  function frame({ w = 640, h = 230, lo, hi, n, ticks, xlabels, label, unit = "", axis = "", pad = { l: 44, r: 14, t: 12, b: 26 } }) {
    const svg = s("svg", { viewBox: `0 0 ${w} ${h}`, role: "img", "aria-label": label, class: "pchart" });
    const X = (i) => pad.l + (i + 0.5) * ((w - pad.l - pad.r) / n);
    const Y = (v) => pad.t + (1 - (v - lo) / (hi - lo)) * (h - pad.t - pad.b);
    const bw = (w - pad.l - pad.r) / n;
    ticks.forEach((t) => {
      svg.appendChild(s("line", { x1: pad.l, x2: w - pad.r, y1: Y(t), y2: Y(t), stroke: t === 0 ? "#9aa5b4" : C.grid, "stroke-width": 1 }));
      svg.appendChild(s("text", { x: pad.l - 6, y: Y(t) + 4, "text-anchor": "end", class: "tk" }, t + unit));
    });
    xlabels.forEach(([i, t]) => svg.appendChild(s("text", { x: X(i), y: h - 6, "text-anchor": "middle", class: "tk" }, t)));
    if (axis) svg.appendChild(s("text", { x: pad.l - 6, y: pad.t - 8, "text-anchor": "end", class: "tk" }, axis));
    return { svg, X, Y, bw };
  }
  const yearTicks = (months) => months.map((m, i) => [i, m]).filter(([, m]) => m.endsWith("-01") || m.endsWith("-Q1"))
    .map(([i, m]) => [i, m.slice(0, 4)]);
  const legend = (items) => {
    const p = el("p", { class: "plegend" });
    items.forEach(([c, t, kind]) => { const k = el("span", { class: "key " + (kind || "box") }); k.style.setProperty("--c", c); p.appendChild(k); p.appendChild(document.createTextNode(t + " ")); });
    return p;
  };

  /* ---------- 1. prices: inflation split into transport and everything else ---------- */
  function pricesChart(inf, tr, imp, w) {
    const m = inf.spark.months, I = inf.spark.values, T = tr.spark.values.map(r1), M = imp.spark.values;
    const rest = I.map((v, i) => r1(v - T[i]));
    const lo = Math.min(0, ...T, ...rest) - 1, hi = Math.ceil(Math.max(...I, ...M) / 5) * 5;
    const f = frame({ w, h: Math.round(Math.min(300, Math.max(220, w * 0.34))), lo, hi, n: m.length, ticks: [0, 5, 10, 15, 20].filter((t) => t <= hi), xlabels: yearTicks(m), unit: "%",
      label: `Inflation by month, ${monthLabel(m[0])} to ${monthLabel(m[m.length - 1])}, split into transport and everything else, with imported inflation` });
    m.forEach((_, i) => {
      let up = 0, down = 0;
      [[rest[i], C.navy], [T[i], C.amber]].forEach(([v, c]) => {
        const a = v >= 0 ? up : down, b = a + v;
        f.svg.appendChild(s("rect", { x: f.X(i) - f.bw * 0.36, width: f.bw * 0.72, y: f.Y(Math.max(a, b)), height: Math.abs(f.Y(a) - f.Y(b)), fill: c }));
        if (v >= 0) up = b; else down = b;
      });
    });
    f.svg.appendChild(s("polyline", { points: M.map((v, i) => `${f.X(i)},${f.Y(v)}`).join(" "), fill: "none", stroke: C.blue, "stroke-width": 2.2, "stroke-dasharray": "5 4" }));
    return [f.svg, legend([[C.navy, "Everything else"], [C.amber, "Transport"], [C.blue, "Imported inflation", "dash"]])];
  }

  /* ---------- 2. trade: exports (diamonds and the rest) against imports, 12-month sums ---------- */
  function tradeChart(nd, im, bal, w) {
    const m = im.spark.months, other = nd.spark.values, imports = im.spark.values;
    const exports = imports.map((v, i) => v + bal.spark.values[i]);
    const hi = Math.ceil(Math.max(...imports, ...exports) / 20) * 20;
    const f = frame({ w, h: Math.round(Math.min(300, Math.max(220, w * 0.34))), lo: 0, hi, n: m.length, ticks: [0, 20, 40, 60, 80, 100].filter((t) => t <= hi), xlabels: yearTicks(m),
      axis: "P bn", pad: { l: 44, r: 14, t: 24, b: 26 },
      label: `Exports and imports over the previous 12 months, ${monthLabel(m[0])} to ${monthLabel(m[m.length - 1])}, in billions of pula` });
    const line = (vals) => vals.map((v, i) => `${f.X(i)},${f.Y(v)}`).join(" ");
    const area = (top, base) => line(top) + " " + base.map((v, i) => `${f.X(i)},${f.Y(v)}`).reverse().join(" ");
    f.svg.appendChild(s("polygon", { points: area(imports, exports), fill: C.gap }));
    f.svg.appendChild(s("polygon", { points: area(exports, other), fill: C.navy }));
    f.svg.appendChild(s("polygon", { points: area(other, other.map(() => 0)), fill: C.amber }));
    f.svg.appendChild(s("polyline", { points: line(imports), fill: "none", stroke: C.tick, "stroke-width": 2.4 }));
    const L = m.length - 1;
    f.svg.appendChild(s("text", { x: f.X(L) - 4, y: f.Y(imports[L]) - 8, "text-anchor": "end", class: "lab" }, "Imports"));
    f.svg.appendChild(s("text", { x: f.X(L) - 4, y: f.Y((exports[L] + imports[L]) / 2) + 4, "text-anchor": "end", class: "lab red" }, "Deficit"));
    return [f.svg, legend([[C.navy, "Diamond exports"], [C.amber, "All other exports"], [C.gap, "Trade deficit"], [C.tick, "Imports", "line"]])];
  }

  /* ---------- 3a. costs: freight's share of the import bill ---------- */
  function freightChart(fr, w) {
    const m = fr.spark.months, v = fr.spark.values;
    const lo = Math.floor(Math.min(...v) * 10 - 1) / 10, hi = Math.ceil(Math.max(...v) * 10 + 1) / 10;
    const step = (hi - lo) > 0.6 ? 0.2 : 0.1, ticks = [];
    for (let t = Math.ceil(lo / step) * step; t <= hi + 1e-9; t += step) ticks.push(+t.toFixed(1));
    const f = frame({ w, h: 250, lo, hi, n: m.length, ticks, xlabels: yearTicks(m), unit: "%", pad: { l: 48, r: 12, t: 24, b: 26 },
      label: `Freight's share of the import bill, 12-month sums, ${monthLabel(m[0])} to ${monthLabel(m[m.length - 1])}` });
    const pts = v.map((x, i) => `${f.X(i)},${f.Y(x)}`);
    f.svg.appendChild(s("polygon", { points: pts.join(" ") + ` ${f.X(v.length - 1)},${f.Y(lo)} ${f.X(0)},${f.Y(lo)}`, fill: "#e8eef5" }));
    f.svg.appendChild(s("polyline", { points: pts.join(" "), fill: "none", stroke: C.navy, "stroke-width": 2.4 }));
    const iMax = v.indexOf(Math.max(...v));
    f.svg.appendChild(s("circle", { cx: f.X(iMax), cy: f.Y(v[iMax]), r: 4, fill: C.amber }));
    f.svg.appendChild(s("text", { x: f.X(iMax), y: f.Y(v[iMax]) - 9, "text-anchor": "middle", class: "lab" }, `Peak ${v[iMax].toFixed(2)}%`));
    f.svg.appendChild(s("circle", { cx: f.X(v.length - 1), cy: f.Y(v[v.length - 1]), r: 4, fill: C.blue }));
    return f.svg;
  }

  /* ---------- 3b. costs: where Botswana's fuel comes from, 100% bars by year ---------- */
  function fuelChart(fu, w) {
    const rowH = 34, top = 8, left = 42, h = top + fu.years.length * rowH + 22;
    const svg = s("svg", { viewBox: `0 0 ${w} ${h}`, role: "img", class: "pchart",
      "aria-label": "Share of Botswana's fuel imports by country: " + fu.years.map((y, i) => `${y} South Africa ${Math.round(fu.south_africa_share[i])}%`).join(", ") });
    const X = (p) => left + (p / 100) * (w - left - 8);
    fu.years.forEach((y, i) => {
      const yy = top + i * rowH;
      svg.appendChild(s("text", { x: left - 6, y: yy + 16, "text-anchor": "end", class: "tk" }, y));
      let a = 0;
      [[fu.south_africa_share[i], C.navy], [fu.namibia_share[i], C.amber], [fu.mozambique_share[i], C.blue],
        [100 - fu.south_africa_share[i] - fu.namibia_share[i] - fu.mozambique_share[i], C.grey]].forEach(([p, c]) => {
        if (p <= 0) return;
        svg.appendChild(s("rect", { x: X(a), y: yy + 3, width: X(a + p) - X(a), height: rowH - 9, fill: c }));
        a += p;
      });
      svg.appendChild(s("text", { x: X(fu.south_africa_share[i]) - 5, y: yy + 16, "text-anchor": "end", class: "inbar" }, Math.round(fu.south_africa_share[i]) + "%"));
    });
    svg.appendChild(s("line", { x1: X(60), x2: X(60), y1: top - 2, y2: top + fu.years.length * rowH, stroke: "#fff", "stroke-width": 2, "stroke-dasharray": "3 3" }));
    svg.appendChild(s("text", { x: X(60), y: h - 6, "text-anchor": "middle", class: "tk" }, "60% target"));
    return svg;
  }

  /* ---------- 4. growth: the whole economy against growth outside mining, plus the nowcast ---------- */
  function growthChart(g, nm, nc, w) {
    const q = g.spark.months, G = g.spark.values, N = nm.spark.values, n = q.length + (nc.live ? 1 : 0);
    const lo = Math.floor(Math.min(...G, ...N, ...(nc.live ? [nc.low] : [])) / 5) * 5, hi = Math.ceil(Math.max(...G, ...N, ...(nc.live ? [nc.high] : [])) / 5) * 5;
    const ticks = []; for (let t = lo; t <= hi; t += 5) ticks.push(t);
    const xl = yearTicks(q).concat(nc.live ? [[q.length, nc.quarter.slice(5) + "*"]] : []);
    const f = frame({ w, h: Math.round(Math.min(300, Math.max(220, w * 0.34))), lo, hi, n, ticks, xlabels: xl, unit: "%",
      label: `Real GDP growth and growth outside mining by quarter, ${q[0]} to ${q[q.length - 1]}${nc.live ? `, with the nowcast for ${nc.quarter}` : ""}` });
    q.forEach((_, i) => {
      [[G[i], C.navy, -1], [N[i], C.amber, 1]].forEach(([v, c, side]) => {
        const x = f.X(i) + side * f.bw * 0.2 - f.bw * 0.18;
        f.svg.appendChild(s("rect", { x, width: f.bw * 0.36, y: f.Y(Math.max(0, v)), height: Math.abs(f.Y(v) - f.Y(0)), fill: c }));
      });
    });
    const keys = [[C.navy, "Whole economy"], [C.amber, "Outside mining"]];
    if (!nc.live) return [f.svg, legend(keys)];
    const xi = f.X(q.length);
    f.svg.appendChild(s("line", { x1: xi, x2: xi, y1: f.Y(nc.low), y2: f.Y(nc.high), stroke: C.navy, "stroke-width": 2, "stroke-dasharray": "3 3" }));
    [nc.low, nc.high].forEach((v) => f.svg.appendChild(s("line", { x1: xi - 6, x2: xi + 6, y1: f.Y(v), y2: f.Y(v), stroke: C.navy, "stroke-width": 2 })));
    f.svg.appendChild(s("circle", { cx: xi, cy: f.Y(nc.value), r: 5, fill: "#fff", stroke: C.navy, "stroke-width": 2.5 }));
    return [f.svg, legend([...keys, [C.navy, `Nowcast for ${nc.quarter.replace("-", " ")} and its likely range`, "ring"]])];
  }

  /* ---------- panel scaffolding ---------- */
  function kpi(i, override) {
    const box = el("div", { class: "kpi" });
    const h = el("p", { class: "kl" }, override?.label || i.label);
    if (i.highest_since) h.appendChild(el("span", { class: "flag" }, "Record high"));
    box.appendChild(h);
    box.appendChild(el("p", { class: "kv" }, override?.value || fmt(i.latest, i.unit, i.decimals)));
    const c = el("p", { class: "kc" });
    if (override?.change) c.innerHTML = override.change;
    else {
      const dir = i.change > 0 ? "up" : i.change < 0 ? "down" : "";
      const arrow = i.change > 0 ? "▲" : i.change < 0 ? "▼" : "■";
      const step = i.unit === "P bn" ? fmt(Math.abs(i.change), "P bn", i.decimals) : Math.abs(i.change).toFixed(i.decimals) + " pts";
      c.innerHTML = `${i.latest_label} · <span class="${dir}">${arrow} ${step}</span> on ${i.previous_label.replace(/ \d{4}$/, "")}`;
    }
    box.appendChild(c);
    return box;
  }
  function panel({ id, title, question, kpis, charts, note, source }) {
    const a = el("article", { class: "panel", id });
    const hd = el("header", { class: "panel-head" });
    hd.appendChild(el("h3", {}, title));
    hd.appendChild(el("p", { class: "panel-q" }, question));
    a.appendChild(hd);
    const k = el("div", { class: "kpis" }); kpis.forEach((x) => k.appendChild(x)); a.appendChild(k);
    const c = el("div", { class: "panel-charts" + (charts.length > 1 ? " two" : "") });
    charts.forEach((parts) => { const fig = el("figure"); (Array.isArray(parts) ? parts : [parts]).forEach((p) => fig.appendChild(p)); c.appendChild(fig); });
    a.appendChild(c);
    const foot = el("p", { class: "panel-note" }); foot.innerHTML = note; a.appendChild(foot);
    const src = el("p", { class: "src" }); src.appendChild(el("a", { href: source }, "See the analysis →")); a.appendChild(src);
    return a;
  }

  /* Charts are drawn at the panel's real width, so one unit is one pixel and the text stays readable on any screen. */
  function widths() {
    const full = Math.max(280, Math.min(1000, $("panels").clientWidth - (innerWidth <= 760 ? 34 : 58)));
    const two = innerWidth > 760;
    return { full, left: two ? Math.round((full - 28) * 0.575) : full, right: two ? Math.round((full - 28) * 0.425) : full };
  }
  function render(d) {
    const W = widths();
    ["freshness", "changed", "readings", "panels"].forEach((id) => $(id).replaceChildren());
    const f = $("freshness");
    [["Prices", d.updated.cpi], ["Trade", d.updated.trade], ["Freight", d.updated.freight], ["GDP", d.updated.gdp]]
      .forEach(([k, v]) => { const li = el("li"); li.innerHTML = `${k}: <strong>${v}</strong>`; f.appendChild(li); });
    d.changed.forEach((x) => $("changed").appendChild(el("li", {}, x)));
    d.readings.forEach((x) => $("readings").appendChild(el("li", {}, x)));

    const I = Object.fromEntries(d.indicators.map((i) => [i.key, i]));
    const P = $("panels");
    const inf = I.inflation, tr = I.transport;
    P.appendChild(panel({
      id: "p-prices", title: "Prices", question: "Is inflation coming from fuel and fares, or from everything else?",
      kpis: [kpi(inf), kpi(tr, { label: "Transport's part of inflation" }), kpi(I.imported)],
      charts: [pricesChart(inf, tr, I.imported, W.full)],
      note: `In ${inf.latest_label}, transport supplied <strong>${tr.latest.toFixed(1)}</strong> of inflation's ${inf.latest.toFixed(1)} points
        (${Math.round(100 * tr.latest / inf.latest)}%). Each bar is one month's annual inflation, split into transport and everything else.`,
      source: inf.source,
    }));
    P.appendChild(panel({
      id: "p-trade", title: "Trade, last 12 months", question: "How much does Botswana still sell that isn't diamonds, and does it cover what it buys?",
      kpis: [kpi(I.diamonds, { label: "Diamonds' share of exports" }), kpi(I.non_diamond, { label: "Exports other than diamonds" }),
        kpi(I.imports), kpi(I.balance, { label: "Trade balance" })],
      charts: [tradeChart(I.non_diamond, I.imports, I.balance, W.full)],
      note: (I.balance.spark.values.every((v) => v < 0) ? "Exports stayed below imports in every month shown. " : "") +
        `The red gap is the deficit: ${fmt(I.balance.latest, "P bn", 1)} over the year to ${I.balance.latest_label}. Each point adds up the
        previous 12 months, so it moves smoothly.`,
      source: I.diamonds.source,
    }));
    const fu = d.fuel, nF = fu.years.length;
    P.appendChild(panel({
      id: "p-costs", title: "The cost of bringing goods in", question: "Is getting goods into a landlocked country getting dearer, and where does the fuel come from?",
      kpis: [kpi(I.freight, { label: "Freight's share of the import bill" }),
        kpi({ highest_since: null }, { label: "Fuel from South Africa", value: Math.round(fu.south_africa_share[nF - 1]) + "%",
          change: `${fu.years[nF - 1]} · <span class="down">▼ ${Math.round(fu.south_africa_share[nF - 2] - fu.south_africa_share[nF - 1])} pts</span> on ${fu.years[nF - 2]} (yearly)` })],
      charts: [[freightChart(I.freight, W.left)], [fuelChart(fu, W.right), legend([[C.navy, "South Africa"], [C.amber, "Namibia"], [C.blue, "Mozambique"], [C.grey, "Other"]])]],
      note: `The line: freight as a share of what imports cost, over each 12 months. The bars: where fuel came from by weight; 2021 is left out
        because its recorded weights are wrong. <a href="../insights/fuel-routes/">Did the new routes cut costs?</a>`,
      source: fu.source,
    }));
    const nc = d.nowcast;
    P.appendChild(panel({
      id: "p-growth", title: "Growth", question: "Is the economy growing, and is it growing outside mining?",
      kpis: [kpi(I.gdp, { label: "Real GDP growth" }), kpi(I.non_mining, { label: "Growth outside mining" }),
        kpi({ highest_since: null }, { label: `Nowcast, ${nc.quarter.replace("-", " ")}`, value: nc.value.toFixed(1) + "%",
          change: nc.live ? `Likely range ${nc.low.toFixed(0)}% to ${nc.high.toFixed(0)}%` : `Official figure: ${nc.actual.toFixed(1)}%` })],
      charts: [growthChart(I.gdp, I.non_mining, nc, W.full)],
      note: `Year-on-year growth each quarter. When the dark bar is far from the light one, mining is driving the total. ${nc.live ? "*" : ""}The nowcast is an early
        estimate from the trade digests, before the official figure.${nc.live ? "" : " The next one comes with the trade digest for the next quarter's last month."}`,
      source: I.gdp.source,
    }));
  }

  let last = null, timer = null, lastW = innerWidth;
  addEventListener("resize", () => {
    if (!last || innerWidth === lastW) return;
    lastW = innerWidth; clearTimeout(timer); timer = setTimeout(() => render(last), 200);
  });
  fetch("data.json").then((r) => r.json()).then((d) => { last = d; render(d); }).catch((e) => {
    console.error(e);
    $("changed").appendChild(el("li", {}, "The data could not be loaded. Please refresh the page."));
  });
})();
