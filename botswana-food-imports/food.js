/* Botswana food imports page. Data: data.json, written by analysis.py from the Statistics Botswana table. */
(function () {
  "use strict";

  const NS = "http://www.w3.org/2000/svg";
  const $ = (id) => document.getElementById(id);
  const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  const label = (ym) => `${MONTHS[Number(ym.slice(5)) - 1]} ${ym.slice(0, 4)}`;
  const pula = (v) => `P${v.toLocaleString("en-GB", { minimumFractionDigits: 1, maximumFractionDigits: 1 })}m`;
  const pct = (x) => `${(x * 100).toFixed(0)}%`;
  const signed = (x) => `${x >= 0 ? "+" : "−"}${Math.abs(x * 100).toFixed(0)}%`;

  function el(tag, attrs, parent, text) {
    const n = document.createElementNS(NS, tag);
    for (const k in attrs) n.setAttribute(k, attrs[k]);
    if (text !== undefined) n.textContent = text;
    if (parent) parent.appendChild(n);
    return n;
  }

  /* ---------- Descriptive: one category over time ---------- */
  function imports(data) {
    const W = 560, H = 330, M = { top: 18, right: 16, bottom: 44, left: 52 };
    const PW = W - M.left - M.right, PH = H - M.top - M.bottom;
    const months = data.months, n = months.length, svg = $("fi-chart"), select = $("fi-select");
    const total = data.chapters.reduce((s, c) => s + c.values[n - 1], 0);
    const series = [{ code: "ALL", name: "All food and beverages", values: months.map((_, i) => data.chapters.reduce((s, c) => s + c.values[i], 0)) },
      ...data.chapters];

    series.forEach((c) => {
      const o = document.createElement("option");
      o.value = c.code; o.textContent = c.code === "ALL" ? c.name : `${c.name} (HS ${c.code})`;
      select.appendChild(o);
    });

    // ranked bars for August
    const rank = $("fi-rank"), max = data.chapters[0].values[n - 1];
    const bars = data.chapters.map((c) => {
      const b = document.createElement("button");
      b.type = "button"; b.className = "rank-row"; b.setAttribute("role", "listitem");
      b.innerHTML = `<span class="rank-name">${c.name}</span><span class="rank-bar"><span style="width:${(c.values[n - 1] / max * 100).toFixed(1)}%"></span></span><span class="rank-val">${pula(c.values[n - 1])}</span>`;
      b.addEventListener("click", () => { select.value = c.code; update(); $("imports").scrollIntoView({ behavior: "smooth" }); });
      rank.appendChild(b);
      return [c.code, b];
    });

    const x = (i) => M.left + (PW * i) / (n - 1);
    const grid = el("g", { class: "axis" }, svg);
    [0, 4, 8, 12, 16, 19].forEach((i) => el("text", { x: x(i), y: H - M.bottom + 18, class: i === 16 ? "tick tick-minor" : "tick", ...(i === n - 1 ? { style: "text-anchor:end" } : {}) }, svg, label(months[i]).replace(" 20", " ’")));
    const avgLine = el("line", { class: "avg-line" }, svg);
    const area = el("path", { class: "series-area" }, svg);
    const line = el("path", { class: "series-line" }, svg);
    const dots = el("g", {}, svg);
    const peak = el("text", { class: "end-label", "text-anchor": "middle" }, svg);

    function niceStep(v) {  // a round tick step giving about 4 gridlines
      const raw = v / 5, mag = Math.pow(10, Math.floor(Math.log10(raw)));
      return [1, 2, 2.5, 5, 10].map((m) => m * mag).find((st) => st >= raw);
    }

    function update() {
      const s = series.find((c) => c.code === select.value), v = s.values;
      const step = niceStep(Math.max(...v) * 1.08), top = Math.ceil(Math.max(...v) * 1.08 / step) * step;
      const y = (val) => M.top + PH * (1 - val / top);
      grid.replaceChildren();
      for (let k = 0; k * step <= top + 1e-9; k++) {
        const t = k * step;
        el("line", { x1: M.left, x2: W - M.right, y1: y(t), y2: y(t), class: k ? "grid" : "zero" }, grid);
        el("text", { x: M.left - 8, y: y(t) + 4, "text-anchor": "end" }, grid, t >= 1000 ? `${+(t / 1000).toFixed(2)}bn` : `${+t.toFixed(1)}`);
      }
      const pts = v.map((val, i) => [x(i), y(val)]);
      const d = pts.map((p, i) => `${i ? "L" : "M"}${p[0].toFixed(1)},${p[1].toFixed(1)}`).join("");
      line.setAttribute("d", d);
      area.setAttribute("d", `${d}L${x(n - 1)},${y(0)}L${x(0)},${y(0)}Z`);
      const mean = v.reduce((a, b) => a + b, 0) / n;
      avgLine.setAttribute("x1", M.left); avgLine.setAttribute("x2", W - M.right);
      avgLine.setAttribute("y1", y(mean)); avgLine.setAttribute("y2", y(mean));
      dots.replaceChildren();
      pts.forEach((p, i) => {
        const c = el("circle", { cx: p[0], cy: p[1], r: i === n - 1 ? 5 : 3, class: i === n - 1 ? "dot-last" : "dot" }, dots);
        el("title", {}, c, `${label(months[i])}: ${pula(v[i])}`);
      });
      const iMax = v.indexOf(Math.max(...v));
      peak.setAttribute("x", Math.min(Math.max(x(iMax), M.left + 40), W - M.right - 40));
      peak.setAttribute("y", y(v[iMax]) - 10);
      peak.textContent = `Peak ${pula(v[iMax])}`;

      const last = v[n - 1], yoy = last / v[n - 13] - 1, mom = last / v[n - 2] - 1;
      $("fi-latest").textContent = pula(last);
      $("fi-yoy").textContent = signed(yoy);
      $("fi-share").textContent = s.code === "ALL" ? "100%" : pct(last / total);
      bars.forEach(([code, b]) => b.classList.toggle("active", code === s.code));

      const iMin = v.indexOf(Math.min(...v));
      const swing = (Math.max(...v) - Math.min(...v)) / mean;
      let text = `${s.name} averaged ${pula(mean)} a month. The highest month was ${label(months[iMax])} (${pula(v[iMax])}) and the lowest ` +
        `${label(months[iMin])} (${pula(v[iMin])}). August was ${signed(mom)} on July.`;
      if (swing > 1.2) text += " Monthly values swing widely relative to the average, which makes next-month direction hard to call.";
      $("fi-finding").textContent = text;
    }
    select.addEventListener("change", update);
    select.value = "10";
    update();
  }

  /* ---------- Predictive: model comparison ---------- */
  function models(results) {
    const names = Object.keys(results).filter((k) => typeof results[k] === "object" && !Array.isArray(results[k]));
    const best = names.reduce((a, b) => (results[b].cv_auc > results[a].cv_auc ? b : a));
    const body = $("fm-rows");
    names.forEach((name) => {
      const r = results[name], tr = document.createElement("tr");
      tr.innerHTML = `<th scope="row">${name}${name === best ? ' <span class="tag">Best</span>' : ""}</th>` +
        `<td class="num">${r.cv_auc.toFixed(2)}</td><td class="num">±${r.cv_auc_sd.toFixed(2)}</td><td class="num">${r.holdout_auc.toFixed(2)}</td>`;
      body.appendChild(tr);
    });

    // fold dots: one row per method, x = AUC
    const svg = $("fm-folds"), W = 560, L = 170, R = 20, row = 46, top = 24;
    const x = (a) => L + (W - L - R) * a;
    [0, 0.25, 0.5, 0.75, 1].forEach((t) => {
      el("line", { x1: x(t), x2: x(t), y1: top - 12, y2: top + row * names.length - 18, class: t === 0.5 ? "zero" : "grid" }, svg);
      el("text", { x: x(t), y: top + row * names.length, class: "tick" }, svg, t.toFixed(2));
    });
    el("text", { x: x(0.5) + 6, y: top - 2, class: "coin" }, svg, "coin toss");
    names.forEach((name, j) => {
      const yy = top + 12 + row * j, r = results[name];
      el("text", { x: L - 12, y: yy + 4, "text-anchor": "end", class: "row-label" }, svg, name.replace(" (no model)", ""));
      el("line", { x1: x(Math.min(...r.fold_auc)), x2: x(Math.max(...r.fold_auc)), y1: yy, y2: yy, class: "range" }, svg);
      r.fold_auc.forEach((a, i) => {
        const c = el("circle", { cx: x(a), cy: yy, r: 5, class: "fold-dot" }, svg);
        el("title", {}, c, `${label(results.cv_months[i])}: ${a.toFixed(2)}`);
      });
      el("line", { x1: x(r.cv_auc), x2: x(r.cv_auc), y1: yy - 11, y2: yy + 11, class: "mean-tick" }, svg);
    });
  }

  /* ---------- Holdout: August predictions ---------- */
  function holdout(data) {
    const results = data.results, names = Object.keys(results).filter((k) => typeof results[k] === "object" && !Array.isArray(results[k]));
    const chapterName = Object.fromEntries(data.chapters.map((c) => [c.code, c.name]));
    const group = $("fa-methods");
    let current = "Logistic regression";

    const buttons = names.map((name) => {
      const b = document.createElement("button");
      b.type = "button"; b.setAttribute("role", "radio"); b.textContent = name.replace(" (no model)", "");
      b.addEventListener("click", () => { current = name; update(); });
      b.addEventListener("keydown", (e) => {
        if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
        const i = (names.indexOf(current) + (e.key === "ArrowRight" ? 1 : names.length - 1)) % names.length;
        current = names[i]; update(); buttons[i].focus();
      });
      group.appendChild(b);
      return b;
    });

    function update() {
      const r = results[current], isRule = current.startsWith("Rule");
      buttons.forEach((b, i) => {
        const on = names[i] === current;
        b.setAttribute("aria-checked", on); b.tabIndex = on ? 0 : -1;
      });
      const rows = r.holdout.slice().sort((a, b) => b.score - a.score);
      const lo = Math.min(...rows.map((d) => d.score)), hi = Math.max(...rows.map((d) => d.score));
      const body = $("fa-rows");
      body.replaceChildren();
      rows.forEach((d) => {
        const res = d.predicted && d.actual ? ["Rise caught", "ok"] : d.predicted ? ["False alarm", "bad"]
          : d.actual ? ["Rise missed", "bad"] : ["Correctly quiet", "ok"];
        const w = hi > lo ? (d.score - lo) / (hi - lo) : 0.5;
        const tr = document.createElement("tr");
        tr.innerHTML = `<th scope="row">${chapterName[d.chapter]}</th>` +
          `<td><span class="meter${d.predicted ? " flagged" : ""}"><span style="width:${(8 + w * 92).toFixed(0)}%"></span></span>` +
          `<span class="meter-val">${isRule ? `${pct(Math.abs(d.score))} ${d.score >= 0 ? "below" : "above"} avg` : d.score.toFixed(2)}</span></td>` +
          `<td><span class="result ${res[1]}">${res[0]}</span></td>`;
        body.appendChild(tr);
      });
      const [[tn, fp], [fn, tp]] = r.confusion;
      $("fa-recall").textContent = `${tp} of ${tp + fn}`;
      $("fa-precision").textContent = `${tp} of ${tp + fp}`;
      $("fa-accuracy").textContent = `${tp + tn} of ${tp + tn + fp + fn}`;
      const how = isRule ? "Flags categories that ended July below their 3-month average (score: how far below)."
        : "Flags categories with a score of 0.50 or more.";
      $("fa-finding").textContent = `${how} It caught ${tp} of the ${tp + fn} categories that rose, with ${fp} false alarm${fp === 1 ? "" : "s"}.` +
        (current === "Logistic regression" ? " Best at not missing rises, at the cost of more false alarms." : "") +
        (current === "Random forest" ? " Fewest false alarms, but it missed more rises." : "") +
        (isRule ? " A free benchmark: any model has to beat this to be worth running." : "");
    }
    update();
  }

  fetch("data.json")
    .then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); })
    .then((data) => { imports(data); models(data.results); holdout(data); })
    .catch(() => {
      document.querySelectorAll(".demo-finding").forEach((p) => { p.textContent = "The data could not be loaded. Run analysis.py to see the results."; });
    });
})();
