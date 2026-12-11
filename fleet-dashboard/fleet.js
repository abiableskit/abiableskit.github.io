/* Fleet dashboard page. Data: data.json, written by build_data.py.
   Every number on the page is recomputed here from the truck-month rows, so a visitor can change the diesel price,
   the revenue rate or the exception rules and see the dashboard respond. With the default settings the results
   match build_data.py exactly (checked by test_fleet_js.mjs). */
(function () {
  "use strict";
  const C = window.MiniCharts, $ = (id) => document.getElementById(id);
  const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  const pula = (v) => `P${Math.round(v).toLocaleString("en-GB")}`;

  /* ---------- The engine: the same rules as build_data.py ---------- */
  function engine(d) {
    const F = Object.fromEntries(d.row_fields.map((f, i) => [f, i]));
    const rows = d.rows.map((r) => ({
      m: r[F.month], t: d.truck_ids[r[F.truck]], route: d.route_of[d.truck_ids[r[F.truck]]],
      avail: r[F.days_available], worked: r[F.days_worked], km: r[F.km], loaded: r[F.loaded_km], empty: r[F.empty_km],
      litres: r[F.litres], deliveries: r[F.deliveries], onTime: r[F.on_time],
    }));
    const sum = (rs, f) => rs.reduce((a, r) => a + f(r), 0);

    function kpis(rs, p) {
      const km = sum(rs, (r) => r.km), del = sum(rs, (r) => r.deliveries);
      const cost = sum(rs, (r) => r.litres * p.diesel + r.km * p.maint + p.fixed);
      const nTrucks = new Set(rs.map((r) => r.t)).size;
      return {
        cost_per_km: km ? cost / km : null,
        fuel_l_per_100km: km ? (100 * sum(rs, (r) => r.litres)) / km : null,
        empty_running_pct: km ? (100 * sum(rs, (r) => r.empty)) / km : null,
        utilisation_pct: (100 * sum(rs, (r) => r.worked)) / sum(rs, (r) => r.avail),
        on_time_pct: del ? (100 * sum(rs, (r) => r.onTime)) / del : null,
        revenue_per_truck: sum(rs, (r) => r.loaded * p.rev) / nTrucks,
      };
    }

    const median = (xs) => { const s = [...xs].sort((a, b) => a - b), n = s.length; return n % 2 ? s[(n - 1) / 2] : (s[n / 2 - 1] + s[n / 2]) / 2; };
    function longestRun(ms) { let best = 0, run = 0, prev = null; [...ms].sort((a, b) => a - b).forEach((m) => { run = prev !== null && m === prev + 1 ? run + 1 : 1; best = Math.max(best, run); prev = m; }); return best; }
    const routes = Object.keys(d.routes);
    const nMonths = d.monthly.months.length;

    // Route median fuel use per month: needed by the rule and by the truck chart.
    const medians = {};
    for (let m = 0; m < nMonths; m++) for (const route of routes) {
      const g = rows.filter((r) => r.m === m && r.route === route && r.km);
      medians[`${m}|${route}`] = median(g.map((r) => (100 * r.litres) / r.km));
    }

    function run(p) {
      const trucks = d.truck_ids.map((t) => ({ truck: t, route: d.route_of[t], ...kpis(rows.filter((r) => r.t === t), p) }));
      const fleet = kpis(rows, p);
      const out = [];
      const flaggedMonths = {};
      rows.forEach((r) => { if (r.km && (100 * r.litres) / r.km > medians[`${r.m}|${r.route}`] * p.fuelRule) (flaggedMonths[r.t] = flaggedMonths[r.t] || []).push(r.m); });
      for (const t of d.truck_ids) {
        const mine = rows.filter((r) => r.t === t), k = kpis(mine, p), ms = flaggedMonths[t] || [];
        if (longestRun(ms) >= 2) {
          const first = Math.min(...ms), before = mine.filter((r) => r.m < first), after = mine.filter((r) => r.m >= first);
          let cost = null;
          if (before.length) {
            const base = sum(before, (r) => r.litres) / sum(before, (r) => r.km);
            cost = Math.round((sum(after, (r) => r.litres) - base * sum(after, (r) => r.km)) * p.diesel);
          }
          out.push({ truck: t, route: d.route_of[t], rule: "Fuel use", kind: "Extra diesel bought", cost,
            detail: `above its route median by more than ${Math.round((p.fuelRule - 1) * 100)}% in ${ms.length} months from ${MONTHS[first]}` });
        }
        if (k.utilisation_pct < p.utilMin) {
          const others = rows.filter((r) => r.t !== t);
          const fleetUtil = sum(others, (r) => r.worked) / sum(others, (r) => r.avail);
          const perDay = sum(mine, (r) => r.loaded * p.rev) / sum(mine, (r) => r.worked);
          const lost = fleetUtil * sum(mine, (r) => r.avail) - sum(mine, (r) => r.worked);
          out.push({ truck: t, route: d.route_of[t], rule: "Utilisation", kind: "Revenue lost to days off the road", cost: Math.round(lost * perDay),
            detail: `worked ${k.utilisation_pct.toFixed(0)}% of available days (rule: at least ${p.utilMin}%)` });
        }
      }
      for (const route of routes) {
        const mine = rows.filter((r) => r.route === route), k = kpis(mine, p);
        if (k.empty_running_pct > p.emptyMax) {
          const margin = p.rev - 0.10 * p.diesel;
          out.push({ truck: "All on route", route, rule: "Empty running", kind: "Extra margin if 1 in 4 empty returns found a load",
            cost: Math.round(0.25 * sum(mine, (r) => r.empty) * margin),
            detail: `${k.empty_running_pct.toFixed(0)}% of km driven empty (rule: at most ${p.emptyMax}%)` });
        }
        if (k.on_time_pct < p.onTimeMin) {
          out.push({ truck: "All on route", route, rule: "On-time delivery", kind: "Customer risk (not priced)", cost: null,
            detail: `${k.on_time_pct.toFixed(0)}% on time (rule: at least ${p.onTimeMin}%)` });
        }
      }
      return { trucks, fleet, exceptions: out, total: out.reduce((a, e) => a + (e.cost || 0), 0) };
    }

    function truckFuel(t) {
      const route = d.route_of[t];
      return {
        mine: Array.from({ length: nMonths }, (_, m) => { const r = rows.find((x) => x.t === t && x.m === m); return r && r.km ? (100 * r.litres) / r.km : null; }),
        median: Array.from({ length: nMonths }, (_, m) => medians[`${m}|${route}`]),
      };
    }
    return { run, truckFuel };
  }

  /* ---------- Page ---------- */
  const MEASURES = [
    { value: "cost_per_km", label: "Cost/km", name: "Cost per km", fmt: (v) => `P${v.toFixed(2)}`, better: "low",
      explain: "Total cost, including driver and finance, divided by kilometres driven. It moves with the diesel price below." },
    { value: "fuel_l_per_100km", label: "Fuel", name: "Fuel use", fmt: (v) => `${v.toFixed(1)} L`, better: "low",
      explain: "Litres per 100 km. Compare trucks on the same route: long-haul and regional runs burn differently." },
    { value: "empty_running_pct", label: "Empty", name: "Empty running", fmt: (v) => `${v.toFixed(1)}%`, better: "low",
      explain: "Share of kilometres driven with no load. 50% means every return leg was empty." },
    { value: "utilisation_pct", label: "Utilisation", name: "Utilisation", fmt: (v) => `${v.toFixed(1)}%`, better: "high",
      explain: "Share of available days the truck actually worked." },
    { value: "on_time_pct", label: "On time", name: "On-time delivery", fmt: (v) => `${v.toFixed(1)}%`, better: "high",
      explain: "Share of deliveries that arrived on time." },
    { value: "revenue_per_truck", label: "Revenue", name: "Revenue per truck", fmt: (v) => `P${(v / 1e6).toFixed(2)} m`, better: "high",
      explain: "Revenue earned by the truck over the year. It moves with the revenue rate below." },
  ];

  const SLIDERS = [
    { id: "wi-diesel", key: "diesel", fmt: (v) => `P${v.toFixed(2)}`, scale: 1 },
    { id: "wi-rev", key: "rev", fmt: (v) => `P${v.toFixed(2)}`, scale: 1 },
    { id: "wi-fuel", key: "fuelRule", fmt: (v) => `${Math.round((v - 1) * 100)}%`, scale: 1 },
    { id: "wi-util", key: "utilMin", fmt: (v) => `${v}%`, scale: 1 },
    { id: "wi-empty", key: "emptyMax", fmt: (v) => `${v}%`, scale: 1 },
    { id: "wi-ontime", key: "onTimeMin", fmt: (v) => `${v}%`, scale: 1 },
  ];

  function start(d) {
    const E = engine(d);
    const params = () => {
      const p = { maint: d.assumptions.maintenance_pula_per_km, fixed: d.assumptions.fixed_pula_per_truck_month };
      SLIDERS.forEach((s) => { p[s.key] = +$(s.id).value; $(`${s.id}-out`).textContent = s.fmt(+$(s.id).value); });
      return p;
    };
    let state = E.run(params()), measure = "fuel_l_per_100km";

    function flagged(t, m) {
      const ex = state.exceptions;
      if (m === "fuel_l_per_100km") return ex.some((e) => e.rule === "Fuel use" && e.truck === t.truck);
      if (m === "utilisation_pct") return ex.some((e) => e.rule === "Utilisation" && e.truck === t.truck);
      if (m === "on_time_pct") return ex.some((e) => e.rule === "On-time delivery" && e.route === t.route);
      if (m === "empty_running_pct") return ex.some((e) => e.rule === "Empty running" && e.route === t.route);
      return ex.some((e) => e.truck === t.truck);
    }

    function drawBars() {
      const m = MEASURES.find((x) => x.value === measure);
      $("fl-explain").textContent = `${m.explain} Amber bars are trucks the exception report picks up; the dashed line is the whole fleet.`;
      const rows = state.trucks.map((t) => ({ label: t.truck.slice(1), value: t[m.value], cls: flagged(t, m.value) ? "bar-flag" : "bar-main", t }));
      const axis = m.value === "revenue_per_truck" ? (v) => `${(v / 1e6).toFixed(1)}m` : (v) => `${+v.toFixed(1)}`;
      const show = (t) => {
        if (!t) { $("fl-sel-l").textContent = "Truck"; $("fl-sel").textContent = "–"; $("fl-finding").textContent = summary(m); return; }
        $("fl-sel-l").textContent = `${t.truck}, ${d.routes[t.route]}`;
        $("fl-sel").textContent = m.fmt(t[m.value]);
        const diff = t[m.value] - state.fleet[m.value];
        $("fl-finding").textContent = `${t.truck}: ${m.name.toLowerCase()} ${m.fmt(t[m.value])}, ${Math.abs((diff / state.fleet[m.value]) * 100).toFixed(0)}% ${diff >= 0 ? "above" : "below"} the fleet figure.` +
          (flagged(t, m.value) ? " This truck appears in the exception report." : "");
      };
      C.bars($("fl-chart"), rows, { fmt: m.fmt, axisFmt: axis, ref: state.fleet[m.value], tickEvery: 1, xTitle: "Truck", onHover: (r) => show(r.t), onLeave: () => show(null) });
      const sorted = [...state.trucks].sort((a, b) => a[m.value] - b[m.value]);
      const [best, worst] = m.better === "low" ? [sorted[0], sorted.at(-1)] : [sorted.at(-1), sorted[0]];
      $("fl-fleet").textContent = m.fmt(state.fleet[m.value]);
      $("fl-range").textContent = `${best.truck} · ${worst.truck}`;
      $("fl-range-l").textContent = `Best and worst (${m.fmt(best[m.value])} to ${m.fmt(worst[m.value])})`;
      show(null);
    }

    function summary(m) {
      const flaggedTrucks = state.trucks.filter((t) => flagged(t, m.value)).map((t) => t.truck);
      const list = flaggedTrucks.length ? `${flaggedTrucks.length} truck${flaggedTrucks.length === 1 ? "" : "s"} flagged on this measure: ${flaggedTrucks.slice(0, 8).join(", ")}${flaggedTrucks.length > 8 ? "…" : ""}.` : "No truck breaks a rule on this measure with the current settings.";
      return `${list} Change the rules under "What if" to see who gets caught.`;
    }

    function drawExceptions() {
      $("ex-rows").replaceChildren(...(state.exceptions.length ? state.exceptions : [null]).map((e) => {
        const tr = document.createElement("tr");
        if (!e) { const td = document.createElement("td"); td.colSpan = 6; td.textContent = "No exceptions with these rules."; tr.appendChild(td); return tr; }
        [e.truck, e.route, e.rule, e.detail, e.kind, e.cost == null ? "Not priced" : pula(e.cost)].forEach((v, i) => {
          const td = document.createElement(i ? "td" : "th"); if (!i) td.scope = "row"; if (i === 5) td.className = "num"; td.textContent = v; tr.appendChild(td);
        });
        return tr;
      }));
      $("wi-count").textContent = state.exceptions.length;
      $("wi-total").textContent = pula(state.total);
      $("wi-cpk").textContent = `P${state.fleet.cost_per_km.toFixed(2)}`;
      document.querySelectorAll('[data-live="n_exceptions"]').forEach((n) => (n.textContent = state.exceptions.length));
      document.querySelectorAll('[data-live="exceptions_cost"]').forEach((n) => (n.textContent = pula(state.total)));
      const strict = +$("wi-fuel").value <= 1.05 || +$("wi-util").value >= 88 || +$("wi-ontime").value >= 93;
      $("wi-finding").textContent = state.exceptions.length > 8
        ? `${state.exceptions.length} exceptions: rules this strict flag ordinary variation, and a manager stops reading the report. The default rules catch the three real problems and nothing else.`
        : strict ? "These rules are tight. Check whether the extra trucks flagged have a real problem or just a bad month."
          : `${state.exceptions.length} exception${state.exceptions.length === 1 ? "" : "s"} worth ${pula(state.total)} a year at these settings.`;
    }

    function drawTruck() {
      const t = $("fu-truck").value, tf = E.truckFuel(t), labels = d.monthly.months.map((m) => MONTHS[+m.slice(5) - 1]);
      $("fu-title").textContent = `Truck ${t} against its route`;
      const show = (i) => {
        $("fu-m").textContent = `${t}, ${labels[i]} ${d.monthly.months[i].slice(0, 4)}`;
        $("fu-t07").textContent = tf.mine[i] == null ? "–" : `${tf.mine[i].toFixed(1)} L`;
        $("fu-rest").textContent = `${tf.median[i].toFixed(1)} L`;
        $("fu-gap").textContent = tf.mine[i] == null ? "–" : `${Math.round(100 * (tf.mine[i] / tf.median[i] - 1)) || 0}%`;
      };
      C.lines($("fu-chart"), [{ cls: "s-navy", values: tf.median }, { cls: "s-amber", values: tf.mine }],
        { labels, fmt: (v) => `${+v.toFixed(1)}`, tickEvery: 1, onHover: show, onLeave: () => show(labels.length - 1) });
      show(labels.length - 1);
    }

    const update = () => { state = E.run(params()); drawBars(); drawExceptions(); };
    SLIDERS.forEach((s) => $(s.id).addEventListener("input", update));
    $("wi-reset").addEventListener("click", () => {
      $("wi-diesel").value = d.assumptions.diesel_pula_per_litre; $("wi-rev").value = d.assumptions.revenue_pula_per_loaded_km;
      $("wi-fuel").value = d.rules.fuel_vs_fleet; $("wi-util").value = d.rules.utilisation_min; $("wi-empty").value = d.rules.empty_running_max; $("wi-ontime").value = d.rules.on_time_min;
      update();
    });
    $("fu-truck").replaceChildren(...d.truck_ids.map((t) => { const o = document.createElement("option"); o.value = t; o.textContent = `${t} · ${d.routes[d.route_of[t]]}`; if (t === "T07") o.selected = true; return o; }));
    $("fu-truck").addEventListener("change", drawTruck);
    C.segmented($("fl-measure"), MEASURES.map((x) => ({ value: x.value, label: x.label })), measure, (v) => { measure = v; drawBars(); });
    drawExceptions(); drawTruck();
  }

  function ml(d) {
    const a = d.anomaly, F = a.row_fields, iT = F.indexOf("truck"), iS = F.indexOf("designed_problem"), iF = F.indexOf("top_feature"), iM = F.indexOf("month");
    const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
    $("ml-rank").replaceChildren(...a.truck_ranking.slice(0, 6).map((r, i) => {
      const tr = document.createElement("tr"), real = r.truck === "T07" || r.truck === "T15";
      tr.innerHTML = `<td>${i + 1}</td><th scope="row">${r.truck}</th><td class="num">${r.mean_score.toFixed(3)}</td><td>${real ? "Yes" : "No"}</td>`;
      return tr;
    }));
    const update = () => {
      const top = +$("ml-top").value, k = Math.round(a.rows.length * top / 100), sel = a.rows.slice(0, k);
      const hit = sel.filter((r) => r[iS]).length, fa = sel.filter((r) => !r[iS]);
      $("ml-top-out").textContent = `${top}%`;
      $("ml-n").textContent = `${k}`;
      $("ml-prec").textContent = k ? `${Math.round(100 * hit / k)}%` : "–";
      $("ml-rec").textContent = `${hit} of ${a.n_designed}`;
      const reasons = {};
      fa.forEach((r) => { const f = a.features[r[iF]]; reasons[f] = (reasons[f] || 0) + 1; });
      const main = Object.entries(reasons).sort((x, y) => y[1] - x[1])[0];
      const ex = fa[0] ? `${d.truck_ids[fa[0][iT]]} in ${MON[fa[0][iM]]}` : "";
      $("ml-finding").textContent = `Flagging the top ${top}% catches ${hit} of the ${a.n_designed} problem truck-months, with ${fa.length} false alarm${fa.length === 1 ? "" : "s"}` +
        (main ? `, mostly on "${main[0].toLowerCase()}" (e.g. ${ex}).` : ".") + ` Picking truck-months at random would be right ${a.base_rate_pct}% of the time.`;
    };
    $("ml-top").addEventListener("input", update);
    update();
  }

  fetch("data.json").then((r) => r.json()).then((d) => {
    C.fillFigures(document, d);
    start(d); ml(d);
  }).catch((e) => { $("fl-finding").textContent = "The data could not be loaded."; console.error(e); });

})();
