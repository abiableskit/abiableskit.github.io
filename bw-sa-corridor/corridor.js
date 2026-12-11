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

  fetch("data.json").then((r) => r.json()).then((d) => {
    C.fillFigures(document, d);
    partner(d); freight(d);
  }).catch(() => { $("pa-finding").textContent = "The data could not be loaded."; });
})();
