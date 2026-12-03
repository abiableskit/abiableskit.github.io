/* Botswana food imports page. I draw every chart myself as SVG instead of using a chart library, so the page
   stays small and fast on phones and shows exactly what the Python produced. Data: data.json, written by analysis.py (from data/ built by build_data.py),
   and supply.json, written by build_supply.py. */
(function () {
  "use strict";

  const NS = "http://www.w3.org/2000/svg";
  const $ = (id) => document.getElementById(id);
  const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  const FULL = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
  const label = (ym) => `${MONTHS[Number(ym.slice(5)) - 1]} ${ym.slice(0, 4)}`;
  const longLabel = (ym) => `${FULL[Number(ym.slice(5)) - 1]} ${ym.slice(0, 4)}`;
  const shift = (ym, k) => { const d = new Date(Date.UTC(+ym.slice(0, 4), +ym.slice(5) - 1 + k, 1)); return d.toISOString().slice(0, 7); };
  const pula = (v) => `P${v.toLocaleString("en-GB", { minimumFractionDigits: 1, maximumFractionDigits: 1 })}m`;
  const pct = (x) => `${(x * 100).toFixed(0)}%`;
  const signed = (x) => `${x >= 0 ? "+" : "−"}${Math.abs(x * 100).toFixed(0)}%`;
  const signedNum = (x) => `${x >= 0 ? "+" : "−"}${Math.abs(x).toFixed(2)}`;
  const shortName = (m) => m.replace("Rule: ", "").replace(/^./, (c) => c.toUpperCase());

  // Small helper I use everywhere: create an SVG element, set its attributes and add it to the page.
  function el(tag, attrs, parent, text) {
    const n = document.createElementNS(NS, tag);
    for (const k in attrs) n.setAttribute(k, attrs[k]);
    if (text !== undefined) n.textContent = text;
    if (parent) parent.appendChild(n);
    return n;
  }

  /** Accessible single-choice button group (radio semantics, arrow keys move). */
  // I built this so the toggle works with the keyboard and screen readers, not just a mouse.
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

  /* ---------- Descriptive: one category over time ---------- */
  function imports(data) {
    const W = 560, H = 330, M = { top: 18, right: 16, bottom: 44, left: 52 };
    const PW = W - M.left - M.right, PH = H - M.top - M.bottom;
    const months = data.months, n = months.length, svg = $("fi-chart"), select = $("fi-select");
    const total = data.total[n - 1];
    const series = [{ code: "ALL", name: "All food and beverages", values: data.total }, ...data.chapters];

    series.forEach((c) => {
      const o = document.createElement("option");
      o.value = c.code; o.textContent = c.code === "ALL" || c.code === "Rest" ? c.name : `${c.name} (HS ${c.code})`;
      select.appendChild(o);
    });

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
    [0, 6, 12, 18, 24, 30, 36, n - 1].forEach((i, k) => el("text", {
      x: x(i), y: H - M.bottom + 18, class: k % 2 ? "tick tick-minor" : "tick", ...(i === n - 1 ? { style: "text-anchor:end" } : {}),
    }, svg, label(months[i]).replace(" 20", " ’")));
    const grid = el("g", { class: "axis" }, svg);
    const area = el("path", { class: "series-area" }, svg);
    const avg = el("path", { class: "avg-line" }, svg);
    const line = el("path", { class: "series-line" }, svg);
    const dots = el("g", {}, svg);
    const peak = el("text", { class: "end-label", "text-anchor": "middle" }, svg);

    function niceStep(v) {  // a round tick step giving about 5 gridlines
      const raw = v / 5, mag = Math.pow(10, Math.floor(Math.log10(raw)));
      return [1, 2, 2.5, 5, 10].map((m) => m * mag).find((st) => st >= raw);
    }
    const path = (pts) => pts.map((p, i) => `${i ? "L" : "M"}${p[0].toFixed(1)},${p[1].toFixed(1)}`).join("");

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
      line.setAttribute("d", path(pts));
      area.setAttribute("d", `${path(pts)}L${x(n - 1)},${y(0)}L${x(0)},${y(0)}Z`);
      // trailing 12-month average from the 12th month on: what the model compares each month against
      const roll = v.map((_, i) => (i < 11 ? null : v.slice(i - 11, i + 1).reduce((a, b) => a + b, 0) / 12));
      avg.setAttribute("d", path(roll.map((r, i) => (r === null ? null : [x(i), y(r)])).filter(Boolean)));
      dots.replaceChildren();
      pts.forEach((p, i) => {
        const c = el("circle", { cx: p[0], cy: p[1], r: i === n - 1 ? 5 : 2.5, class: i === n - 1 ? "dot-last" : "dot" }, dots);
        el("title", {}, c, `${label(months[i])}: ${pula(v[i])}`);
      });
      const iMax = v.indexOf(Math.max(...v));
      peak.setAttribute("x", Math.min(Math.max(x(iMax), M.left + 40), W - M.right - 40));
      peak.setAttribute("y", y(v[iMax]) - 10);
      peak.textContent = `Peak ${pula(v[iMax])}`;

      const last = v[n - 1];
      $("fi-latest").textContent = pula(last);
      $("fi-yoy").textContent = signed(last / v[n - 13] - 1);
      $("fi-share").textContent = pct(last / total);
      bars.forEach(([code, b]) => b.classList.toggle("active", code === s.code));

      const yearAvg = (yr) => { const idx = months.map((m, i) => (m.startsWith(yr) ? i : -1)).filter((i) => i >= 0); return idx.reduce((a, i) => a + v[i], 0) / idx.length; };
      const a23 = yearAvg("2023"), a25 = yearAvg("2025"), vs12 = last / roll[n - 1] - 1;
      let text = `${s.name} averaged ${pula(a23)} a month in 2023 and ${pula(a25)} in 2025 (${signed(a25 / a23 - 1)}). ` +
        `The highest month was ${label(months[iMax])} at ${pula(v[iMax])}. August 2026 was ${signed(vs12)} against its 12-month average`;
      text += vs12 < -0.05 ? "; in the test period, gaps like this more often closed than widened."
        : vs12 > 0.05 ? "; in the test period, gaps like this more often closed than widened." : ".";
      $("fi-finding").textContent = text;
    }
    select.addEventListener("change", update);
    select.value = "10";
    update();
  }

  /* ---------- Data checks: revisions ---------- */
  function revisions(data) {
    const list = $("rev-list");
    list.replaceChildren();
    data.revisions.forEach((r) => {
      const li = document.createElement("li");
      li.textContent = `${label(r.later_report)} report vs ${label(r.earlier_report)}: totals revised ${r.mean_abs_revision_pct.toFixed(2)}% on average (max ${r.max_abs_revision_pct.toFixed(1)}%)`;
      list.appendChild(li);
    });
  }

  /* ---------- Predictive: method comparison ---------- */
  function comparison(data) {
    const svg = $("fm-ci");
    let current = "3", compact = null;

    function render(h) {
      current = h;
      // Narrow screens: labels go on their own line above each interval and the drawing is narrower, so text stays readable.
      compact = svg.parentElement.clientWidth < 520;
      const W = compact ? 340 : 560, L = compact ? 12 : 190, R = compact ? 14 : 20, row = compact ? 50 : 40, top = compact ? 22 : 22;
      const lift = compact ? 14 : 0;  // space for the label line
      const x = (a) => L + (W - L - R) * Math.max(0, Math.min(1, a));
      const res = h === "3" ? data.three_month : data.one_month, names = Object.keys(res.methods);
      const body = $("fm-rows");
      body.replaceChildren();
      names.forEach((name) => {
        const r = res.methods[name], tr = document.createElement("tr");
        tr.innerHTML = `<th scope="row">${shortName(name)}${name === res.chosen ? ' <span class="tag">Chosen in advance</span>' : ""}</th>` +
          `<td class="num">${r.selection_auc.toFixed(2)}</td>` +
          `<td class="num"><strong>${r.auc.toFixed(2)}</strong><span class="ci">${r.low.toFixed(2)}–${r.high.toFixed(2)}</span></td>` +
          `<td class="num">${r.tp} of ${r.tp + r.fn}</td>`;
        body.appendChild(tr);
      });

      svg.replaceChildren();
      const H = top + row * names.length + 14;
      svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
      svg.classList.toggle("compact", compact);
      [0, 0.25, 0.5, 0.75, 1].forEach((t) => {
        el("line", { x1: x(t), x2: x(t), y1: top - 10, y2: top + row * names.length - 14, class: t === 0.5 ? "zero" : "grid" }, svg);
        el("text", { x: x(t), y: top + row * names.length + 2, class: "tick" }, svg, compact && (t === 0.25 || t === 0.75) ? "" : t.toFixed(compact ? 1 : 2));
      });
      el("text", { x: x(0.5) + 6, y: top - 2, class: "coin" }, svg, "coin toss");
      names.forEach((name, j) => {
        const yy = top + 12 + lift + row * j - (compact ? 4 : 0), r = res.methods[name], chosen = name === res.chosen;
        if (compact) el("text", { x: L, y: yy - 12, class: "row-label" + (chosen ? " chosen" : "") }, svg, shortName(name) + `  ${r.auc.toFixed(2)}`);
        else el("text", { x: L - 12, y: yy + 4, "text-anchor": "end", class: "row-label" + (chosen ? " chosen" : "") }, svg, shortName(name));
        el("line", { x1: x(r.low), x2: x(r.high), y1: yy, y2: yy, class: "range" + (chosen ? " chosen" : "") }, svg);
        const c = el("circle", { cx: x(r.auc), cy: yy, r: 6, class: chosen ? "ci-dot chosen" : "ci-dot" }, svg);
        el("title", {}, c, `${shortName(name)}: ${r.auc.toFixed(3)} (${r.low.toFixed(2)} to ${r.high.toFixed(2)})`);
      });

      const c = res.methods[res.chosen], ahead = h === "3" ? "Three months" : "One month";
      let text = `${ahead} ahead, ${shortName(res.chosen).toLowerCase()} was chosen on the selection months ` +
        `and scored ${c.auc.toFixed(2)} on the 12 test months (95% interval ${c.low.toFixed(2)} to ${c.high.toFixed(2)}), ` +
        `catching ${c.tp} of ${c.tp + c.fn} rises.`;
      if (c.diff !== undefined) {
        text += ` It beat the best rule by ${signedNum(c.diff)} (interval ${signedNum(c.diff_low)} to ${signedNum(c.diff_high)})` +
          (c.diff_low > 0 ? ": a real improvement, not luck." : ", which is within the range of chance.");
      }
      const best = names.reduce((a, b) => (res.methods[b].auc > res.methods[a].auc ? b : a));
      if (best !== res.chosen) {
        text += ` ${shortName(best)} scored higher on the test (${res.methods[best].auc.toFixed(2)}), but picking it now would be ` +
          "hindsight, so the result reported is the method chosen in advance.";
      }
      $("fm-finding").textContent = text;
    }
    segmented($("fm-horizon"), [{ value: "1", label: "Next month" }, { value: "3", label: "Three months ahead" }], "3", render);
    let timer;
    // I only redraw when the layout actually switches between narrow and wide, and wait 150 ms so dragging the
    // window doesn't redraw hundreds of times.
    window.addEventListener("resize", () => {
      clearTimeout(timer);
      timer = setTimeout(() => { if ((svg.parentElement.clientWidth < 520) !== compact) render(current); }, 150);
    });
  }

  /* ---------- Test months explorer ---------- */
  function explorer(data) {
    const names = Object.keys(data.one_month.methods);
    const chapterName = Object.fromEntries(data.chapters.map((c) => [c.code, c.name]));
    const range = $("fa-range");
    let h = "3", method = data.three_month.chosen;

    function update() {
      const res = h === "3" ? data.three_month : data.one_month, months = res.test_months;
      range.max = months.length - 1;
      const target = months[Math.min(+range.value, months.length - 1)], made = shift(target, -Number(h));
      $("fa-out").textContent = longLabel(target);
      const isRule = method.startsWith("Rule");
      // Highest score first: that is how a buyer would use the list.
      const rows = data.predictions[h][target].map((d) => ({ ...d, score: d[method], flag: d.flags[method] === 1 }))
        .sort((a, b) => b.score - a.score);
      const lo = Math.min(...rows.map((d) => d.score)), hi = Math.max(...rows.map((d) => d.score));
      const body = $("fa-rows");
      body.replaceChildren();
      let tp = 0, fp = 0, fn = 0, tn = 0;
      rows.forEach((d) => {
        const r = d.flag && d.rises ? ["Rise caught", "ok"] : d.flag ? ["False alarm", "bad"] : d.rises ? ["Rise missed", "bad"] : ["Correctly quiet", "ok"];
        if (d.flag && d.rises) tp++; else if (d.flag) fp++; else if (d.rises) fn++; else tn++;
        const w = hi > lo ? (d.score - lo) / (hi - lo) : 0.5;
        const tr = document.createElement("tr");
        tr.innerHTML = `<th scope="row">${chapterName[d.chapter]}<span class="row-sub">${pula(d.value)} → ${pula(d.future_value)}</span></th>` +
          `<td><span class="meter${d.flag ? " flagged" : ""}"><span style="width:${(8 + w * 92).toFixed(0)}%"></span></span>` +
          `<span class="meter-val">${isRule ? signed(d.score) : d.score.toFixed(2)}</span></td>` +
          `<td><span class="result ${r[1]}">${r[0]}</span></td>`;
        body.appendChild(tr);
      });
      $("fa-recall").textContent = `${tp} of ${tp + fn}`;
      $("fa-precision").textContent = `${tp} of ${tp + fp}`;
      $("fa-accuracy").textContent = `${tp + tn} of ${rows.length}`;
      const how = isRule ? (method.includes("recovers") ? "flags categories below their 3-month average"
        : "flags categories that rose over the same months last year") : "flags categories with a score of 0.50 or more";
      $("fa-finding").textContent = `Predicted with data up to ${longLabel(made)}: will ${longLabel(target)} be higher than ` +
        `${longLabel(made)}? ${shortName(method)} ${how}. Under each category: ${label(made)} → ${label(target)}.`;
    }

    segmented($("fa-horizon"), [{ value: "1", label: "Next month" }, { value: "3", label: "Three months ahead" }], h, (v) => { h = v; update(); });
    segmented($("fa-methods"), names.map((m) => ({ value: m, label: shortName(m) })), method, (v) => { method = v; update(); });
    range.addEventListener("input", update);
  }

  /* ---------- Context: cereals grown locally vs imported (annual, supply.json from build_supply.py) ---------- */
  function cereals(sup) {
    const W = 560, H = 330, M = { top: 28, right: 12, bottom: 40, left: 52 };
    const PW = W - M.left - M.right, PH = H - M.top - M.bottom, svg = $("sc-chart");
    const kt = (t) => t >= 100000 ? `${Math.round(t / 1000)}k` : t >= 10000 ? `${Math.round(t / 1000)}k` : t >= 1000 ? `${(t / 1000).toFixed(1)}k` : `${Math.round(t)}`;
    const tonnes = (t) => `${Math.round(t / 1000).toLocaleString("en-GB")},000 t`;
    const share = (r) => r.local_share_pct === null ? "None recorded" : `${r.local_share_pct.toFixed(r.local_share_pct < 10 ? 1 : 0)}%`;
    const fx = sup.checks.implied_pula_per_usd;
    $("sc-fx").textContent = `${Object.values(fx).map((v) => v.toFixed(1)).join(" and ")}`;

    function draw(crop) {
      const rows = sup.rows.filter((r) => r.crop === crop);
      const byYear = Object.fromEntries(rows.map((r) => [r.year, r]));
      const max = Math.max(...rows.map((r) => Math.max(r.import_tonnes, r.production_tonnes || 0))) * 1.1;
      const y = (v) => M.top + PH - (PH * v) / max;
      svg.replaceChildren();
      const axis = el("g", { class: "axis" }, svg);
      const step = max > 200000 ? 100000 : max > 80000 ? 25000 : 10000;
      for (let v = 0; v <= max; v += step) {
        el("line", { x1: M.left, x2: W - M.right, y1: y(v), y2: y(v), class: v === 0 ? "zero" : "grid" }, axis);
        el("text", { x: M.left - 8, y: y(v) + 4, style: "text-anchor:end" }, axis, v === 0 ? "0" : kt(v));
      }
      const slot = PW / sup.years.length, bw = Math.min(46, slot * 0.32);
      sup.years.forEach((yr, i) => {
        const r = byYear[yr], cx = M.left + slot * (i + 0.5), g = el("g", {}, svg);
        const bars = [
          { v: r.production_tonnes, x: cx - bw - 2, cls: r.production_official ? "sc-prod" : "sc-prod sc-est" },
          { v: r.import_tonnes, x: cx + 2, cls: "sc-imp" },
        ];
        bars.forEach((b) => {
          if (b.v === null) {
            el("text", { x: b.x + bw / 2, y: y(0) - 6, class: "bar-label sc-val" }, g, "none");
            return;
          }
          el("rect", { x: b.x, y: y(b.v), width: bw, height: Math.max(1, y(0) - y(b.v)), class: b.cls }, g);
          el("text", { x: b.x + bw / 2, y: y(b.v) - 6, class: "bar-label sc-val" }, g, kt(b.v));
        });
        el("text", { x: cx, y: H - M.bottom + 20, class: "tick" }, g, String(yr) + (r.production_official || r.production_tonnes === null ? "" : "*"));
        const title = el("title", {}, g);
        title.textContent = `${yr}: produced ${r.production_tonnes === null ? "no record" : tonnes(r.production_tonnes)} (${r.production_flag}), imported ${tonnes(r.import_tonnes)}`;
      });

      const first = byYear[2021], mid = byYear[2023], last = byYear[2024];
      $("sc-first").textContent = share(first);
      $("sc-last").textContent = share(mid);
      $("sc-imp").textContent = tonnes(last.import_tonnes);
      const finding = {
        Maize: `On official figures, local farms grew ${share(first)} of the maize Botswana used in 2021 and ${share(mid)} in 2023. Imports rose to ${tonnes(last.import_tonnes)} in 2024; with the outside estimate of the 2024 harvest, the local share is about ${share(last)}.`,
        Sorghum: `Botswana grew ${share(first)} of its sorghum in 2021 and ${share(mid)} in 2023. Imports then rose to ${tonnes(last.import_tonnes)} in 2024, more than the ${tonnes(last.production_tonnes)} outside estimate of the local harvest. Confirm with the official 2024 figure before relying on it.`,
        Wheat: `Almost all wheat is imported: local farms supplied between ${Math.min(...rows.map((r) => r.local_share_pct)).toFixed(1)}% and ${Math.max(...rows.map((r) => r.local_share_pct)).toFixed(1)}% each year.`,
        Rice: `FAOSTAT records no rice grown in Botswana, so all of it is imported: ${tonnes(first.import_tonnes)} in 2021, rising to ${tonnes(last.import_tonnes)} in 2024.`,
      }[crop];
      $("sc-finding").textContent = finding + " These figures show what happened, not why.";
    }
    segmented($("sc-crop"), sup.crops.map((c) => ({ value: c, label: c })), "Maize", draw);
  }

  function headline(data) {
    const c = data.three_month.methods[data.three_month.chosen];
    $("kf-auc").textContent = c.auc.toFixed(2);
    if (c.diff !== undefined) {
      $("kf-diff").textContent = signedNum(c.diff);
      $("kf-diff-l").textContent = `Better than the best rule of thumb (95% interval ${signedNum(c.diff_low)} to ${signedNum(c.diff_high)})`;
    }
    $("sig-3").textContent = data.signal_12m_auc["3"].toFixed(2);
    $("sig-1").textContent = data.signal_12m_auc["1"].toFixed(2);
  }

  fetch("supply.json")
    .then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); })
    .then(cereals)
    .catch((e) => { console.error(e); $("sc-finding").textContent = "The cereal data could not be loaded. Run build_supply.py."; });

  // The page never calculates results itself; it only shows what the tested Python wrote to data.json.
  // If loading fails, I show a clear message instead of an empty chart.
  fetch("data.json")
    .then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); })
    .then((data) => {
      headline(data); imports(data); revisions(data); comparison(data); explorer(data);
      const target = location.hash && document.getElementById(location.hash.slice(1));
      if (target) target.scrollIntoView();
    })
    .catch((e) => {
      console.error(e);
      document.querySelectorAll(".demo-finding").forEach((p) => { p.textContent = "The data could not be loaded. Run analysis.py to see the results."; });
    });
})();
