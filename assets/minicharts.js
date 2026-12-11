/* Small hand-drawn SVG chart helpers shared by the project pages added in December 2026
   (fleet dashboard, loan book, route optimiser, unemployment, Botswana–South Africa corridor).
   Same visual language as the Open Stats charts: navy and blue marks, light gridlines, hover readouts.
   No libraries, so the pages stay fast and work offline once loaded. */
(function (global) {
  "use strict";

  const NS = "http://www.w3.org/2000/svg";

  function el(tag, attrs, parent, text) {
    const n = document.createElementNS(NS, tag);
    for (const k in attrs) n.setAttribute(k, attrs[k]);
    if (text !== undefined) n.textContent = text;
    if (parent) parent.appendChild(n);
    return n;
  }

  /** Accessible segmented control (radio group) with arrow-key support. */
  function segmented(container, options, initial, onChange) {
    let current = initial;
    container.replaceChildren();
    const buttons = options.map((o) => {
      const b = document.createElement("button");
      b.type = "button"; b.setAttribute("role", "radio"); b.textContent = o.label;
      b.addEventListener("click", () => set(o.value));
      b.addEventListener("keydown", (e) => {
        if (!["ArrowRight", "ArrowLeft", "ArrowDown", "ArrowUp"].includes(e.key)) return;
        e.preventDefault();
        const i = options.findIndex((x) => x.value === current);
        const step = e.key === "ArrowRight" || e.key === "ArrowDown" ? 1 : -1;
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
    return { set };
  }

  /** A round step giving about five gridlines between lo and hi. */
  function niceStep(span) {
    const raw = span / 5, mag = Math.pow(10, Math.floor(Math.log10(raw || 1)));
    for (const m of [1, 2, 2.5, 5, 10]) if (raw <= m * mag) return m * mag;
    return 10 * mag;
  }

  function yScale(lo, hi, top, height) {
    const step = niceStep(hi - lo);
    const a = Math.floor(lo / step) * step, b = Math.ceil(hi / step) * step;
    return { a, b, step, y: (v) => top + height * (1 - (v - a) / (b - a || 1)) };
  }

  function gridlines(svg, s, M, W, fmt) {
    const g = el("g", { class: "axis" }, svg);
    for (let v = s.a; v <= s.b + s.step / 1000; v += s.step) {
      el("line", { x1: M.left, x2: W - M.right, y1: s.y(v), y2: s.y(v), class: Math.abs(v) < 1e-9 ? "zero" : "grid" }, g);
      el("text", { x: M.left - 8, y: s.y(v) + 4, "text-anchor": "end" }, g, fmt(v));
    }
  }

  /**
   * Vertical bars, one per row. rows: [{label, value, cls?}]. opts: {fmt, ref (number, drawn as a dashed line),
   * refLabel, onHover(row, i), tickEvery}. Bars can be negative.
   */
  function bars(svg, rows, opts) {
    const W = 560, H = 330, M = { top: 18, right: 16, bottom: 52, left: 52 };
    const PW = W - M.left - M.right, PH = H - M.top - M.bottom;
    svg.replaceChildren();
    const vals = rows.map((r) => r.value).concat(opts.ref != null ? [opts.ref] : []);
    const s = yScale(Math.min(0, ...vals), Math.max(0, ...vals), M.top, PH);
    gridlines(svg, s, M, W, opts.axisFmt || opts.fmt);
    const bw = PW / rows.length, gap = Math.min(bw * 0.2, 6);
    const every = opts.tickEvery || Math.ceil(rows.length / 12);
    const groups = rows.map((r, i) => {
      const g = el("g", { class: "bar-group" }, svg);
      const y0 = s.y(0), y1 = s.y(r.value);
      el("rect", { x: M.left + i * bw + gap / 2, width: Math.max(bw - gap, 1), y: Math.min(y0, y1), height: Math.abs(y0 - y1), class: r.cls || "bar-main" }, g);
      if (i % every === 0) el("text", { x: M.left + i * bw + bw / 2, y: H - M.bottom + 18, class: "tick" }, g, r.label);
      el("rect", { x: M.left + i * bw, width: bw, y: M.top, height: PH, class: "hit" }, g);
      g.addEventListener("pointerenter", () => activate(i));
      return g;
    });
    if (opts.ref != null) {
      el("line", { x1: M.left, x2: W - M.right, y1: s.y(opts.ref), y2: s.y(opts.ref), class: "ref-line" }, svg);
      if (opts.refLabel) el("text", { x: W - M.right, y: s.y(opts.ref) - 6, "text-anchor": "end", class: "end-label" }, svg, opts.refLabel);
    }
    if (opts.xTitle) el("text", { x: M.left + PW / 2, y: H - 8, class: "axis-title" }, svg, opts.xTitle);
    function activate(i) {
      groups.forEach((g, k) => g.classList.toggle("active", k === i));
      if (opts.onHover) opts.onHover(rows[i], i);
    }
    svg.onpointerleave = () => { groups.forEach((g) => g.classList.remove("active")); if (opts.onLeave) opts.onLeave(); };
    return { activate };
  }

  /**
   * Lines over shared x labels. series: [{name, cls, values: [number|null]}]. opts: {labels, fmt, onHover(i), tickEvery,
   * band: {lo:[], hi:[]} drawn behind the first series}.
   */
  function lines(svg, series, opts) {
    const W = 560, H = 330, M = { top: 18, right: 16, bottom: 52, left: 52 };
    const PW = W - M.left - M.right, PH = H - M.top - M.bottom;
    svg.replaceChildren();
    const n = opts.labels.length;
    const all = series.flatMap((s) => s.values).filter((v) => v != null);
    if (opts.band) all.push(...opts.band.lo, ...opts.band.hi);
    const lo = opts.min != null ? opts.min : Math.min(...all), hi = opts.max != null ? opts.max : Math.max(...all);
    const s = yScale(lo, hi, M.top, PH);
    gridlines(svg, s, M, W, opts.axisFmt || opts.fmt);
    const x = (i) => M.left + (n === 1 ? PW / 2 : (PW * i) / (n - 1));
    const every = opts.tickEvery || Math.ceil(n / 8);
    opts.labels.forEach((l, i) => {
      if (i % every === 0 || i === n - 1) el("text", { x: x(i), y: H - M.bottom + 18, class: "tick", ...(i === n - 1 && n > 1 ? { "text-anchor": "end" } : {}) }, svg, l);
    });
    if (opts.band) {
      const top = opts.band.hi.map((v, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${s.y(v).toFixed(1)}`).join("");
      const bot = opts.band.lo.map((v, i) => [i, v]).reverse().map(([i, v]) => `L${x(i).toFixed(1)},${s.y(v).toFixed(1)}`).join("");
      el("path", { d: `${top}${bot}Z`, class: "ci-band" }, svg);
    }
    series.forEach((ser) => {
      let d = "", pen = false;
      ser.values.forEach((v, i) => {
        if (v == null) { pen = false; return; }
        d += `${pen ? "L" : "M"}${x(i).toFixed(1)},${s.y(v).toFixed(1)}`; pen = true;
      });
      el("path", { d, class: ser.cls || "est-line" }, svg);
    });
    const hover = el("line", { y1: M.top, y2: H - M.bottom, class: "hover-line", style: "display:none" }, svg);
    const dots = series.map(() => el("circle", { r: 4, class: "hover-dot", style: "display:none" }, svg));
    function show(i) {
      hover.style.display = ""; hover.setAttribute("x1", x(i)); hover.setAttribute("x2", x(i));
      series.forEach((ser, k) => {
        const v = ser.values[i];
        if (v == null) { dots[k].style.display = "none"; return; }
        dots[k].style.display = ""; dots[k].setAttribute("cx", x(i)); dots[k].setAttribute("cy", s.y(v));
      });
      if (opts.onHover) opts.onHover(i);
    }
    svg.onpointermove = (e) => {
      const r = svg.getBoundingClientRect(), px = ((e.clientX - r.left) / r.width) * W;
      show(Math.max(0, Math.min(n - 1, Math.round(((px - M.left) / PW) * (n - 1)))));
    };
    svg.onpointerleave = () => {
      hover.style.display = "none"; dots.forEach((d) => (d.style.display = "none"));
      if (opts.onLeave) opts.onLeave();
    };
    return { show };
  }

  /** Fill every [data-fig="a.b.c"] element from an object, with optional data-fmt (pct, pct0, int, pula, usdbn). */
  function fillFigures(root, obj) {
    const f = {
      pct: (v) => `${v.toFixed(1)}%`, pct0: (v) => `${Math.round(v)}%`, int: (v) => Math.round(v).toLocaleString("en-GB"),
      pula: (v) => `P${Math.round(v).toLocaleString("en-GB")}`, usdbn: (v) => `US$${(v / 1e9).toFixed(2)} bn`,
      dec1: (v) => v.toFixed(1), dec2: (v) => v.toFixed(2),
      mt: (v) => (v >= 1e6 ? `${(v / 1e6).toFixed(1)} million` : Math.round(v).toLocaleString("en-GB")), bn: (v) => (v / 1000).toFixed(1),
    };
    root.querySelectorAll("[data-fig]").forEach((n) => {
      const v = n.dataset.fig.split(".").reduce((o, k) => (o == null ? o : o[k]), obj);
      if (v == null) return;
      const isYear = Number.isInteger(v) && v >= 1900 && v <= 2100;
      n.textContent = n.dataset.fmt && typeof v === "number" ? f[n.dataset.fmt](v) : isYear ? String(v) : typeof v === "number" ? v.toLocaleString("en-GB") : v;
    });
  }

  global.MiniCharts = { el, segmented, bars, lines, fillFigures };
})(window);
