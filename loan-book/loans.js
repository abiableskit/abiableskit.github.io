/* Loan book page. Data: data.json, written by build_data.py. */
(function () {
  "use strict";
  const C = window.MiniCharts, $ = (id) => document.getElementById(id);
  const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  const short = (ym) => `${MONTHS[+ym.slice(5) - 1]} ${ym.slice(2, 4)}`;
  const long = (ym) => `${MONTHS[+ym.slice(5) - 1]} ${ym.slice(0, 4)}`;
  const pct = (v) => (v == null ? "–" : `${v.toFixed(1)}%`);

  const MEASURES = [
    { value: "par30", label: "PAR30", explain: "Share of the outstanding balance on loans more than 30 days late. The first months are empty: a new book has nothing late yet.",
      finding: (d) => `Cash loans ended 2026 at ${pct(d.figures.cash_par30_latest)} at risk, against ${pct(d.figures.payroll_par30_latest)} for Payroll loans, which are repaid straight from salary. Cash PAR30 jumps from June 2026, three months after the credit checks changed.` },
    { value: "collection_rate", label: "Collections", explain: "Money collected in the month as a share of money due, including arrears.",
      finding: () => "Collections on Cash loans slide through the second half of 2026 as the borrowers let in by the relaxed checks fall behind." },
    { value: "balance", label: "Balance", explain: "Money still owed at month end, in pula, on loans not yet repaid or written off.",
      finding: () => "The book grows through 2025 and then levels off; balance alone says nothing about whether the loans are good." },
  ];

  function book(d) {
    let m;
    const labels = d.months.map(short);
    const fmt = (v) => (v == null ? "–" : m.value === "balance" ? `P${Math.round(v / 1000)}k` : pct(v));
    const series = (key) => [
      { cls: "s-grey", values: d.book.map((r) => r[key]) },
      { cls: "s-navy", values: d.products.Payroll.map((r) => r[key]) },
      { cls: "s-amber", values: d.products.Cash.map((r) => r[key]) },
    ];
    const show = (i) => {
      $("bk-month").textContent = `Cash loans, ${long(d.months[i])}`;
      $("bk-cash").textContent = fmt(d.products.Cash[i][m.value]);
      $("bk-pay").textContent = fmt(d.products.Payroll[i][m.value]);
      $("bk-all").textContent = fmt(d.book[i][m.value]);
    };
    C.segmented($("bk-measure"), MEASURES, "par30", (v) => {
      m = MEASURES.find((x) => x.value === v);
      $("bk-explain").textContent = m.explain;
      $("bk-finding").textContent = m.finding(d);
      const axis = v === "balance" ? (x) => `${Math.round(x / 1000)}k` : (x) => `${+x.toFixed(1)}`;
      C.lines($("bk-chart"), series(v), { labels, fmt: axis, min: 0, tickEvery: 4, onHover: show, onLeave: () => show(d.months.length - 1) });
      show(d.months.length - 1);
    });
  }

  function warning(d) {
    const a = d.fpd_alarm;
    const rows = d.fpd.map((r) => ({ label: short(r.issued), value: r.Cash, cls: r.issued >= d.relaxed_from ? "bar-flag" : "bar-main", r }));
    const show = (r) => {
      $("fp-m").textContent = `Cash loans issued ${long(r.issued)}`;
      $("fp-v").textContent = pct(r.Cash);
    };
    const def = () => {
      const last = rows[rows.length - 1].r;
      show(last);
      $("fp-finding").textContent = a
        ? `Loans issued in ${long(a.first_vintage)} and the month after both crossed the threshold, so the alarm could be raised at the end of ${long(a.known)}. PAR30 only crossed its own threshold at the end of ${long(d.figures.par30_alarm)}.`
        : "No alarm was raised.";
    };
    C.bars($("fp-chart"), rows, { fmt: pct, axisFmt: (v) => `${+v.toFixed(0)}%`, ref: a ? a.threshold_pct : null,
      tickEvery: 3, onHover: (r) => show(r.r), onLeave: def });
    def();
  }

  fetch("data.json").then((r) => r.json()).then((d) => {
    C.fillFigures(document, d);
    document.querySelectorAll('[data-fig="figures.fpd_alarm_known"], [data-fig="figures.par30_alarm"]').forEach((n) => (n.textContent = long(n.textContent)));
    book(d); warning(d);
  }).catch(() => { $("bk-finding").textContent = "The data could not be loaded."; });
})();
