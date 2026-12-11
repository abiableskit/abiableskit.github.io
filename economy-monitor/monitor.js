/* Botswana Economy Monitor: renders data.json (built by build_data.py). */
(function () {
  "use strict";
  const NS = "http://www.w3.org/2000/svg";
  const $ = (id) => document.getElementById(id);
  const el = (tag, attrs, text) => {
    const n = document.createElement(tag);
    Object.entries(attrs || {}).forEach(([k, v]) => n.setAttribute(k, v));
    if (text != null) n.textContent = text;
    return n;
  };
  const svgEl = (tag, attrs) => {
    const n = document.createElementNS(NS, tag);
    Object.entries(attrs).forEach(([k, v]) => n.setAttribute(k, v));
    return n;
  };

  function fmt(v, unit, d) {
    if (unit === "%") return v.toFixed(d) + "%";
    if (unit === "points") return v.toFixed(d) + " pts";
    if (unit === "P bn") return (v < 0 ? "−P" : "P") + Math.abs(v).toFixed(d) + " bn";
    return v.toFixed(d);
  }

  function spark(values, labels, kind) {
    const w = 300, h = 64, pad = 3;
    const s = svgEl("svg", { viewBox: `0 0 ${w} ${h}`, role: "img",
      "aria-label": `Trend from ${labels[0]} to ${labels[labels.length - 1]}` });
    const lo = Math.min(...values, kind === "bars" ? 0 : Infinity), hi = Math.max(...values);
    const y = (v) => h - pad - ((v - lo) / (hi - lo || 1)) * (h - 2 * pad);
    if (kind === "range") {
      const [low, high, v] = values, a = Math.min(low, 0), b = high, X = (z) => pad + ((z - a) / (b - a)) * (w - 2 * pad);
      s.appendChild(svgEl("line", { x1: X(low), x2: X(high), y1: 32, y2: 32, stroke: "#b7c0cc", "stroke-width": 8, "stroke-linecap": "round" }));
      if (a < 0) s.appendChild(svgEl("line", { x1: X(0), x2: X(0), y1: 20, y2: 44, stroke: "#5a6472", "stroke-width": 1 }));
      s.appendChild(svgEl("circle", { cx: X(v), cy: 32, r: 6, fill: "#0b2341" }));
      return s;
    }
    if (kind === "bars") {
      const bw = w / values.length;
      values.forEach((v, i) => s.appendChild(svgEl("rect", { x: i * bw + bw * 0.2, y: y(v), width: bw * 0.6,
        height: h - pad - y(v), fill: i === values.length - 1 ? "#0b2341" : "#b7c0cc" })));
      return s;
    }
    if (lo < 0 && hi > 0) s.appendChild(svgEl("line", { x1: 0, x2: w, y1: y(0), y2: y(0), stroke: "#c9cfd8", "stroke-width": 1 }));
    const x = (i) => (i / (values.length - 1)) * w;
    s.appendChild(svgEl("polyline", { points: values.map((v, i) => `${x(i)},${y(v)}`).join(" "), fill: "none",
      stroke: "#0b2341", "stroke-width": 2, "stroke-linejoin": "round" }));
    s.appendChild(svgEl("circle", { cx: x(values.length - 1), cy: y(values[values.length - 1]), r: 3.5, fill: "#0063a6" }));
    return s;
  }

  function tile(t) {
    const box = el("article", { class: "tile" });
    const h = el("h3", {}, t.label);
    if (t.flag) h.appendChild(el("span", { class: "flag" }, t.flag));
    box.appendChild(h);
    box.appendChild(el("div", { class: "val" }, t.value));
    const c = el("p", { class: "chg" });
    c.innerHTML = t.change;
    box.appendChild(c);
    box.appendChild(spark(t.values, t.labels, t.kind));
    box.appendChild(el("p", { class: "why" }, t.why));
    const src = el("p", { class: "src" });
    const a = el("a", { href: t.source }, "See the analysis →");
    src.appendChild(a);
    box.appendChild(src);
    return box;
  }

  function render(d) {
    ["freshness", "changed", "readings", "tiles"].forEach((id) => $(id).replaceChildren());
    const f = $("freshness");
    [["Prices", d.updated.cpi], ["Trade", d.updated.trade], ["Freight", d.updated.freight], ["GDP", d.updated.gdp]]
      .forEach(([k, v]) => { const li = el("li"); li.innerHTML = `${k}: <strong>${v}</strong>`; f.appendChild(li); });
    d.changed.forEach((s) => $("changed").appendChild(el("li", {}, s)));
    d.readings.forEach((s) => $("readings").appendChild(el("li", {}, s)));

    const tiles = $("tiles");
    d.indicators.forEach((i) => {
      const dir = i.change > 0 ? "up" : i.change < 0 ? "down" : "";
      const arrow = i.change > 0 ? "▲" : i.change < 0 ? "▼" : "■";
      const step = i.unit === "P bn" ? fmt(Math.abs(i.change), "P bn", i.decimals) : Math.abs(i.change).toFixed(i.decimals) + " pts";
      tiles.appendChild(tile({
        label: i.label, value: fmt(i.latest, i.unit, i.decimals), flag: i.highest_since ? "Record high" : null,
        change: `${i.latest_label} · <span class="${dir}">${arrow} ${step}</span> from ${i.previous_label}`,
        values: i.spark.values, labels: i.spark.months, kind: "line", why: i.why, source: i.source,
      }));
    });
    const fu = d.fuel, n = fu.south_africa_share.length;
    tiles.appendChild(tile({
      label: "Fuel from South Africa, share of imports", value: Math.round(fu.south_africa_share[n - 1]) + "%",
      change: `${fu.years[n - 1]} · <span class="down">▼ ${Math.round(fu.south_africa_share[n - 2] - fu.south_africa_share[n - 1])} pts</span> from ${fu.years[n - 2]} (annual)`,
      values: fu.south_africa_share, labels: fu.years, kind: "bars", why: fu.why, source: fu.source,
    }));
    const nc = d.nowcast;
    tiles.appendChild(tile({
      label: `GDP growth nowcast, ${nc.quarter.replace("-", " ")}`, value: nc.value.toFixed(1) + "%",
      change: `Likely range ${nc.low.toFixed(0)}% to ${nc.high.toFixed(0)}% · last published ${nc.last_value.toFixed(1)}% (${nc.last_quarter.replace("-", " ")})`,
      values: [nc.low, nc.high, nc.value], labels: [nc.quarter, nc.quarter], kind: "range",
      why: "An early estimate of growth from the monthly trade digests, months before the official figure.", source: nc.source,
    }));
  }

  fetch("data.json").then((r) => r.json()).then(render).catch((e) => {
    console.error(e);
    $("changed").appendChild(el("li", {}, "The data could not be loaded. Please refresh the page."));
  });
})();
