/* Botswana Open Stats page: the trade section. Same hand-drawn SVG style as cpi.js. Data: the "trade" part
   of data.json, written by build_data.py from the pipeline's trade series and its check report. */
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
  const bn = (millions) => `P${(millions / 1000).toFixed(1)} bn`;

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

  /** A round axis step giving about five gridlines up to hi (billion pula). */
  function niceStep(hi) {
    return [1, 2, 2.5, 5, 10, 20, 25, 50].find((s) => hi / s <= 6) || 100;
  }

  /* Periods for each view: label, exports split, imports, balance, and whether the period is incomplete. */
  function periods(t, view, real) {
    if (view === "year") {
      const y = real && t.real ? { ...t.yearly, ...t.real } : t.yearly;
      return y.years.map((yr, i) => {
        const partial = y.months_in_year[i] < 12;
        return {
          tick: yr, partial,
          name: partial ? `${MONTHS[0]}–${MONTHS[y.months_in_year[i] - 1]} ${yr}` : yr,
          diamond: y.diamond_exports[i], other: y.non_diamond_exports[i], exports: y.total_exports[i],
          imports: y.imports_cif[i], balance: y.trade_balance[i],
        };
      });
    }
    const m = t.monthly, f = (i) => (real && t.real && t.real.factor[i] ? t.real.factor[i] : 1);
    return t.months.map((ym, i) => ({
      tick: ym.endsWith("-01") && +ym.slice(0, 4) % 2 === 0 ? ym.slice(0, 4) : null, partial: false, name: label(ym), ym,
      diamond: m.diamond_exports[i] * f(i), other: m.non_diamond_exports[i] * f(i), exports: m.total_exports[i] * f(i),
      imports: m.imports_cif[i] * f(i), balance: m.trade_balance[i] * f(i),
    }));
  }

  function chart(t) {
    const W = 560, H = 330, M = { top: 18, right: 16, bottom: 52, left: 40 };
    const PW = W - M.left - M.right, PH = H - M.top - M.bottom, svg = $("tr-chart");
    let rows = [], view = "year", real = false, x, bw, y;

    function draw(v) {
      view = v;
      rows = periods(t, v, real);
      $("tr-unit").textContent = real && t.real ? `Billion pula at ${longLabel(t.real.prices_of)} prices (adjusted with the consumer price index).`
        : "Billion pula, as published.";
      svg.replaceChildren();
      const n = rows.length;
      const hi = Math.max(...rows.map((r) => Math.max(r.exports, r.imports))) / 1000;
      const step = niceStep(hi), top = Math.ceil(hi / step) * step;
      bw = PW / n;
      x = (i) => M.left + bw * i;
      y = (b) => M.top + PH * (1 - b / top);
      const grid = el("g", { class: "axis" }, svg);
      for (let s = 0; s <= top + 1e-9; s += step) {
        el("line", { x1: M.left, x2: W - M.right, y1: y(s), y2: y(s), class: s === 0 ? "zero" : "grid" }, grid);
        el("text", { x: M.left - 8, y: y(s) + 4, "text-anchor": "end" }, grid, `${s}`);
      }
      rows.forEach((r, i) => {
        if (r.tick && (v === "month" || i % 2 === 0)) el("text", { x: x(i) + bw / 2, y: H - M.bottom + 26, class: "tick" }, svg, r.tick);
        const gap = v === "year" ? bw * 0.18 : 0.4, w = Math.max(bw - 2 * gap, 0.5), cls = r.partial ? " bar-partial" : "";
        const d = r.diamond / 1000, o = r.other / 1000;
        el("rect", { x: x(i) + gap, width: w, y: y(d), height: y(0) - y(d), class: `bar-tr-diamond${cls}` }, svg);
        el("rect", { x: x(i) + gap, width: w, y: y(d + o), height: y(d) - y(d + o), class: `bar-tr-other${cls}` }, svg);
      });
      // Imports: a line through complete periods; a partial year gets its own dot, not joined to the line.
      const full = rows.map((r, i) => [r, i]).filter(([r]) => !r.partial);
      el("path", { class: "imp-line", d: full.map(([r, i], k) => `${k ? "L" : "M"}${(x(i) + bw / 2).toFixed(1)},${y(r.imports / 1000).toFixed(1)}`).join("") }, svg);
      if (v === "year") rows.forEach((r, i) => el("circle", { cx: x(i) + bw / 2, cy: y(r.imports / 1000), r: 3.5, class: "imp-dot" + (r.partial ? " bar-partial" : "") }, svg));
      hover = el("line", { y1: M.top, y2: H - M.bottom, class: "hover-line", style: "display:none" }, svg);
      show(n - 1);
    }
    let hover;

    function show(i) {
      const r = rows[i], money = (val) => (view === "year" ? bn(val) : `P${num(Math.round(val))} m`);
      $("tr-period").textContent = `Exports, ${r.name}`;
      $("tr-exports").textContent = money(r.exports);
      $("tr-imports").textContent = money(r.imports);
      $("tr-balance-l").textContent = r.balance < 0 ? "Deficit" : "Surplus";
      $("tr-balance").textContent = money(Math.abs(r.balance));
      const share = (100 * r.diamond) / r.exports;
      let text = `${r.name}: diamonds were ${pct(share)} of exports. ` +
        (r.balance < 0 ? `Imports exceeded exports by ${money(-r.balance)}.` : `Exports exceeded imports by ${money(r.balance)}.`);
      if (r.partial) text += " The year isn't complete yet.";
      if (view === "month" && i >= rows.length - 24) text += " Recent months are still being revised.";
      $("tr-finding").textContent = text;
    }

    svg.addEventListener("pointermove", (e) => {
      if (!rows.length) return;
      const rect = svg.getBoundingClientRect(), px = ((e.clientX - rect.left) / rect.width) * W;
      const i = Math.max(0, Math.min(rows.length - 1, Math.floor((px - M.left) / bw)));
      hover.style.display = ""; hover.setAttribute("x1", x(i) + bw / 2); hover.setAttribute("x2", x(i) + bw / 2);
      show(i);
    });
    svg.addEventListener("pointerleave", () => { if (hover) hover.style.display = "none"; show(rows.length - 1); });

    segmented($("tr-view"), [{ value: "year", label: "By year" }, { value: "month", label: "By month" }], "year", draw);
    if (t.real) {
      segmented($("tr-prices"), [{ value: "nominal", label: "As published" }, { value: "real", label: "Today's prices" }], "nominal",
        (v) => { real = v === "real"; draw(view); });
    } else {
      $("tr-prices").closest(".control").hidden = true;
    }
  }

  /* Figures quoted in the text (data-fig="t.f.…", "t.c.…", "t.p.…"), filled from data.json. */
  function fill(t) {
    document.querySelectorAll('[data-fig^="t."]').forEach((n) => {
      const v = n.dataset.fig.split(".").slice(1).reduce((o, key) => (o == null ? o : o[key]), { f: t.figures, c: t.checks, p: t.pipeline });
      if (v == null) return;
      n.textContent = n.dataset.fmt === "pct" ? pct(v) : n.dataset.fmt === "month" ? longLabel(v) : typeof v === "number" ? num(v) : v;
    });
    const list = $("trade-caught");
    if (list) list.replaceChildren(...t.caught.map((text) => { const li = document.createElement("li"); li.textContent = text; return li; }));
  }

  fetch("data.json").then((r) => r.json()).then((data) => {
    const t = data.trade;
    if (!t) { const s = $("trade"); if (s) s.hidden = true; return; }
    fill(t); chart(t);
  }).catch(() => { const f = $("tr-finding"); if (f) f.textContent = "The chart data could not be loaded."; });
})();
