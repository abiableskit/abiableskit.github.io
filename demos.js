/* Interactive demos. Data: assets/demo-data.json, exported by tools/export_demo_data.py
   from the projects' real outputs. No libraries: small SVG charts drawn by hand. */
(function () {
  "use strict";

  const NS = "http://www.w3.org/2000/svg";
  const pct = (x, d = 0) => (x * 100).toFixed(d) + "%";
  const signedPct = (x) => (x >= 0 ? "+" : "−") + Math.abs(x * 100).toFixed(0) + "%";
  const $ = (id) => document.getElementById(id);
  // the demos live on /work/; load the data relative to this script so any page can include it
  const BASE = document.currentScript ? new URL(".", document.currentScript.src).href : "";

  function el(tag, attrs, parent, text) {
    const node = document.createElementNS(NS, tag);
    for (const k in attrs) node.setAttribute(k, attrs[k]);
    if (text !== undefined) node.textContent = text;
    if (parent) parent.appendChild(node);
    return node;
  }

  // Shared chart frame: plot area inside a 560 x 330 viewBox
  const W = 560, H = 330, M = { top: 18, right: 16, bottom: 44, left: 52 };
  const PW = W - M.left - M.right, PH = H - M.top - M.bottom;

  function yAxis(svg, ticks, y, fmt) {
    const g = el("g", { class: "axis" }, svg);
    ticks.forEach((t) => {
      el("line", { x1: M.left, x2: W - M.right, y1: y(t), y2: y(t), class: t === 0 ? "zero" : "grid" }, g);
      el("text", { x: M.left - 8, y: y(t) + 4, "text-anchor": "end" }, g, fmt(t));
    });
  }

  /* ---------------- 1. Predictive maintenance ---------------- */
  function maintenance(data) {
    const rows = data.budgets, range = $("dm-range"), svg = $("dm-chart");
    const band = PW / rows.length, bw = Math.min(22, band * 0.32);
    const y = (v) => M.top + PH * (1 - v);

    yAxis(svg, [0, 0.25, 0.5, 0.75, 1], y, (t) => pct(t));
    const groups = rows.map((r, i) => {
      const cx = M.left + band * (i + 0.5);
      const g = el("g", { class: "bar-group" }, svg);
      el("rect", { x: cx - bw - 1, y: y(r.catch_rate), width: bw, height: PH * r.catch_rate, class: "bar-main" }, g);
      el("rect", { x: cx + 1, y: y(r.baseline_catch_rate), width: bw, height: PH * r.baseline_catch_rate, class: "bar-base" }, g);
      el("text", { x: cx - bw / 2 - 1, y: y(r.catch_rate) - 6, class: "bar-label" }, g, pct(r.catch_rate));
      el("text", { x: cx, y: H - M.bottom + 18, class: "tick" }, g, r.per_day);
      // whole column is clickable
      const hit = el("rect", { x: cx - band / 2, y: M.top, width: band, height: PH + 24, class: "hit" }, g);
      hit.addEventListener("click", () => { range.value = r.per_day; update(); });
      return g;
    });
    el("text", { x: M.left + PW / 2, y: H - 6, class: "axis-title" }, svg, "Trucks inspected per day");

    function update() {
      const i = Number(range.value) - 1, r = rows[i];
      $("dm-out").textContent = r.per_day;
      $("dm-catch").textContent = pct(r.catch_rate);
      $("dm-catch-n").textContent = `${r.caught} of ${data.breakdowns} breakdowns caught 2+ days early`;
      $("dm-precision").textContent = pct(r.precision);
      $("dm-base").textContent = pct(r.baseline_catch_rate);
      groups.forEach((g, j) => g.classList.toggle("active", j === i));

      let text;
      if (i < rows.length - 1) {
        const n = rows[i + 1], extra = n.caught - r.caught;
        text = `Inspecting ${r.per_day} of ${data.trucks} trucks a day catches ${r.caught} breakdowns. ` +
          `One more truck a day would catch ${extra} more, but real alerts would fall from ${pct(r.precision)} to ${pct(n.precision)}.`;
      } else {
        text = `At ${r.per_day} trucks a day the gains have flattened: most breakdowns are already caught, and ` +
          `${pct(1 - r.precision)} of inspections find nothing wrong.`;
      }
      if (r.per_day === 3) text += " Three a day is the pilot the project recommends: a workload one maintenance crew can absorb.";
      $("dm-finding").textContent = text;
    }
    range.addEventListener("input", update);
    update();
  }

  /* ---------------- 2. Market basket ---------------- */
  function basket(data) {
    const parts = new Map(data.parts.map((p) => [p.id, p]));
    const byFrom = new Map();
    data.rules.forEach((r) => { if (!byFrom.has(r.from)) byFrom.set(r.from, []); byFrom.get(r.from).push(r); });
    const select = $("db-select");

    // offer parts that start at least one rule, most-used first in the list label order (alphabetical reads better)
    [...byFrom.keys()]
      .map((id) => parts.get(id)).filter(Boolean)
      .sort((a, b) => a.name.localeCompare(b.name))
      .forEach((p) => {
        const o = document.createElement("option");
        o.value = p.id; o.textContent = `${p.name} (${p.jobs} repairs)`;
        select.appendChild(o);
      });
    select.value = byFrom.has("TRN-SOL") ? "TRN-SOL" : select.options[0].value;

    function update() {
      const from = parts.get(select.value);
      const rules = byFrom.get(select.value).slice().sort((a, b) => b.confidence - a.confidence).slice(0, 6);
      const body = $("db-rows");
      body.replaceChildren();
      rules.forEach((r) => {
        const p = parts.get(r.to), kit = r.confidence >= 0.6 && r.lift >= 2, slow = p.lead_days >= 21;
        const tr = document.createElement("tr");
        tr.innerHTML =
          `<th scope="row">${p.name}${kit ? ' <span class="tag">Kit</span>' : ""}</th>` +
          `<td><span class="meter"><span style="width:${(r.confidence * 100).toFixed(1)}%"></span></span>` +
          `<span class="meter-val">${pct(r.confidence)}</span></td>` +
          `<td class="num">${r.lift.toFixed(1)}×</td>` +
          `<td class="num${slow ? " slow" : ""}">${p.lead_days} days</td>`;
        body.appendChild(tr);
      });
      const top = rules[0], tp = parts.get(top.to);
      const kitSize = rules.filter((r) => r.confidence >= 0.6 && r.lift >= 2).length;
      const slow = rules.filter((r) => r.confidence >= 0.4 && parts.get(r.to).lead_days >= 21)
        .sort((a, b) => parts.get(b.to).lead_days - parts.get(a.to).lead_days)[0];
      let text = `Repairs that use the ${from.name.toLowerCase()} (${from.jobs} of ${data.jobs}) also need the ` +
        `${tp.name.toLowerCase()} ${pct(top.confidence)} of the time: ${top.lift.toFixed(1)}× more often than an average repair.`;
      text += kitSize ? ` A kit of ${kitSize + 1} parts would cover the usual job.` : " No part is needed often enough to justify a kit.";
      if (slow) text += ` Keep the ${parts.get(slow.to).name.toLowerCase()} in stock: it takes ${parts.get(slow.to).lead_days} days to arrive.`;
      $("db-finding").textContent = text;
    }
    select.addEventListener("change", update);
    update();
  }

  /* ---------------- 3. A/B test ---------------- */
  function abTest(data) {
    const days = data.days, range = $("da-range"), svg = $("da-chart");
    const lo = -0.6, hi = 0.8;
    const x = (i) => M.left + (PW * i) / (days.length - 1);
    const y = (v) => M.top + PH * (hi - Math.max(lo, Math.min(hi, v))) / (hi - lo);
    range.max = days.length;
    $("da-out").nextSibling.textContent = ` of ${days.length}`;

    yAxis(svg, [-0.4, -0.2, 0, 0.2, 0.4, 0.6], y, (t) => signedPct(t).replace("+0%", "0%").replace("−0%", "0%"));
    [0, 6, 13, 20, 27].filter((i) => i < days.length).forEach((i) =>
      el("text", { x: x(i), y: H - M.bottom + 18, class: "tick" }, svg, `Day ${i + 1}`));

    const area = (pts) => pts.map((p, i) => `${i ? "L" : "M"}${p[0].toFixed(1)},${p[1].toFixed(1)}`).join("");
    const bandPath = el("path", { class: "ci-band" }, svg);
    const linePath = el("path", { class: "est-line" }, svg);
    const ghost = el("path", { class: "est-ghost", d: area(days.map((d, i) => [x(i), y(d.lift)])) }, svg);
    svg.insertBefore(ghost, bandPath);
    const final = days[days.length - 1];
    el("text", { x: W - M.right, y: y(final.lift) - 10, class: "end-label", "text-anchor": "end" }, svg, `Final ${signedPct(final.lift)}`);
    const marker = el("line", { class: "marker", y1: M.top, y2: M.top + PH }, svg);
    const dot = el("circle", { r: 5, class: "est-dot" }, svg);

    function update() {
      const k = Number(range.value), d = days[k - 1], seen = days.slice(0, k);
      $("da-out").textContent = k;
      bandPath.setAttribute("d", area(seen.map((s, i) => [x(i), y(s.lift_high)])) +
        area(seen.map((s, i) => [x(i), y(s.lift_low)]).reverse()).replace(/^M/, "L") + "Z");
      linePath.setAttribute("d", area(seen.map((s, i) => [x(i), y(s.lift)])));
      marker.setAttribute("x1", x(k - 1)); marker.setAttribute("x2", x(k - 1));
      dot.setAttribute("cx", x(k - 1)); dot.setAttribute("cy", y(d.lift));

      const n = d.n_control + d.n_treatment;
      $("da-conv").textContent = pct(d.treatment, 2);
      $("da-conv-n").textContent = `Conversion with free shipping, vs ${pct(d.control, 2)} without`;
      $("da-lift").textContent = signedPct(d.lift);
      $("da-ci").textContent = `Estimated lift; 95% interval ${signedPct(d.lift_low)} to ${signedPct(d.lift_high)}`;
      $("da-p").textContent = d.p < 0.001 ? "< 0.001" : d.p.toFixed(3);

      const perGroup = Math.min(d.n_control, d.n_treatment), need = data.needed_per_group;
      const fmt = (v) => v.toLocaleString("en-GB");
      let text = `${fmt(n)} sessions so far. `;
      if (d.p >= 0.05) {
        text += "Not significant yet: the interval still includes no effect, so stopping now would mean guessing.";
      } else if (k < days.length) {
        text += `Significant, but with ${fmt(perGroup)} of the ${fmt(need)} sessions per group the plan needed. ` +
          `Stopping here would report ${signedPct(d.lift)}; the full test settled at ${signedPct(final.lift)}.`;
      } else {
        text += `The full test: free shipping lifted conversion ${signedPct(d.lift)}. It was slightly under-powered ` +
          `(${fmt(perGroup)} of ${fmt(need)} sessions per group), so the recommendation relies on the lower end, ${signedPct(d.lift_low)}.`;
      }
      $("da-finding").textContent = text;
    }
    range.addEventListener("input", update);
    update();
  }

  fetch(BASE + "assets/demo-data.json")
    .then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); })
    .then((data) => {
      maintenance(data.maintenance);
      basket(data.basket);
      abTest(data.ab_test);
      // the demos grow the page after load: re-apply a #link so the browser lands on the right section
      const target = location.hash && document.getElementById(location.hash.slice(1));
      if (target) target.scrollIntoView();
    })
    .catch(() => {
      document.querySelectorAll(".demo-finding").forEach((p) => {
        p.textContent = "The demo data could not be loaded. The full results are in the project notebooks.";
      });
    });
})();
