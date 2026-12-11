/* Botswana unemployment page. Data: data.json, written by build_data.py from the World Bank snapshot. */
(function () {
  "use strict";
  const C = window.MiniCharts, $ = (id) => document.getElementById(id);
  const pct = (v) => `${v.toFixed(1)}%`;

  const VIEWS = [
    { value: "all", label: "All four", all: true,
      explain: "All four groups together: young people (15–24), women, the whole labour force and men.",
      finding: (f) => `In ${f.latest_year}: young people ${pct(f.youth_latest)}, women ${pct(f.female_latest)}, everyone ${pct(f.total_latest)}, men ${pct(f.male_latest)}. The order has been the same every year since 2005.` },
    { value: "youth", label: "Young people vs all", a: ["youth", "Ages 15–24", "s-amber", "amber"], b: ["total", "Whole labour force", "s-navy", ""],
      explain: "The share of people in the labour force (working or looking for work) who have no job. Young people here are 15 to 24, the international definition.",
      finding: (f) => `Youth unemployment was ${pct(f.youth_2019)} in 2019 and ${pct(f.youth_latest)} in ${f.latest_year}: up ${f.youth_change_since_2019} points, against ${f.total_change_since_2019} for the whole labour force. Most of the rise came in 2020.` },
    { value: "sex", label: "Women vs men", a: ["female", "Women", "s-amber", "amber"], b: ["male", "Men", "s-navy", ""],
      explain: "Unemployment among women and men in the labour force. The gap has been there every year since 2005.",
      finding: (f) => `In ${f.latest_year}, ${pct(f.female_latest)} of women in the labour force were unemployed, against ${pct(f.male_latest)} of men: a gap of ${f.gender_gap_latest} points.` },
  ];

  function trend(d) {
    const s = d.series, labels = s.years.map(String);
    C.segmented($("tr-view"), VIEWS, "youth", (v) => {
      const view = VIEWS.find((x) => x.value === v);
      if (view.all) {
        $("tr-explain").textContent = view.explain; $("tr-finding").textContent = view.finding(d.figures);
        $("tr-cap").innerHTML = '<span class="lk amber"></span>Ages 15–24 <span class="lk green" style="margin-left:12px"></span>Women <span class="lk" style="margin-left:12px"></span>Everyone <span class="lk blue" style="margin-left:12px"></span>Men. Per cent of the labour force, ILO modelled estimates.';
        const showAll = (i) => {
          $("tr-a-l").textContent = `Ages 15–24, ${s.years[i]}`; $("tr-a").textContent = pct(s.youth[i]);
          $("tr-b-l").textContent = "Everyone"; $("tr-b").textContent = pct(s.total[i]);
          $("tr-gap-l").textContent = "Women minus men"; $("tr-gap").textContent = `${(s.female[i] - s.male[i]).toFixed(1)} pts`;
        };
        C.lines($("tr-chart"), [{ cls: "s-blue", values: s.male }, { cls: "s-navy", values: s.total }, { cls: "s-green", values: s.female }, { cls: "s-amber", values: s.youth }],
          { labels, min: 0, fmt: (x) => `${x}%`, tickEvery: 4, onHover: showAll, onLeave: () => showAll(s.years.length - 1) });
        showAll(s.years.length - 1);
        return;
      }
      const [ka, na, ca, lka] = view.a, [kb, nb, cb, lkb] = view.b;
      $("tr-explain").textContent = view.explain;
      $("tr-finding").textContent = view.finding(d.figures);
      $("tr-cap").innerHTML = `<span class="lk ${lka}"></span>${na} <span class="lk ${lkb}" style="margin-left:12px"></span>${nb}. Per cent of the labour force, ILO modelled estimates. Hover or tap for values.`;
      const show = (i) => {
        $("tr-a-l").textContent = `${na}, ${s.years[i]}`; $("tr-a").textContent = pct(s[ka][i]);
        $("tr-b-l").textContent = nb; $("tr-b").textContent = pct(s[kb][i]);
        $("tr-gap-l").textContent = "Gap"; $("tr-gap").textContent = `${(s[ka][i] - s[kb][i]).toFixed(1)} pts`;
      };
      C.lines($("tr-chart"), [{ cls: cb, values: s[kb] }, { cls: ca, values: s[ka] }],
        { labels, min: 0, fmt: (x) => `${x}%`, tickEvery: 4, onHover: show, onLeave: () => show(s.years.length - 1) });
      show(s.years.length - 1);
    });
  }

  function compare(d) {
    const s = d.series, G = [["youth", "Ages 15–24"], ["female", "Women"], ["total", "Everyone"], ["male", "Men"]];
    const update = () => {
      let a = +$("cy-from").value, b = +$("cy-to").value;
      if (a >= b) { if (document.activeElement === $("cy-from")) b = a + 1; else a = b - 1; $("cy-from").value = a; $("cy-to").value = b; }
      $("cy-from-out").textContent = a; $("cy-to-out").textContent = b;
      const ia = s.years.indexOf(a), ib = s.years.indexOf(b);
      $("cy-rows").replaceChildren(...G.map(([k, name]) => {
        const tr = document.createElement("tr"), ch = s[k][ib] - s[k][ia];
        [name, pct(s[k][ia]), pct(s[k][ib]), `${ch >= 0 ? "+" : ""}${ch.toFixed(1)} pts`].forEach((v, i) => {
          const td = document.createElement(i ? "td" : "th"); if (!i) td.scope = "row"; else td.className = "num"; td.textContent = v; tr.appendChild(td);
        });
        return tr;
      }));
      const ch = (k) => s[k][ib] - s[k][ia];
      const most = G.reduce((m, g) => (Math.abs(ch(g[0])) > Math.abs(ch(m[0])) ? g : m));
      $("cy-finding").textContent = `From ${a} to ${b}, unemployment ${ch("total") >= 0 ? "rose" : "fell"} ${Math.abs(ch("total")).toFixed(1)} points overall. ` +
        `The biggest move was for ${most[1].toLowerCase()}: ${ch(most[0]) >= 0 ? "+" : ""}${ch(most[0]).toFixed(1)} points.`;
    };
    ["cy-from", "cy-to"].forEach((id) => $(id).addEventListener("input", update));
    update();
  }

  function official(d) {
    $("of-rows").replaceChildren(...d.official.map((o) => {
      const tr = document.createElement("tr");
      const th = document.createElement("th"); th.scope = "row"; th.textContent = o.survey; tr.appendChild(th);
      const m = document.createElement("td"); m.textContent = o.measure; tr.appendChild(m);
      const v = document.createElement("td"); v.className = "num"; v.textContent = pct(o.value); tr.appendChild(v);
      const s = document.createElement("td"), a = document.createElement("a");
      a.href = o.source; a.target = "_blank"; a.rel = "noopener"; a.textContent = "Statistics Botswana";
      s.appendChild(a); tr.appendChild(s);
      return tr;
    }));
  }


  /* ---------- Phase two ---------- */
  const sign = (v, dp = 1) => `${v >= 0 ? "+" : "−"}${Math.abs(v).toFixed(dp)}`;
  const tdRow = (cells) => {
    const tr = document.createElement("tr");
    cells.forEach((c, i) => {
      const td = document.createElement(i ? "td" : "th");
      if (!i) td.scope = "row";
      if (typeof c === "object") { td.className = c.cls || ""; if (c.html) td.innerHTML = c.html; else td.textContent = c.text; }
      else td.textContent = c;
      tr.appendChild(td);
    });
    return tr;
  };

  function peers(d) {
    const p = d.phase2.peers, yrs = p.series.years.map(String), last = yrs.length - 1;
    const VIEWS = [{ value: "youth", label: "Young people (15–24)" }, { value: "total", label: "Everyone" }];
    C.segmented($("pc-view"), VIEWS, "youth", (v) => {
      const key = v, ch = v === "youth" ? "youth_change" : "total_change";
      const rows = p.rows.slice().sort((a, b) => b[key] - a[key]);
      const max = Math.max(...rows.map((r) => r[key]));
      $("pc-rows").replaceChildren(...rows.map((r) => {
        const tr = tdRow([r.country,
          { html: `<span class="meter"><span style="width:${(100 * r[key] / max).toFixed(0)}%"></span></span><span class="meter-val">${pct(r[key])}</span>` },
          { cls: "num", text: `${sign(r[ch])} pts` }, { cls: "num", text: `${r.wage_share.toFixed(0)}%` }]);
        if (r.iso === "BWA") tr.style.fontWeight = "700";
        return tr;
      }));
      const bw = p.rows.find((r) => r.iso === "BWA"), rank = rows.findIndex((r) => r.iso === "BWA") + 1;
      const biggest = p.rows.reduce((m, r) => (r[ch] > m[ch] ? r : m));
      $("pc-finding").textContent = (v === "youth"
        ? `Botswana's youth rate is the ${["", "highest", "second highest", "third highest"][rank] || rank + "th"} of the eight (${pct(bw.youth)}), behind South Africa and Eswatini. Its rise since 2019, ${sign(bw.youth_change)} points, is the largest of all eight; the next largest is ${Math.max(...p.rows.filter((r) => r.iso !== "BWA").map((r) => r.youth_change)).toFixed(1)}.`
        : `Botswana's overall rate is ${pct(bw.total)}, ranked ${rank} of 8. ${biggest.country} had the largest rise since 2019 (${sign(biggest.total_change)} points).`) +
        ` Zambia's and Zimbabwe's low rates partly reflect that about seven in ten workers there have no wage job.`;
      const series = Object.keys(d.phase2.countries).filter((k) => k !== "BWA").map((k) => ({ cls: "s-grey", values: p.series[key][k] }))
        .concat([{ cls: "s-navy", values: p.series[key].BWA }]);
      C.lines($("pc-chart"), series, { labels: yrs, min: 0, fmt: (x) => `${x}%`, tickEvery: 4,
        onHover: (i) => {
          const vals = Object.keys(d.phase2.countries).map((k) => [d.phase2.countries[k], p.series[key][k][i]]).sort((a, b) => b[1] - a[1]);
          $("pc-cap").textContent = `${yrs[i]}: ` + vals.map(([n, x]) => `${n} ${x.toFixed(1)}%`).join(", ") + ".";
        },
        onLeave: () => { $("pc-cap").innerHTML = '<span class="lk"></span>Botswana <span class="lk grey" style="margin-left:12px"></span>The other seven. Per cent of the labour force, ILO modelled estimates. Hover or tap for values.'; } });
    });
  }

  function why(d) {
    const dc = d.phase2.decomposition, s = dc.series, yrs = d.phase2.peers.series.years.map(String);
    const VIEWS = [{ value: "youth", label: "Young people (15–24)" }, { value: "total", label: "Everyone (15+)" }];
    C.segmented($("wy-view"), VIEWS, "youth", (v) => {
      const g = dc[v], rise = g.last - g.base;
      $("wy-rise-l").textContent = `Rise, ${dc.base} to ${dc.last}`;
      $("wy-rise").textContent = `${sign(rise)} pts`;
      $("wy-part").textContent = `${sign(g.from_participation)} pts`;
      $("wy-jobs").textContent = `${sign(g.from_jobs)} pts`;
      $("wy-finding").textContent = v === "youth"
        ? `The share of 15 to 24 year-olds working or looking for work rose from ${g.participation[0]}% to ${g.participation[1]}%, while the share with a job slipped from ${g.employment_ratio[0]}% to ${g.employment_ratio[1]}%. Had no extra young people come looking, youth unemployment would have been ${g.if_participation_unchanged.toFixed(1)}% instead of ${g.last.toFixed(1)}%: about ${Math.round(100 * g.from_participation / rise)}% of the rise is more people looking.`
        : `The share of adults with a job actually rose, from ${g.employment_ratio[0].toFixed(1)}% to ${g.employment_ratio[1].toFixed(1)}%. But the share working or looking rose faster, from ${g.participation[0]}% to ${g.participation[1]}%. Had participation stayed at its ${dc.base} level, unemployment would have fallen to ${g.if_participation_unchanged.toFixed(1)}% instead of rising to ${g.last.toFixed(1)}%.`;
      const lf = v === "youth" ? s.youth_participation : s.participation, ep = v === "youth" ? s.youth_employment_ratio : s.employment_ratio;
      C.lines($("wy-chart"), [{ cls: "s-amber", values: lf }, { cls: "s-navy", values: ep }],
        { labels: yrs, min: 0, fmt: (x) => `${x}%`, tickEvery: 4,
          onHover: (i) => { $("wy-cap").textContent = `${yrs[i]}: ${lf[i].toFixed(1)}% working or looking, ${ep[i].toFixed(1)}% with a job, so ${(100 * (1 - ep[i] / lf[i])).toFixed(1)}% of those looking had no job.`; },
          onLeave: () => { $("wy-cap").innerHTML = '<span class="lk amber"></span>Working or looking for work <span class="lk" style="margin-left:12px"></span>With a job. Per cent of the group\'s population.'; } });
    });
  }

  function growth(d) {
    const o = d.phase2.okun, pts = o.botswana.points, svg = $("gr-chart");
    const fmt = (v) => `${sign(v, 2)} pts`;
    $("gr-bw").textContent = fmt(o.botswana.slope);
    $("gr-ci").textContent = `${o.botswana.ci[0].toFixed(2)} to ${o.botswana.ci[1].toFixed(2)}`;
    $("gr-panel").textContent = fmt(o.panel.slope);
    const base = `In Botswana, each extra 1% of growth goes with a change in unemployment of ${fmt(o.botswana.slope)}, and the 95% range includes zero: growth explains ${Math.round(100 * o.botswana.r2)}% of the year-to-year changes. Across all eight countries the usual pattern does appear, but weakly (${fmt(o.panel.slope)} per 1% of growth). A likely reason: Botswana's growth swings with diamond sales, and mining employs few people.`;
    $("gr-finding").textContent = base;
    // Scatter, drawn here: x = growth, y = change in unemployment.
    const W = 560, H = 330, M = { top: 18, right: 16, bottom: 44, left: 52 };
    const NS = "http://www.w3.org/2000/svg", mk = (tag, a, txt) => { const n = document.createElementNS(NS, tag); for (const k in a) n.setAttribute(k, a[k]); if (txt != null) n.textContent = txt; svg.appendChild(n); return n; };
    svg.replaceChildren();
    const x0 = -16, x1 = 14, y0 = -3, y1 = 4;
    const X = (v) => M.left + (v - x0) / (x1 - x0) * (W - M.left - M.right), Y = (v) => M.top + (y1 - v) / (y1 - y0) * (H - M.top - M.bottom);
    const gl = (v) => ({ stroke: v === 0 ? "#8b96a5" : "#e6eaef", "stroke-width": v === 0 ? 1.2 : 1 }), lab = { fill: "#5a6472", "font-size": 12 };
    for (let v = y0; v <= y1; v++) { mk("line", { x1: M.left, x2: W - M.right, y1: Y(v), y2: Y(v), ...gl(v) }); mk("text", { x: M.left - 8, y: Y(v) + 4, "text-anchor": "end", ...lab }, `${v > 0 ? "+" : ""}${v}`); }
    for (let v = -15; v <= 10; v += 5) { mk("line", { x1: X(v), x2: X(v), y1: M.top, y2: H - M.bottom, ...gl(v) }); mk("text", { x: X(v), y: H - M.bottom + 18, "text-anchor": "middle", ...lab }, `${v}%`); }
    mk("text", { x: (M.left + W - M.right) / 2, y: H - 6, "text-anchor": "middle", class: "axis-title" }, "GDP growth");
    const line = (b, cls) => mk("line", { x1: X(x0), x2: X(x1), y1: Y(o.botswana.intercept + b * x0), y2: Y(o.botswana.intercept + b * x1), class: cls });
    line(o.botswana.slope, "ref-line");
    pts.forEach((p) => {
      const c = mk("circle", { cx: X(p.growth), cy: Y(p.change), r: 6, fill: p.year >= 2020 ? "#c47f17" : "#0b2341", "fill-opacity": 0.8, stroke: "#fff", "stroke-width": 1.5, tabindex: 0 });
      const show = () => { $("gr-finding").textContent = `${p.year}: growth ${sign(p.growth)}%, unemployment ${sign(p.change)} points. ` + base; };
      c.addEventListener("pointerenter", show); c.addEventListener("focus", show);
      if (Math.abs(p.growth) > 8) mk("text", { x: X(p.growth) + (p.growth > 0 ? -8 : 8), y: Y(p.change) - 9, "text-anchor": p.growth > 0 ? "end" : "start", ...lab }, String(p.year));
    });
    svg.onpointerleave = () => { $("gr-finding").textContent = base; };
    $("gr-cap").textContent = "GDP growth (across) against the change in unemployment (points, up), one dot per year, 2006 to 2025; amber dots are 2020 onward. The dashed line is the fitted slope. Hover or tap a dot.";
  }

  function structure(d) {
    const st = d.phase2.structure;
    $("st-sectors").replaceChildren(...st.sectors.map((r) => tdRow([r.sector,
      { html: `<span class="meter"><span style="width:${r.gdp.toFixed(0)}%"></span></span><span class="meter-val">${pct(r.gdp)}</span>` },
      { html: `<span class="meter"><span style="width:${r.jobs.toFixed(0)}%;background:#c47f17"></span></span><span class="meter-val">${pct(r.jobs)}</span>` }])));
    $("st-edu").replaceChildren(...Object.entries(st.education).map(([k, v]) => tdRow([k,
      { cls: "num", text: pct(v["2019"]) }, { cls: "num", text: pct(v["2024"]) }, { cls: "num", text: `${sign(v["2024"] - v["2019"])} pts` }])));
    const names = d.phase2.countries, m = st.manufacturing_peers;
    const CODE = { BWA: "BW", NAM: "NA", ZAF: "ZA", SWZ: "SZ", LSO: "LS", ZMB: "ZM", ZWE: "ZW", MUS: "MU" }, narrow = window.innerWidth < 640;
    const rows = Object.keys(names).map((k) => ({ label: narrow ? CODE[k] : names[k].replace("South Africa", "S. Africa"), name: names[k], value: m[k], cls: k === "BWA" ? "bar-flag" : "bar-main" }))
      .sort((a, b) => a.value - b.value);
    C.bars($("st-manf"), rows, { fmt: (x) => `${x}%`, tickEvery: 1,
      onHover: (r) => { $("st-manf-cap").textContent = `${r.name}: manufacturing ${r.value.toFixed(1)}% of GDP.`; },
      onLeave: () => { $("st-manf-cap").textContent = "Latest year (Lesotho 2024). Botswana highlighted. Hover or tap for values."; } });
  }

  fetch("data.json").then((r) => r.json()).then((d) => {
    C.fillFigures(document, d);
    trend(d); compare(d); official(d); peers(d); why(d); growth(d); structure(d);
  }).catch((e) => { console.error(e); $("tr-finding").textContent = "The data could not be loaded."; });
})();
