/* Fleet dashboard page. Data: data.json, written by build_data.py. */
(function () {
  "use strict";
  const C = window.MiniCharts, $ = (id) => document.getElementById(id);
  const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

  const MEASURES = [
    { value: "cost_per_km", label: "Cost/km", name: "Cost per km", fmt: (v) => `P${v.toFixed(2)}`, better: "low",
      explain: "Total cost, including driver and finance, divided by kilometres driven." },
    { value: "fuel_l_per_100km", label: "Fuel", name: "Fuel use", fmt: (v) => `${v.toFixed(1)} L`, better: "low",
      explain: "Litres per 100 km. Compare trucks on the same route: long-haul and regional runs burn differently." },
    { value: "empty_running_pct", label: "Empty", name: "Empty running", fmt: (v) => `${v.toFixed(1)}%`, better: "low", rule: "empty_running_max",
      explain: "Share of kilometres driven with no load. 50% means every return leg was empty." },
    { value: "utilisation_pct", label: "Utilisation", name: "Utilisation", fmt: (v) => `${v.toFixed(1)}%`, better: "high", rule: "utilisation_min",
      explain: "Share of available days the truck actually worked." },
    { value: "on_time_pct", label: "On time", name: "On-time delivery", fmt: (v) => `${v.toFixed(1)}%`, better: "high", rule: "on_time_min",
      explain: "Share of deliveries that arrived on time." },
    { value: "revenue_per_truck", label: "Revenue", name: "Revenue per truck", fmt: (v) => `P${(v / 1e6).toFixed(2)} m`, better: "high",
      explain: "Revenue earned by the truck over the year." },
  ];

  function flagged(d, m, t) {
    const ex = d.exceptions;
    if (m.value === "fuel_l_per_100km") return ex.some((e) => e.rule === "Fuel use" && e.truck === t.truck);
    if (m.value === "utilisation_pct") return t.utilisation_pct < d.rules.utilisation_min;
    if (m.value === "on_time_pct" || m.value === "empty_running_pct") {
      const rule = m.value === "on_time_pct" ? "On-time delivery" : "Empty running";
      return ex.some((e) => e.rule === rule && e.route === t.route);
    }
    if (m.value === "cost_per_km" || m.value === "revenue_per_truck") return ex.some((e) => e.truck === t.truck);
    return false;
  }

  function dashboard(d) {
    let m;
    const draw = (value) => {
      m = MEASURES.find((x) => x.value === value);
      $("fl-explain").textContent = `${m.explain} Amber bars are trucks the exception report picks up; the dashed line is the whole fleet.`;
      const rows = d.trucks.map((t) => ({ label: t.truck.slice(1), value: t[m.value], cls: flagged(d, m, t) ? "bar-flag" : "bar-main", t }));
      const fmtAxis = m.value === "revenue_per_truck" ? (v) => `${(v / 1e6).toFixed(1)}m` : (v) => `${+v.toFixed(1)}`;
      C.bars($("fl-chart"), rows, { fmt: m.fmt, axisFmt: fmtAxis, ref: d.fleet[m.value], tickEvery: 1, xTitle: "Truck",
        onHover: (r) => show(r.t), onLeave: () => show(null) });
      const sorted = [...d.trucks].sort((a, b) => a[m.value] - b[m.value]);
      const [best, worst] = m.better === "low" ? [sorted[0], sorted.at(-1)] : [sorted.at(-1), sorted[0]];
      $("fl-fleet").textContent = m.fmt(d.fleet[m.value]);
      $("fl-range").textContent = `${best.truck} · ${worst.truck}`;
      $("fl-range-l").textContent = `Best and worst (${m.fmt(best[m.value])} to ${m.fmt(worst[m.value])})`;
      show(null);
    };
    function show(t) {
      if (!t) {
        $("fl-sel-l").textContent = "Truck"; $("fl-sel").textContent = "–";
        const f = { cost_per_km: "Cost per km is highest for T15: fixed costs are spread over fewer kilometres because it is so often off the road.",
          fuel_l_per_100km: "Long-haul Route A trucks burn more per km than the rest, so the rule compares each truck with its own route. T07 stands out.",
          empty_running_pct: "Every Route C truck runs empty more than the rule allows: return loads across the border are rare.",
          utilisation_pct: "T15 worked only about six days in ten. The rest of the fleet sits close to nine in ten.",
          on_time_pct: "Route C trucks are late far more often than the rest, which points to the border rather than to drivers.",
          revenue_per_truck: "Route A trucks earn most per truck; T15 earns least because it is off the road." };
        $("fl-finding").textContent = f[m.value];
        return;
      }
      $("fl-sel-l").textContent = `${t.truck}, ${d.routes[t.route]}`;
      $("fl-sel").textContent = m.fmt(t[m.value]);
      const diff = t[m.value] - d.fleet[m.value];
      $("fl-finding").textContent = `${t.truck}: ${m.name.toLowerCase()} ${m.fmt(t[m.value])}, ` +
        `${Math.abs(diff / d.fleet[m.value] * 100).toFixed(0)}% ${diff >= 0 ? "above" : "below"} the fleet figure.` +
        (flagged(d, m, t) ? " This truck appears in the exception report." : "");
    }
    C.segmented($("fl-measure"), MEASURES.map((x) => ({ value: x.value, label: x.label })), "fuel_l_per_100km", draw);
  }

  function exceptions(d) {
    $("ex-rows").replaceChildren(...d.exceptions.map((e) => {
      const tr = document.createElement("tr");
      [e.truck, e.route, e.rule, e.detail, e.kind, e.cost_pula == null ? "Not priced" : `P${e.cost_pula.toLocaleString("en-GB")}`]
        .forEach((v, i) => { const td = document.createElement(i === 0 ? "th" : "td"); if (i === 0) td.scope = "row"; if (i === 5) td.className = "num"; td.textContent = v; tr.appendChild(td); });
      return tr;
    }));
    const mo = d.monthly, labels = mo.months.map((m) => MONTHS[+m.slice(5) - 1]);
    const show = (i) => {
      $("fu-m").textContent = `T07, ${labels[i]} ${mo.months[i].slice(0, 4)}`;
      $("fu-t07").textContent = `${mo.t07_fuel[i].toFixed(1)} L`;
      $("fu-rest").textContent = `${mo.route_a_fuel[i].toFixed(1)} L`;
      $("fu-gap").textContent = `${(100 * (mo.t07_fuel[i] / mo.route_a_fuel[i] - 1)).toFixed(0)}%`;
    };
    C.lines($("fu-chart"), [{ name: "Rest", cls: "s-navy", values: mo.route_a_fuel }, { name: "T07", cls: "s-amber", values: mo.t07_fuel }],
      { labels, fmt: (v) => `${+v.toFixed(1)}`, tickEvery: 1, onHover: show, onLeave: () => show(mo.months.length - 1) });
    show(mo.months.length - 1);
  }

  fetch("data.json").then((r) => r.json()).then((d) => {
    C.fillFigures(document, d);
    dashboard(d); exceptions(d);
  }).catch(() => { $("fl-finding").textContent = "The data could not be loaded."; });
})();
