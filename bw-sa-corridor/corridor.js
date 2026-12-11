/* Botswana–South Africa corridor page. Data: data.json, written by build_data.py. */
(function () {
  "use strict";
  const C = window.MiniCharts, $ = (id) => document.getElementById(id);
  const pct = (v) => `${v.toFixed(1)}%`;
  const usd = (v) => `US$${(v / 1e9).toFixed(2)} bn`;
  const pbn = (m) => `P${(m / 1000).toFixed(2)} bn`;

  function partner(d) {
    const views = [
      { value: "imports", label: "Imports", explain: "Share of everything Botswana bought from abroad that came from South Africa.",
        finding: (r) => `South Africa supplied between ${pct(d.figures.za_import_share_min)} and ${pct(d.figures.za_import_share_max)} of Botswana's imports in every year from 2020 to 2024.` },
      { value: "exports", label: "Exports", explain: "Share of everything Botswana sold abroad that went to South Africa. Diamonds, most of Botswana's exports, go mainly elsewhere.",
        finding: (r) => `About a tenth of Botswana's exports by value went to South Africa in 2020 to 2022; the trade is far more one-sided on the import side.` },
    ];
    C.segmented($("pa-flow"), views, "imports", (v) => {
      const view = views.find((x) => x.value === v), rows = d.comtrade[v];
      $("pa-explain").textContent = view.explain;
      const show = (r) => {
        $("pa-y").textContent = `South Africa's share, ${r.year}`;
        $("pa-share").textContent = pct(r.share_pct);
        $("pa-za").textContent = usd(r.south_africa_usd);
        $("pa-world").textContent = usd(r.world_usd);
      };
      C.bars($("pa-chart"), rows.map((r) => ({ label: String(r.year), value: r.share_pct, r })),
        { fmt: pct, axisFmt: (x) => `${x}%`, tickEvery: 1, onHover: (row) => show(row.r), onLeave: () => show(rows[rows.length - 1]) });
      show(rows[rows.length - 1]);
      $("pa-finding").textContent = view.finding();
    });
  }

  function freight(d) {
    const rows = d.freight.years.filter((r) => r.months === 12);
    const views = [
      { value: "bill", label: "Freight bill", explain: "Freight paid on all imports each year, in pula.", key: "freight", fmt: pbn, axis: (x) => `${(x / 1000).toFixed(1)}bn`,
        finding: () => `Botswana paid ${pbn(rows.at(-1).freight)} in freight on its imports in ${rows.at(-1).year}, against ${pbn(rows[0].freight)} in ${rows[0].year}.` },
      { value: "share", label: "Share of import bill", explain: "Freight as a share of what imports cost at the border (CIF).", key: "freight_share_pct", fmt: pct, axis: (x) => `${x}%`,
        finding: () => `Freight held near 4% of the import bill for a decade, then rose to ${pct(rows.at(-1).freight_share_pct)} in ${rows.at(-1).year}.` },
    ];
    C.segmented($("fr-view"), views, "bill", (v) => {
      const view = views.find((x) => x.value === v);
      $("fr-explain").textContent = view.explain;
      $("fr-finding").textContent = view.finding();
      const show = (r) => {
        $("fr-y").textContent = `Freight, ${r.year}`;
        $("fr-freight").textContent = pbn(r.freight);
        $("fr-share").textContent = pct(r.freight_share_pct);
        $("fr-ins").textContent = `P${Math.round(r.insurance)} m`;
      };
      C.bars($("fr-chart"), rows.map((r) => ({ label: String(r.year).slice(2), value: r[view.key], r })),
        { fmt: view.fmt, axisFmt: view.axis, tickEvery: 1, onHover: (row) => show(row.r), onLeave: () => show(rows.at(-1)) });
      show(rows.at(-1));
    });
  }

  function measure(d) {
    const c = d.corridor, CATS = [{ value: "all", label: "All" }].concat(c.categories.map((x) => ({ value: x.category, label: x.category.split(",")[0].split(" and ")[0] })));
    let cat = "all";
    const num = (v) => Math.round(v).toLocaleString("en-GB");
    const update = () => {
      const load = +$("ms-load").value, road = +$("ms-road").value / 100;
      $("ms-load-out").textContent = `${load} t`; $("ms-road-out").textContent = `${Math.round(road * 100)}%`;
      const rows = c.headings.filter((h) => cat === "all" || h.category === cat);
      const t = rows.reduce((a, h) => a + h.tonnes, 0), trucksYear = (t * road) / load;
      $("ms-t-l").textContent = cat === "all" ? "Tonnes a year" : `Tonnes: ${cat.toLowerCase()}`;
      $("ms-t").textContent = t >= 1e6 ? `${(t / 1e6).toFixed(2)} m` : num(t);
      $("ms-y").textContent = num(trucksYear);
      $("ms-d").textContent = num(trucksYear / 365);
      const top = rows.slice(0, 10), max = top.length ? top[0].tonnes : 1;
      $("ms-rows").replaceChildren(...top.map((h) => {
        const tr = document.createElement("tr");
        const th = document.createElement("th"); th.scope = "row"; th.textContent = h.name; tr.appendChild(th);
        const td = document.createElement("td");
        td.innerHTML = `<span class="meter"><span style="width:${(100 * h.tonnes / max).toFixed(0)}%"></span></span><span class="meter-val">${num(h.tonnes)}</span>`;
        tr.appendChild(td);
        const d1 = document.createElement("td"); d1.className = "num"; d1.textContent = ((h.tonnes * road) / load / 365).toFixed(1); tr.appendChild(d1);
        const d2 = document.createElement("td"); d2.className = "num"; d2.textContent = h.usd_per_tonne ? num(h.usd_per_tonne) : "–"; tr.appendChild(d2);
        return tr;
      }));
      const share = (100 * t) / c.tonnes_measured;
      $("ms-finding").textContent = `${cat === "all" ? "The goods measured" : cat} come to about ${num(t)} tonnes a year from South Africa` +
        `${cat === "all" ? "" : ` (${share.toFixed(0)}% of the tonnes measured)`}: about ${num(trucksYear / 365)} truckloads a day at ${load} t a load` +
        `${road < 1 ? `, if ${Math.round(road * 100)}% goes by road` : ""}. The top product is ${top[0] ? top[0].name.toLowerCase() : "–"}.`;
    };
    ["ms-load", "ms-road"].forEach((id) => $(id).addEventListener("input", update));
    C.segmented($("ms-cat"), CATS, "all", (v) => { cat = v; update(); });
  }

  function borders(d) {
    const c = d.corridor, posts = c.borders.posts, num = (v) => Math.round(v).toLocaleString("en-GB");
    const DIRS = [{ value: "north", label: "Into Botswana" }, { value: "south", label: "Out of Botswana" }, { value: "both", label: "Both" }];
    let dir = "north";
    const update = () => {
      const cost = +$("bd-cost").value, cut = +$("bd-cut").value / 100, load = +$("ms-load").value, road = +$("ms-road").value / 100;
      $("bd-cost-out").textContent = `P${cost}`; $("bd-cut-out").textContent = `${Math.round(cut * 100)}%`;
      const ds = dir === "both" ? ["north", "south"] : [dir];
      const trucks = posts.reduce((a, p) => a + ds.reduce((b, k) => b + p[k].hgv_per_day, 0), 0);
      const hours = posts.reduce((a, p) => a + ds.reduce((b, k) => b + p[k].hgv_per_day * p[k].median_h, 0), 0);
      const year = hours * cost * 365, saved = year * cut;
      $("bd-trucks").textContent = num(trucks);
      $("bd-hours").textContent = num(hours * (1 - cut));
      $("bd-year").textContent = `P${(year * (1 - cut) / 1e6).toFixed(0)} m`;
      $("bd-rows").replaceChildren(...posts.map((p) => {
        const tr = document.createElement("tr"), t = ds.reduce((a, k) => a + p[k].hgv_per_day, 0);
        const h = ds.reduce((a, k) => a + p[k].hgv_per_day * p[k].median_h, 0) / t;
        tr.innerHTML = `<th scope="row"></th><td><span class="meter"><span style="width:${(100 * t / 400).toFixed(0)}%"></span></span><span class="meter-val">${num(t)}</span></td><td class="num">${h.toFixed(1)}</td>`;
        tr.firstChild.textContent = p.pair; return tr;
      }));
      $("bd-finding").textContent = `At P${cost} an hour, ${num(hours)} truck-hours a day at these four posts cost about P${(year / 1e6).toFixed(0)} m a year` +
        (cut > 0 ? `; cutting border time by ${Math.round(cut * 100)}% would save about P${(saved / 1e6).toFixed(0)} m.` : ".") +
        (dir !== "south" ? " Trucks heading into Botswana wait about 10 hours at three of the four posts; heading out, all four clear in 2 hours or less." : "");
      const est = (c.tonnes_measured * road) / load / 365;
      $("bd-check").textContent = `Check: South Africa's ${c.year} exports to Botswana come to about ${num(est)} full loads a day at ${load} t a load. ` +
        `The counters saw ${num(c.north_hgv_per_day)} trucks a day heading in. The gap fits transit trucks bound for Zambia, Zimbabwe and beyond, part-loads and ` +
        `goods from other countries moving through South Africa, but the counts do not split them, so I cannot confirm the shares. Counts are SAAFF rolling averages for one week (${c.borders.week_ending_text}).`;
    };
    ["bd-cost", "bd-cut", "ms-load", "ms-road"].forEach((id) => $(id).addEventListener("input", update));
    C.segmented($("bd-dir"), DIRS, "north", (v) => { dir = v; update(); });
  }

  function costPerTonne(d) {
    const ys = d.corridor.years, num = (v) => Math.round(v).toLocaleString("en-GB");
    let year = ys.at(-1).year, touched = false;
    const row = () => ys.find((y) => y.year === year);
    const base = ys[0];
    const update = () => {
      const r = row(), load = +$("ms-load").value;
      if (!touched) $("ct-share").value = r.za_value_share_pct;
      const share = +$("ct-share").value / 100;
      $("ct-share-out").textContent = `${(share * 100).toFixed(1)}%${touched ? "" : " (its share of import value)"}`;
      const market = r.freight_bill_pula_m * share, perT = (market * 1e6) / r.tonnes;
      $("ct-t").textContent = `P${num(perT)}`;
      $("ct-load-l").textContent = `Per ${load} t truckload`;
      $("ct-load").textContent = `P${num(perT * load)}`;
      $("ct-market").textContent = `P${(market / 1000).toFixed(2)} bn`;
      $("ct-finding").textContent = `In ${r.year}, South Africa sent ${(r.tonnes / 1e6).toFixed(2)} million tonnes. If ${(share * 100).toFixed(1)}% of the ` +
        `P${(r.freight_bill_pula_m / 1000).toFixed(2)} bn freight bill was paid on them, moving a tonne cost about P${num(perT)}, or P${num(perT * load)} a ${load} t load. ` +
        (r.year !== base.year ? `Tonnes were ${r.tonnes >= base.tonnes ? "up" : "down"} ${Math.abs(100 * (r.tonnes / base.tonnes - 1)).toFixed(1)}% on ${base.year}; the freight bill was up ${(100 * (r.freight_bill_pula_m / base.freight_bill_pula_m - 1)).toFixed(1)}%.` : `This is the base year for the chart.`) +
        (r.mirror_match_pct < 90 ? ` South Africa's records cover only ${r.mirror_match_pct.toFixed(0)}% of Botswana's imports from it this year, so tonnes may be undercounted and the cost per tonne overstated.` : "");
    };
    const idx = (k) => ys.map((y) => (100 * y[k]) / base[k]);
    C.lines($("ct-chart"), [{ cls: "s-navy", values: idx("tonnes") }, { cls: "s-amber", values: idx("freight_bill_pula_m") }, { cls: "s-blue", values: idx("freight_per_tonne_pula") }],
      { labels: ys.map((y) => String(y.year)), fmt: (v) => v.toFixed(0), axisFmt: (v) => v.toFixed(0), tickEvery: 1,
        onHover: (i) => seg.set(String(ys[i].year)) });
    const YEARS = ys.map((y) => ({ value: String(y.year), label: String(y.year) }));
    const seg = C.segmented($("ct-year"), YEARS, String(year), (v) => { year = +v; update(); });
    $("ct-share").addEventListener("input", () => { touched = true; update(); });
    $("ct-reset").addEventListener("click", () => { touched = false; update(); });
    $("ms-load").addEventListener("input", update);
  }

  function forecastPanel(d) {
    const fc = d.freight.forecast, MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
    const lab = (m) => `${MON[+m.slice(5) - 1]} ${m.slice(2, 4)}`;
    const H = Object.keys(fc.horizons).map((h) => ({ value: h, label: `${h}` }));
    const recent = fc.recent, path = fc.path, n = recent.length;
    const labels = recent.map((r) => lab(r.month)).concat(path.map((p) => lab(p.month)));
    const actual = recent.map((r) => r.freight).concat(path.map(() => null));
    const pad = (k) => recent.map((r, i) => (i === n - 1 ? r.freight : null)).concat(path.map((p) => p[k]));
    const show = (i) => {
      const cap = $("fc-finding").dataset.base;
      if (i < n) $("fc-finding").textContent = `${labels[i]}: freight P${recent[i].freight.toFixed(0)} m. ` + cap;
      else { const p = path[i - n]; $("fc-finding").textContent = `${labels[i]}: forecast P${p.forecast.toFixed(0)} m (80% range P${p.lo.toFixed(0)}–${p.hi.toFixed(0)} m, ${p.method.toLowerCase()}). ` + cap; }
    };
    C.segmented($("fc-h"), H, "1", (h) => {
      const r = fc.horizons[h];
      $("fc-rows").replaceChildren(...Object.entries(r.methods).map(([k, m]) => {
        const tr = document.createElement("tr");
        tr.innerHTML = `<th scope="row"></th><td class="num">${m.selection_mae.toFixed(1)}</td><td class="num">${m.test_mae.toFixed(1)}</td>`;
        tr.firstChild.textContent = k + (k === r.chosen ? " (chosen)" : "");
        if (k === r.chosen) tr.style.fontWeight = "600";
        return tr;
      }));
      const ml = r.chosen !== r.best_baseline;
      const base = ml
        ? `${h} month${h === "1" ? "" : "s"} ahead, ${r.chosen.toLowerCase()} was best when chosen, but on the test it was ${r.gain_vs_baseline >= 0 ? "better" : "worse"} than the ${r.best_baseline.toLowerCase()} by P${Math.abs(r.gain_vs_baseline).toFixed(1)} m a month on average (95% range ${r.gain_ci[0]} to +${r.gain_ci[1]}), so it has no proven edge.`
        : `${h} months ahead, the simple ${r.chosen.toLowerCase()} was best when chosen, so no model was used.`;
      $("fc-finding").dataset.base = base + " The monthly freight bill moves mostly at random around its level.";
      $("fc-finding").textContent = $("fc-finding").dataset.base;
    });
    C.lines($("fc-chart"), [{ cls: "s-grey", values: pad("lo") }, { cls: "s-grey", values: pad("hi") }, { cls: "s-navy", values: actual }, { cls: "s-blue", values: pad("forecast") }],
      { labels, fmt: (v) => v.toFixed(0), axisFmt: (v) => v.toFixed(0), tickEvery: 6, onHover: show, onLeave: () => ($("fc-finding").textContent = $("fc-finding").dataset.base) });
  }

  function whatif(d) {
    const imp = d.comtrade.imports, fy = d.freight.years.filter((r) => r.months === 12);
    // Pula per dollar implied by the two sources for each year both cover: Statistics Botswana's CIF total ÷ Comtrade's.
    const implied = {};
    imp.forEach((r) => { const f = fy.find((x) => x.year === r.year); if (f) implied[r.year] = (f.imports_cif * 1e6) / r.world_usd; });
    $("wf-year").replaceChildren(...imp.map((r) => { const o = document.createElement("option"); o.value = r.year; o.textContent = r.year; return o; }));
    $("wf-year").value = imp.at(-1).year;
    const latest = fy.at(-1);
    let touched = false;
    const update = (fromYear) => {
      const y = +$("wf-year").value, r = imp.find((x) => x.year === y);
      if (fromYear || !touched) $("wf-fx").value = implied[y].toFixed(1);
      const fx = +$("wf-fx").value, share = +$("wf-share").value;
      $("wf-fx-out").textContent = `P${fx.toFixed(1)}`; $("wf-share-out").textContent = `${share.toFixed(1)}%`;
      $("wf-za").textContent = `P${((r.south_africa_usd * fx) / 1e9).toFixed(1)} bn`;
      $("wf-world").textContent = `P${((r.world_usd * fx) / 1e9).toFixed(1)} bn`;
      const goods = latest.imports_fob + latest.insurance;              // everything except freight, pula millions
      const billAtShare = (goods * share) / (100 - share);              // freight that would make up `share`% of the CIF bill
      const diff = billAtShare - latest.freight;
      $("wf-bill").textContent = pbn(billAtShare);
      $("wf-diff").textContent = Math.abs(diff) < 5 ? "None" : `${diff >= 0 ? "+" : "−"}${pbn(Math.abs(diff))}`;
      $("wf-finding").textContent = `At P${fx.toFixed(1)} per dollar, Botswana's imports from South Africa in ${y} were worth about P${((r.south_africa_usd * fx) / 1e9).toFixed(1)} bn` +
        `${Math.abs(fx - implied[y]) < 0.05 ? " (the rate implied by the two sources)" : ""}. ` +
        (Math.abs(diff) < 5 ? `${share.toFixed(1)}% is the actual freight share in ${latest.year}; move that slider to see what a higher or lower share would cost.`
          : `If freight were ${share.toFixed(1)}% of the ${latest.year} import bill instead of ${latest.freight_share_pct.toFixed(1)}%, Botswana would have paid ${pbn(Math.abs(diff))} ${diff >= 0 ? "more" : "less"} for it.`);
    };
    $("wf-year").addEventListener("change", () => update(true));
    $("wf-fx").addEventListener("input", () => { touched = true; update(false); });
    $("wf-share").addEventListener("input", () => update(false));
    $("wf-share").value = latest.freight_share_pct;
    update(true);
  }

  fetch("data.json").then((r) => r.json()).then((d) => {
    C.fillFigures(document, d);
    partner(d); measure(d); borders(d); costPerTonne(d); freight(d); forecastPanel(d); whatif(d);
  }).catch(() => { $("pa-finding").textContent = "The data could not be loaded."; });
})();
