/* Botswana Open Stats page. Charts are drawn by hand as SVG, like the food imports page, so the page
   stays small and shows exactly what the pipeline produced. Data: data.json, written by build_data.py
   from the pipeline's published CPI series and its check report. */
(function () {
  "use strict";

  const NS = "http://www.w3.org/2000/svg";
  const $ = (id) => document.getElementById(id);
  const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  const FULL = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
  const label = (ym) => `${MONTHS[+ym.slice(5) - 1]} ${ym.slice(0, 4)}`;
  const longLabel = (ym) => `${FULL[+ym.slice(5) - 1]} ${ym.slice(0, 4)}`;
  const pct = (v) => `${v.toFixed(1)}%`;
  const num = (v) => v.toLocaleString("en-GB");
  const NAMES = {
    all_items: "All items",
    non_tradeables: "Non-tradeables",
    domestic_tradeables: "Domestic tradeables",
    imported_tradeables: "Imported tradeables",
    all_tradeables: "All tradeables",
  };
  const ABOUT = {
    all_items: "the headline rate: everything in the CPI basket.",
    non_tradeables: "goods and services that can't be traded across borders, such as rent, utilities, local services and some fees. Prices are set mostly at home.",
    domestic_tradeables: "goods that could be traded but are produced in Botswana.",
    imported_tradeables: "goods brought in from abroad, such as fuel, vehicles and much of the food. These follow world prices, the rand and the pula.",
    all_tradeables: "domestic and imported tradeables together.",
  };

  function el(tag, attrs, parent, text) {
    const n = document.createElementNS(NS, tag);
    for (const k in attrs) n.setAttribute(k, attrs[k]);
    if (text !== undefined) n.textContent = text;
    if (parent) parent.appendChild(n);
    return n;
  }

  /** Accessible single-choice button group (radio semantics, arrow keys move). */
  function segmented(container, options, initial, onChange) {
    let current = initial;
    const buttons = options.map((o) => {
      const b = document.createElement("button");
      b.type = "button"; b.setAttribute("role", "radio"); b.textContent = o.label;
      b.addEventListener("click", () => set(o.value));
      b.addEventListener("keydown", (e) => {
        if (!["ArrowRight", "ArrowLeft", "ArrowDown", "ArrowUp"].includes(e.key)) return;
        e.preventDefault();
        const i = options.findIndex((x) => x.value === current), step = e.key === "ArrowRight" || e.key === "ArrowDown" ? 1 : -1;
        const next = options[(i + step + options.length) % options.length].value;
        set(next); buttons[options.findIndex((x) => x.value === next)].focus();
      });
      container.appendChild(b);
      return b;
    });
    function set(v) {
      current = v;
      buttons.forEach((b, i) => { const on = options[i].value === v; b.setAttribute("aria-checked", on); b.tabIndex = on ? 0 : -1; });
      onChange(v);
    }
    set(initial);
  }

  /* ---------- Inflation over time, one measure against the headline rate ---------- */
  function inflation(data) {
    const W = 560, H = 330, M = { top: 18, right: 16, bottom: 52, left: 40 };
    const PW = W - M.left - M.right, PH = H - M.top - M.bottom;
    const months = data.months, n = months.length, svg = $("cpi-chart");
    const x = (i) => M.left + (PW * i) / (n - 1);
    const all = data.series.all_items.inflation;
    const vals = Object.values(data.series).flatMap((s) => s.inflation).filter((v) => v !== null);
    const lo = Math.floor(Math.min(0, ...vals) / 5) * 5, hi = Math.ceil(Math.max(...vals) / 5) * 5;
    const y = (v) => M.top + PH * (1 - (v - lo) / (hi - lo));

    const grid = el("g", { class: "axis" }, svg);
    for (let t = lo; t <= hi; t += 5) {
      el("line", { x1: M.left, x2: W - M.right, y1: y(t), y2: y(t), class: t === 0 ? "zero" : "grid" }, grid);
      el("text", { x: M.left - 8, y: y(t) + 4, "text-anchor": "end" }, grid, `${t}%`);
    }
    months.forEach((m, i) => {
      if (m.endsWith("-01") && (+m.slice(0, 4)) % 2 === 0) {
        el("text", { x: x(i), y: H - M.bottom + 26, class: "tick" }, svg, m.slice(0, 4));
      }
    });
    const path = (v) => {
      let d = "", pen = false;
      v.forEach((val, i) => {
        if (val === null) { pen = false; return; }
        d += `${pen ? "L" : "M"}${x(i).toFixed(1)},${y(val).toFixed(1)}`; pen = true;
      });
      return d;
    };
    const ref = el("path", { class: "ref-line", d: path(all) }, svg);
    const line = el("path", { class: "series-line" }, svg);
    const dot = el("circle", { r: 5, class: "dot-last" }, svg);
    const endLabel = el("text", { class: "end-label", "text-anchor": "end" }, svg);
    const hover = el("g", { class: "hover", style: "display:none" }, svg);
    const hLine = el("line", { y1: M.top, y2: H - M.bottom, class: "hover-line" }, hover);
    const hDot = el("circle", { r: 4, class: "hover-dot" }, hover);
    const hText = el("text", { class: "hover-text", y: M.top + 12 }, hover);
    let current = "all_items";

    function update(measure) {
      current = measure;
      const v = data.series[measure].inflation;
      line.setAttribute("d", path(v));
      ref.style.display = measure === "all_items" ? "none" : "";
      const last = n - 1;
      dot.setAttribute("cx", x(last)); dot.setAttribute("cy", y(v[last]));
      endLabel.setAttribute("x", x(last) - 8); endLabel.setAttribute("y", y(v[last]) - 10);
      endLabel.textContent = pct(v[last]);

      const idx = v.map((val, i) => [val, i]).filter(([val]) => val !== null);
      const [pv, pi] = idx.reduce((a, b) => (b[0] > a[0] ? b : a));
      const [lv, li] = idx.reduce((a, b) => (b[0] < a[0] ? b : a));
      $("cpi-latest").textContent = pct(v[last]);
      $("cpi-yago").textContent = pct(v[last - 12]);
      $("cpi-peak").textContent = `${pct(pv)}`;
      $("cpi-peak-l").textContent = `Highest, ${label(months[pi])}`;
      const gap = v[last] - all[last];
      let text = `${NAMES[measure]}: ${ABOUT[measure]} ` +
        `Inflation ranged from ${pct(lv)} (${label(months[li])}) to ${pct(pv)} (${label(months[pi])}).`;
      if (measure !== "all_items") {
        text += ` In ${longLabel(months[last])} it was ${Math.abs(gap).toFixed(1)} points ${gap >= 0 ? "above" : "below"} the headline rate.`;
      }
      $("cpi-finding").textContent = text;
    }

    // Pointer readout: nearest month under the cursor or finger.
    svg.addEventListener("pointermove", (e) => {
      const r = svg.getBoundingClientRect();
      const px = ((e.clientX - r.left) / r.width) * W;
      const i = Math.max(0, Math.min(n - 1, Math.round(((px - M.left) / PW) * (n - 1))));
      const v = data.series[current].inflation[i];
      if (v === null) { hover.style.display = "none"; return; }
      hover.style.display = "";
      hLine.setAttribute("x1", x(i)); hLine.setAttribute("x2", x(i));
      hDot.setAttribute("cx", x(i)); hDot.setAttribute("cy", y(v));
      const right = x(i) > W / 2;
      hText.setAttribute("x", x(i) + (right ? -8 : 8));
      hText.setAttribute("text-anchor", right ? "end" : "start");
      hText.textContent = `${label(months[i])}: ${pct(v)}`;
    });
    svg.addEventListener("pointerleave", () => { hover.style.display = "none"; });

    segmented($("cpi-measure"), Object.keys(NAMES).map((k) => ({ value: k, label: NAMES[k] })), "all_items", update);
  }

  /* ---------- Forecast: the next six months ---------- */
  const signedPts = (v) => `${v >= 0 ? "+" : "−"}${Math.abs(v).toFixed(2)}`;
  const axisRange = (vals, step) => [Math.floor(Math.min(0, ...vals) / step) * step, Math.ceil(Math.max(...vals) / step) * step];

  function nextYear(data, fc) {
    const W = 560, H = 330, M = { top: 18, right: 16, bottom: 52, left: 40 };
    const PW = W - M.left - M.right, PH = H - M.top - M.bottom, svg = $("fc-chart");
    const hist = data.series.all_items.inflation.slice(-36), hm = data.months.slice(-36);
    const cur = fc.current, months = hm.concat(cur.map((c) => c.month)), n = months.length;
    const [lo, hi] = axisRange(hist.concat(cur.map((c) => c.low), cur.map((c) => c.high)), 5);
    const x = (i) => M.left + (PW * i) / (n - 1), y = (v) => M.top + PH * (1 - (v - lo) / (hi - lo));
    const grid = el("g", { class: "axis" }, svg);
    for (let t = lo; t <= hi; t += 5) {
      el("line", { x1: M.left, x2: W - M.right, y1: y(t), y2: y(t), class: t === 0 ? "zero" : "grid" }, grid);
      el("text", { x: M.left - 8, y: y(t) + 4, "text-anchor": "end" }, grid, `${t}%`);
    }
    months.forEach((m, i) => { if (m.endsWith("-01")) el("text", { x: x(i), y: H - M.bottom + 26, class: "tick" }, svg, m.slice(0, 4)); });
    const h0 = hist.length - 1;
    const band = [[h0, hist[h0], hist[h0]], ...cur.map((c, k) => [h0 + 1 + k, c.low, c.high])];
    el("path", { class: "fc-band", d: band.map((b, i) => `${i ? "L" : "M"}${x(b[0])},${y(b[2])}`).join("") +
      band.slice().reverse().map((b) => `L${x(b[0])},${y(b[1])}`).join("") + "Z" }, svg);
    el("path", { class: "series-line", d: hist.map((v, i) => `${i ? "L" : "M"}${x(i)},${y(v)}`).join("") }, svg);
    el("path", { class: "fc-line", d: [[h0, hist[h0]], ...cur.map((c, k) => [h0 + 1 + k, c.forecast])]
      .map((p, i) => `${i ? "L" : "M"}${x(p[0])},${y(p[1])}`).join("") }, svg);
    el("line", { x1: x(h0), x2: x(h0), y1: M.top, y2: H - M.bottom, class: "hover-line" }, svg);
    el("text", { x: x(h0) + 6, y: M.top + 12, class: "end-label" }, svg, "Forecast →");
    cur.forEach((c, k) => { const d = el("circle", { cx: x(h0 + 1 + k), cy: y(c.forecast), r: 2.5, class: "dot-last" }, svg);
      el("title", {}, d, `${label(c.month)}: ${pct(c.forecast)} (likely ${pct(c.low)} to ${pct(c.high)})`); });

    [[1, "fc-n1"], [3, "fc-n3"], [6, "fc-n6"]].forEach(([h, id]) => {
      const c = cur[h - 1];
      $(id).textContent = pct(c.forecast);
      $(`${id}-l`).textContent = `${label(c.month)} (likely ${c.low.toFixed(1)}–${c.high.toFixed(1)}%)`;
    });
    // Describe the biggest expected move: usually a past jump dropping out of the annual comparison.
    let drop = 0, dropAt = 0;
    cur.forEach((c, k) => { const prev = k ? cur[k - 1].forecast : fc.latest_inflation; if (prev - c.forecast > drop) { drop = prev - c.forecast; dropAt = k; } });
    const end = cur[cur.length - 1];
    let text = `From ${pct(fc.latest_inflation)} in ${longLabel(fc.latest_month)}, the forecast reaches ${pct(end.forecast)} by ${longLabel(end.month)}.`;
    if (drop > 1) {
      text += ` The biggest step is in ${longLabel(cur[dropAt].month)} (−${drop.toFixed(1)} points), when ${longLabel(shiftYm(cur[dropAt].month, -12))}'s price jump drops out of the annual comparison: arithmetic, not a guess.`;
    }
    $("fc-finding").textContent = text;
  }

  const shiftYm = (ym, k) => { const d = new Date(Date.UTC(+ym.slice(0, 4), +ym.slice(5) - 1 + k, 1)); return d.toISOString().slice(0, 7); };

  /* ---------- Forecast: back-test on unseen years ---------- */
  function backtest(fc) {
    const W = 560, H = 330, M = { top: 18, right: 16, bottom: 52, left: 40 };
    const PW = W - M.left - M.right, PH = H - M.top - M.bottom, svg = $("bt-chart");
    const hs = Object.keys(fc.horizons);
    const all = hs.flatMap((h) => { const t = fc.horizons[h].test; return t.actual.concat(t.chosen, t["No change"]); });
    const [lo, hi] = axisRange(all, 5);
    const grid = el("g", { class: "axis" }, svg), ticks = el("g", {}, svg);
    const actual = el("path", { class: "series-line" }, svg), naive = el("path", { class: "naive-line" }, svg), model = el("path", { class: "fc-line" }, svg);
    for (let t = lo; t <= hi; t += 5) {
      const yy = M.top + PH * (1 - (t - lo) / (hi - lo));
      el("line", { x1: M.left, x2: W - M.right, y1: yy, y2: yy, class: t === 0 ? "zero" : "grid" }, grid);
      el("text", { x: M.left - 8, y: yy + 4, "text-anchor": "end" }, grid, `${t}%`);
    }
    const chosenList = $("fc-chosen");
    chosenList.replaceChildren(...hs.map((h) => { const li = document.createElement("li");
      li.textContent = `${h} month${h === "1" ? "" : "s"} ahead: ${fc.horizons[h].chosen}`; return li; }));

    function update(h) {
      const r = fc.horizons[h], t = r.test, n = t.target.length;
      const x = (i) => M.left + (PW * i) / (n - 1), y = (v) => M.top + PH * (1 - (v - lo) / (hi - lo));
      const line = (v) => v.map((val, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(val).toFixed(1)}`).join("");
      actual.setAttribute("d", line(t.actual)); naive.setAttribute("d", line(t["No change"])); model.setAttribute("d", line(t.chosen));
      ticks.replaceChildren();
      t.target.forEach((m, i) => { if (m.endsWith("-01")) el("text", { x: x(i), y: H - M.bottom + 26, class: "tick" }, ticks, m.slice(0, 4)); });
      const chosenMae = r.test_mae[r.chosen], naiveMae = r.test_mae["No change"];
      $("bt-mae").textContent = `${chosenMae.toFixed(2)} pts`;
      $("bt-naive").textContent = `${naiveMae.toFixed(2)} pts`;
      $("bt-gain").textContent = r.chosen === "No change" ? "—" : `${signedPts(r.gain_vs_no_change)} (${signedPts(r.gain_ci[0])} to ${signedPts(r.gain_ci[1])})`;
      $("bt-hl").textContent = `${h} month${h === "1" ? "" : "s"}`;
      const sure = r.gain_ci[0] > 0, worse = r.gain_ci[1] < 0;
      let text = `${h} month${h === "1" ? "" : "s"} ahead, the method chosen in advance was ${r.chosen.toLowerCase()}. `;
      if (r.chosen === "No change") text += "On the selection years nothing beat simply assuming inflation stays put, so the forecast above stops at six months rather than claim a year-ahead edge it didn't earn.";
      else if (sure) text += `It beat "no change" by ${r.gain_vs_no_change.toFixed(2)} points on average, and the 95% interval stays above zero, so the gain is unlikely to be luck.`;
      else if (worse) text += `It did worse than "no change" on the test years. The ranges on the forecast above reflect that.`;
      else text += `It did ${r.gain_vs_no_change >= 0 ? "better" : "worse"} than "no change" on average, but the 95% interval includes zero, so the test can't separate them.`;
      $("bt-finding").textContent = text;
    }
    segmented($("bt-h"), hs.map((h) => ({ value: h, label: `${h}` })), hs.includes("6") ? "6" : hs[0], update);
  }

  /* ---------- Figures quoted in the text, filled from data.json so they can't drift ---------- */
  function fill(data, fc) {
    const f = data.figures, p = data.pipeline, c = data.checks;
    const set = (id, text) => { const n = $(id); if (n) n.textContent = text; };
    set("kf-releases", num(p.releases_parsed));
    set("kf-span", `${p.first_month.slice(0, 4)}–${p.last_month.slice(0, 4)}`);
    set("kf-cells", num(c.excel_same_release.compared + (c.excel_series.compared || 0)));
    set("kf-mismatch", num(c.excel_same_release.mismatches + (c.excel_series.mismatches || 0)));
    const list = $("caught-list");
    if (list && data.caught) {
      list.replaceChildren(...data.caught.map((text) => { const li = document.createElement("li"); li.textContent = text; return li; }));
    }
    document.querySelectorAll("[data-fig]").forEach((n) => {
      const k = n.dataset.fig, v = k.split(".").reduce((o, key) => (o == null ? o : o[key]), { f, p, c, fc });
      if (v == null) return;
      n.textContent = n.dataset.fmt === "pct" ? pct(v) : n.dataset.fmt === "month" ? longLabel(v)
        : typeof v === "number" ? num(v) : v;
    });
  }

  Promise.all([fetch("data.json").then((r) => r.json()), fetch("forecast.json").then((r) => r.json())])
    .then(([data, fc]) => { fill(data, fc); inflation(data); nextYear(data, fc); backtest(fc); })
    .catch(() => { const f = $("cpi-finding"); if (f) f.textContent = "The chart data could not be loaded."; });
})();
