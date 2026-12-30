/* Botswana Open Stats page: exports by product and destination, GDP and the nowcast, revisions, the agency's
   errors, and the downloads list. Same hand-drawn SVG style as cpi.js and trade.js. Data: data.json. */
(function () {
  "use strict";

  const NS = "http://www.w3.org/2000/svg";
  const $ = (id) => document.getElementById(id);
  const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  const FULL = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
  const longLabel = (ym) => `${FULL[+ym.slice(5) - 1]} ${ym.slice(0, 4)}`;
  const qLabel = (q) => `${q.slice(5)} ${q.slice(0, 4)}`;
  const pct = (v) => `${v.toFixed(1)}%`;
  const signed = (v) => `${v >= 0 ? "+" : "−"}${Math.abs(v).toFixed(1)}%`;
  const num = (v) => v.toLocaleString("en-GB");
  const bn = (m) => `P${(m / 1000).toFixed(1)} bn`;
  const W = 560, H = 330, M = { top: 18, right: 16, bottom: 52, left: 44 };
  const PW = W - M.left - M.right, PH = H - M.top - M.bottom;

  function el(tag, attrs, parent, text) {
    const n = document.createElementNS(NS, tag);
    for (const k in attrs) n.setAttribute(k, attrs[k]);
    if (text !== undefined) n.textContent = text;
    if (parent) parent.appendChild(n);
    return n;
  }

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

  /** Axis from lo to hi with a round step; draws gridlines and labels; returns the y scale. */
  function yAxis(svg, lo, hi, fmt) {
    const span = hi - lo, step = [1, 2, 2.5, 5, 10, 20, 25, 50].find((s) => span / s <= 6) || 100;
    lo = Math.floor(lo / step) * step; hi = Math.ceil(hi / step) * step;
    const y = (v) => M.top + PH * (1 - (v - lo) / (hi - lo));
    const g = el("g", { class: "axis" }, svg);
    for (let t = lo; t <= hi + 1e-9; t += step) {
      el("line", { x1: M.left, x2: W - M.right, y1: y(t), y2: y(t), class: Math.abs(t) < 1e-9 ? "zero" : "grid" }, g);
      el("text", { x: M.left - 8, y: y(t) + 4, "text-anchor": "end" }, g, fmt(t));
    }
    return y;
  }

  function hoverIndex(svg, n, xOf, onIndex, onLeave) {
    const line = el("line", { y1: M.top, y2: H - M.bottom, class: "hover-line", style: "display:none" }, svg);
    svg.addEventListener("pointermove", (e) => {
      const r = svg.getBoundingClientRect(), px = ((e.clientX - r.left) / r.width) * W;
      let best = 0;
      for (let i = 1; i < n; i++) if (Math.abs(xOf(i) - px) < Math.abs(xOf(best) - px)) best = i;
      line.style.display = ""; line.setAttribute("x1", xOf(best)); line.setAttribute("x2", xOf(best));
      onIndex(best);
    });
    svg.addEventListener("pointerleave", () => { line.style.display = "none"; onLeave(); });
  }

  const path = (pts) => { let d = "", pen = false; pts.forEach(([x, y]) => { if (y === null || Number.isNaN(y)) { pen = false; return; } d += `${pen ? "L" : "M"}${x.toFixed(1)},${y.toFixed(1)}`; pen = true; }); return d; };

  /* ---------- Exports by commodity group ---------- */
  const GROUP_COLORS = { diamonds: "#0b2341", copper: "#b8692e", machinery: "#0063a6", salt_soda_ash: "#7a8ca3", meat: "#a33b3b",
    live_cattle: "#2f7d4a", rest: "#c9d1db" };

  function products(p) {
    const svg = $("ex-chart"), keys = Object.keys(GROUP_COLORS).filter((k) => p.groups[k]), n = p.years.length;
    $("ex-legend").replaceChildren(...keys.map((k) => { const s = document.createElement("span");
      s.innerHTML = `<span class="swatch" style="background:${GROUP_COLORS[k]}"></span>`; s.append(p.names[k]); return s; }));
    const y = yAxis(svg, 0, Math.max(...p.total) / 1000, (t) => `${t}`);
    const bw = PW / n, x = (i) => M.left + bw * i, gap = bw * 0.18;
    p.years.forEach((yr, i) => {
      let base = 0;
      keys.forEach((k) => {
        const v = Math.max(0, p.groups[k][i]) / 1000;
        el("rect", { x: x(i) + gap, width: bw - 2 * gap, y: y(base + v), height: y(base) - y(base + v), fill: GROUP_COLORS[k],
          opacity: p.months_in_year[i] < 12 ? 0.45 : 1 }, svg);
        base += v;
      });
      if (i % 2 === 0 || i === n - 1) el("text", { x: x(i) + bw / 2, y: H - M.bottom + 26, class: "tick" }, svg, p.months_in_year[i] < 12 ? `${yr}*` : yr);
    });
    function show(i) {
      const k = p.months_in_year[i], last = i === n - 1;
      const part = k === 12 ? "" : last ? ` (${MONTHS[0]}–${MONTHS[k - 1]})` : ` (${k} checked months)`;
      $("ex-year").textContent = `Exports, ${p.years[i]}${part}`;
      $("ex-total").textContent = bn(p.total[i]);
      $("ex-diamonds").textContent = bn(p.groups.diamonds[i]);
      $("ex-copper").textContent = bn(p.groups.copper[i]);
      $("ex-diamonds-l").textContent = `Diamonds, ${pct(100 * p.groups.diamonds[i] / p.total[i])}`;
      $("ex-copper-l").textContent = `Copper, ${pct(100 * p.groups.copper[i] / p.total[i])}`;
    }
    hoverIndex(svg, n, (i) => x(i) + bw / 2, show, () => show(n - 1));
    show(n - 1);

    const pr = p.partners;
    if (pr && pr.top.length) {
      const max = pr.top[0].value;
      $("ex-partners").replaceChildren(...pr.top.map((d) => {
        const li = document.createElement("li");
        li.innerHTML = `<span></span><span class="bar" style="width:${(100 * d.value / max).toFixed(1)}%"></span><span class="v"></span>`;
        li.children[0].textContent = d.name; li.children[2].textContent = pct(d.share);
        return li;
      }));
      $("ex-partners-note").textContent = `Share of exports in the ${pr.months.length} months with a checked destination table, ${longLabel(pr.months[0])} to ${longLabel(pr.months[pr.months.length - 1])}. Diamonds go mostly to trading and cutting centres, so the destination is often not where they are finally sold.`;
    }
  }

  /* ---------- GDP growth ---------- */
  function gdp(g) {
    const svg = $("gdp-chart"), qs = g.quarters, n = qs.length;
    const all = g.gdp_growth.concat(g.non_mining_growth).filter((v) => v !== null);
    const y = yAxis(svg, Math.min(...all), Math.max(...all), (t) => `${t}%`);
    const x = (i) => M.left + (PW * i) / (n - 1);
    qs.forEach((q, i) => { if (q.endsWith("Q1") && +q.slice(0, 4) % 2 === 0) el("text", { x: x(i), y: H - M.bottom + 26, class: "tick" }, svg, q.slice(0, 4)); });
    el("path", { class: "nm-line", d: path(g.non_mining_growth.map((v, i) => [x(i), v === null ? null : y(v)])) }, svg);
    el("path", { class: "series-line", d: path(g.gdp_growth.map((v, i) => [x(i), v === null ? null : y(v)])) }, svg);
    const dot = el("circle", { r: 4, class: "hover-dot", style: "display:none" }, svg);
    function show(i) {
      const v = (a) => (a[i] === null ? "–" : signed(a[i]));
      $("gdp-q").textContent = `Real GDP, ${qLabel(qs[i])}`;
      $("gdp-total").textContent = v(g.gdp_growth); $("gdp-mining").textContent = v(g.mining_growth); $("gdp-nonmining").textContent = v(g.non_mining_growth);
    }
    hoverIndex(svg, n, x, (i) => { show(i); dot.style.display = ""; dot.setAttribute("cx", x(i)); dot.setAttribute("cy", y(g.gdp_growth[i])); },
      () => { show(n - 1); dot.style.display = "none"; });
    show(n - 1);
    const ann = g.annual_growth, yrs = Object.keys(ann).sort(), last = yrs[yrs.length - 1];
    const nmLast = g.non_mining_growth.slice(-4).filter((v) => v !== null);
    $("gdp-finding").textContent = `Real GDP ${ann[last] < 0 ? "shrank" : "grew"} ${Math.abs(ann[last]).toFixed(1)}% in ${last}` +
      (yrs.length > 1 ? ` and ${ann[yrs[yrs.length - 2]] < 0 ? "shrank" : "grew"} ${Math.abs(ann[yrs[yrs.length - 2]]).toFixed(1)}% in ${yrs[yrs.length - 2]}` : "") +
      `. Mining drives the swings: outside mining, growth over the last four quarters averaged ${pct(nmLast.reduce((a, b) => a + b, 0) / nmLast.length)}.`;
  }

  /* ---------- Nowcast back-test and the live nowcast ---------- */
  function nowcast(nc) {
    const svg = $("nc-chart"), rows = nc.backtest, live = nc.live;
    const pts = rows.map((r) => r.quarter).concat(live ? [live.quarter] : []), n = pts.length;
    const vals = rows.flatMap((r) => [r.actual_first, r.nowcast, r.no_change]).concat(live ? [live.likely_low, live.likely_high] : []);
    const y = yAxis(svg, Math.min(...vals), Math.max(...vals), (t) => `${t}%`);
    // Place quarters in time, so quarters with no first print (2022-Q1 and Q2) leave a visible gap.
    const qn = (q) => +q.slice(0, 4) * 4 + +q.slice(-1) - 1, q0 = qn(pts[0]), span = Math.max(1, qn(pts[n - 1]) - q0);
    const x = (i) => M.left + (PW * (qn(pts[i]) - q0)) / span;
    for (let k = q0; k <= q0 + span; k++) if (k % 4 === 0) el("text", { x: M.left + (PW * (k - q0)) / span, y: H - M.bottom + 26, class: "tick" }, svg, `${k / 4}`);
    const line = (key) => { const out = []; rows.forEach((r, i) => { if (i && qn(r.quarter) - qn(rows[i - 1].quarter) > 1) out.push([x(i), null]); out.push([x(i), y(r[key])]); }); return out; };
    el("path", { class: "naive-line", d: path(line("no_change")) }, svg);
    el("path", { class: "series-line", d: path(line("actual_first")) }, svg);
    el("path", { class: "fc-line", d: path(line("nowcast")) }, svg);
    if (live) {
      const i = n - 1;
      el("rect", { x: x(i) - 6, width: 12, y: y(live.likely_high), height: y(live.likely_low) - y(live.likely_high), class: "live-band" }, svg);
      el("circle", { cx: x(i), cy: y(live.nowcast), r: 5, class: "dot-last" }, svg);
      el("text", { x: x(i) - 10, y: y(live.likely_high) - 8, class: "end-label", "text-anchor": "end" }, svg, `${qLabel(live.quarter)}: ${pct(live.nowcast)}`);
    }
    const s = nc.all_quarters, calm = nc.excluding_covid;
    if (live) {
      $("nc-live-l").textContent = `Nowcast, ${qLabel(live.quarter)}`;
      $("nc-live").textContent = signed(live.nowcast);
    } else {
      // GDP has caught up with the digests: show the last nowcast next to what was then published.
      const r = rows[n - 1];
      $("nc-live-l").textContent = `Last nowcast, ${qLabel(r.quarter)} (official: ${signed(r.actual_first)})`;
      $("nc-live").textContent = signed(r.nowcast);
    }
    $("nc-cap-live").textContent = live ? "The last point is the live nowcast, with the range 80% of past errors fell within."
      : "There is no live nowcast until the trade digest for the next quarter's last month comes out.";
    $("nc-mae").textContent = `${s.mae_nowcast.toFixed(1)} pts`;
    $("nc-naive").textContent = `${s.mae_no_change.toFixed(1)} pts`;
    const sure = s.gain_ci[0] > 0, worse = s.gain_ci[1] < 0;
    let text = `Over ${s.quarters} test quarters (${qLabel(s.from)} to ${qLabel(s.to)}) the nowcast was closer than "no change" ${s.nowcast_closer} times. `;
    text += sure ? `Its average error was ${s.gain.toFixed(1)} points smaller, and the 95% interval stays above zero.`
      : worse ? `It did worse on average, so it isn't worth using yet.`
      : `On average it was ${Math.abs(s.gain).toFixed(1)} points ${s.gain >= 0 ? "better" : "worse"}, but the 95% interval includes zero, so the test can't tell them apart.`;
    if (calm && calm.quarters && calm.excluded && calm.excluded.length) {
      text += ` Leaving out the lockdown quarters (${calm.excluded.map(qLabel).join(", ")}), the errors are ${calm.mae_nowcast.toFixed(1)} and ${calm.mae_no_change.toFixed(1)} points.`;
    }
    if (live) text += ` For ${qLabel(live.quarter)}, not yet published, it estimates ${signed(live.nowcast)} (likely ${live.likely_low.toFixed(1).replace("-", "−")} to ${live.likely_high.toFixed(1)}%), against ${signed(live.last_published_growth)} in ${qLabel(live.last_published_quarter)}.`;
    $("nc-finding").textContent = text;
  }

  /* ---------- Revisions ---------- */
  const RV = [["trade.total_exports", "Total exports", "#0b2341", ""], ["trade.imports_cif", "Imports", "#0063a6", ""],
    ["trade.non_diamond_exports", "Non-diamond exports", "#c47f17", ""], ["cpi.all_items", "Inflation rate (within 1 point)", "#2f7d4a", "4 3"]];

  function revisions(rv) {
    const svg = $("rv-chart"), have = RV.filter(([k]) => rv.series[k]);
    const n = rv.series[have[0][0]].within_1.length;
    $("rv-legend").replaceChildren(...have.map(([, name, c, dash]) => { const s = document.createElement("span");
      s.innerHTML = `<span class="legend-key" style="border-top:2.5px ${dash ? "dashed" : "solid"} ${c}"></span>`; s.append(name); return s; }));
    const y = yAxis(svg, 0, 100, (t) => `${t}%`);
    const x = (i) => M.left + (PW * i) / (n - 1);
    for (let a = 0; a < n; a += 6) el("text", { x: x(a), y: H - M.bottom + 26, class: "tick" }, svg, `${a}`);
    el("text", { x: M.left + PW / 2, y: H - 8, class: "tick" }, svg, "months after first print");
    have.forEach(([k, , c, dash]) => el("path", { d: path(rv.series[k].within_1.map((v, i) => [x(i), y(v)])), fill: "none", stroke: c,
      "stroke-width": 2.5, "stroke-dasharray": dash }, svg));
    const get = (k, i) => (rv.series[k] ? pct(rv.series[k].within_1[i]) : "–");
    function show(i) {
      $("rv-age").textContent = i === 0 ? "Total exports, at first print" : `Total exports, ${i} month${i === 1 ? "" : "s"} later`;
      $("rv-exp").textContent = get("trade.total_exports", i); $("rv-imp").textContent = get("trade.imports_cif", i); $("rv-nd").textContent = get("trade.non_diamond_exports", i);
    }
    hoverIndex(svg, n, x, show, () => show(0));
    show(0);
  }

  /* ---------- Errata ---------- */
  function errata(e) {
    const body = $("er-rows");
    const fmt = (v) => (v === "" || v === null ? "" : Number.isNaN(+v) ? v : (+v).toLocaleString("en-GB", { maximumFractionDigits: 3 }));
    function render(series) {
      const rows = e.rows.filter((r) => series === "all" || r.series === series);
      body.replaceChildren(...rows.map((r) => {
        const tr = document.createElement("tr");
        const cells = [[`${r.series} ${r.first_release}`, +r.releases > 1 ? `and ${+r.releases - 1} later` : ""], [r.table], [r.period], [r.what],
          [fmt(r.printed)], [fmt(r.should_be)], [r.evidence]];
        cells.forEach(([main, sub], k) => {
          const td = document.createElement("td");
          if (k === 4 || k === 5) td.className = "num";
          td.textContent = main;
          if (sub) { const s = document.createElement("small"); s.textContent = sub; td.appendChild(s); }
          tr.appendChild(td);
        });
        return tr;
      }));
    }
    const opts = [{ value: "all", label: `All (${e.count})` }].concat(Object.entries(e.by_series).map(([k, v]) => ({ value: k, label: `${k} (${v})` })));
    segmented($("er-series"), opts, "all", render);
  }

  function downloads(list) {
    const ul = $("downloads");
    if (!ul) return;
    const about = {
      "cpi_all_vintages.csv": "CPI: every value as each release printed it",
      "trade_all_vintages.csv": "Trade: every value as each digest printed it",
      "trade_exports_by_group.csv": "Exports by commodity group, by month",
      "trade_exports_by_partner.csv": "Exports by destination, by month",
      "gdp_quarterly.csv": "Real GDP, agriculture and mining, latest estimates",
      "gdp_all_vintages.csv": "GDP: every value as each release printed it",
      "revisions_by_month.csv": "First print against latest value, every month",
      "agency_errata.csv": "Errors found in the agency's tables",
    };
    ul.replaceChildren(...list.map((d) => {
      const li = document.createElement("li"), a = document.createElement("a");
      a.href = d.file; a.setAttribute("download", ""); a.textContent = about[d.file] || d.file;
      const s = document.createElement("small"); s.textContent = ` ${d.file}, ${d.kb >= 1024 ? `${(d.kb / 1024).toFixed(1)} MB` : `${d.kb} KB`}`;
      li.append(a, s);
      return li;
    }));
  }

  function fill(data) {
    const ctx = { x: data.products && { f: data.products.figures }, g: data.gdp && { p: data.gdp.pipeline, c: data.gdp.checks },
      n: data.nowcast, r: data.revisions && data.revisions.summary, e: data.errata };
    document.querySelectorAll("[data-fig]").forEach((node) => {
      const parts = node.dataset.fig.split("."), root = ctx[parts[0]];
      if (!(parts[0] in ctx) || !root) return;
      // Keys can contain dots ("trade.total_exports"), so try the longest key first at each level.
      let v = root, rest = parts.slice(1);
      while (rest.length && v != null) {
        let k = rest.length;
        while (k > 0 && !(rest.slice(0, k).join(".") in Object(v))) k--;
        if (!k) { v = null; break; }
        v = v[rest.slice(0, k).join(".")]; rest = rest.slice(k);
      }
      if (v == null) return;
      const f = node.dataset.fmt;
      node.textContent = f === "pct" ? pct(v) : f === "share" ? pct(100 * v) : f === "month" ? longLabel(v)
        : typeof v === "string" && /^\d{4}-Q\d$/.test(v) ? qLabel(v) : typeof v === "number" ? num(v) : v;
    });
  }

  fetch("data.json").then((r) => r.json()).then((data) => {
    fill(data);
    const hide = (id) => { const s = $(id); if (s) s.hidden = true; };
    data.products ? products(data.products) : hide("exports");
    data.gdp ? gdp(data.gdp) : hide("gdp");
    if (data.nowcast && data.nowcast.backtest && data.nowcast.backtest.length) nowcast(data.nowcast);
    data.revisions ? revisions(data.revisions) : hide("revisions");
    data.errata ? errata(data.errata) : hide("errata");
    downloads(data.downloads || []);
  });
})();
