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

  /* The alarm rules from build_data.py, with every setting adjustable. Defaults reproduce the build exactly. */
  function fpdAlarm(d, product, ratio, gap, run, trailing = 12) {
    const vals = d.fpd.map((r) => r[product]);
    for (let i = 6; i <= vals.length - run; i++) {
      const window = vals.slice(Math.max(0, i - trailing), i), base = window.reduce((a, v) => a + v, 0) / window.length;
      const bar = Math.max(ratio * base, base + gap);
      if (vals.slice(i, i + run).every((v) => v > bar)) {
        const last = d.fpd[i + run - 1].issued, known = d.months[d.months.indexOf(last) + 1];
        return { first: d.fpd[i].issued, known, base, bar };
      }
    }
    return null;
  }
  function parAlarm(d, mult) {
    const base = d.products.Cash.filter((s) => s.month < "2026-01" && s.par30 != null).map((s) => s.par30);
    const avg = base.reduce((a, v) => a + v, 0) / base.length;
    const hit = d.products.Cash.find((s) => s.month >= "2026-01" && s.par30 && s.par30 > mult * avg);
    return { month: hit ? hit.month : null, threshold: mult * avg };
  }
  const monthsBetween = (a, b) => (+b.slice(0, 4) - +a.slice(0, 4)) * 12 + (+b.slice(5) - +a.slice(5));

  function warning(d) {
    const rows = d.fpd.map((r) => ({ label: short(r.issued), value: r.Cash, cls: r.issued >= d.relaxed_from ? "bar-flag" : "bar-main", r }));
    const show = (r) => { $("fp-m").textContent = `Cash loans issued ${long(r.issued)}`; $("fp-v").textContent = pct(r.Cash); };
    function update() {
      const ratio = +$("ta-ratio").value, gap = +$("ta-gap").value, run = +$("ta-run").value, mult = +$("ta-par").value;
      $("ta-ratio-out").textContent = `${ratio.toFixed(1)}×`; $("ta-gap-out").textContent = `${gap} pts`;
      $("ta-run-out").textContent = `${run} month${run === 1 ? "" : "s"}`; $("ta-par-out").textContent = `${mult.toFixed(1)}×`;
      const a = fpdAlarm(d, "Cash", ratio, gap, run), pay = fpdAlarm(d, "Payroll", ratio, gap, run), par = parAlarm(d, mult);
      const falseAlarm = a && a.first < d.relaxed_from;
      $("ta-fpd").textContent = a ? long(a.known) : "Never";
      $("ta-parm").textContent = par.month ? long(par.month) : "Never";
      let lead = "–";
      if (a && par.month && !falseAlarm) { const m = monthsBetween(a.known, par.month); lead = m > 0 ? `${m} month${m === 1 ? "" : "s"} earlier` : m === 0 ? "Same month" : `${-m} month${m === -1 ? "" : "s"} later`; }
      $("ta-lead").textContent = lead;
      let text;
      if (!a) text = "The first-instalment rule never fires at these settings: it is too insensitive to catch the relaxed credit checks.";
      else if (falseAlarm) text = `False alarm: the rule fires on loans issued in ${long(a.first)}, before anything changed. Ordinary month-to-month noise is enough to trip a rule this sensitive.`;
      else text = `The rule fires on loans issued from ${long(a.first)} and can raise the alarm at the end of ${long(a.known)}` + (par.month ? `; PAR30 at ${mult.toFixed(1)}× its 2025 level fires at the end of ${long(par.month)}.` : "; PAR30 never crosses its threshold at this setting.");
      text += pay ? ` It also raises a false alarm on Payroll loans (issued ${long(pay.first)}).` : " Payroll loans stay quiet.";
      $("ta-finding").textContent = text;
      $("fp-finding").textContent = a && !falseAlarm ? `Loans issued in ${long(a.first)}${run > 1 ? " and the month" + (run > 2 ? "s" : "") + " after" : ""} crossed the threshold, so the alarm could be raised at the end of ${long(a.known)}.` : "No valid alarm at the current settings; move the sliders under Tune the alarm.";
      $("fp-base").textContent = a ? pct(a.base) : "–"; $("fp-bar").textContent = a ? pct(a.bar) : "–";
      C.bars($("fp-chart"), rows, { fmt: pct, axisFmt: (v) => `${+v.toFixed(0)}%`, ref: a ? a.bar : null, tickEvery: 3,
        onHover: (r) => show(r.r), onLeave: () => show(rows[rows.length - 1].r) });
      show(rows[rows.length - 1].r);
    }
    ["ta-ratio", "ta-gap", "ta-run", "ta-par"].forEach((id) => $(id).addEventListener("input", update));
    $("ta-reset").addEventListener("click", () => { $("ta-ratio").value = 1.5; $("ta-gap").value = 4; $("ta-run").value = 2; $("ta-par").value = 1.5; update(); });
    update();
  }

  function scoring(d) {
    const sc = d.scoring, F = sc.row_fields, idx = (k) => F.indexOf(k), lgd = sc.loss_given_bad, rate = sc.flat_rate_per_month;
    const num = (v) => Math.round(v).toLocaleString("en-GB");
    $("sc-lgd").textContent = `${Math.round(lgd * 100)}%`;
    $("sc-models").replaceChildren(...Object.entries(sc.results).map(([k, r]) => {
      const tr = document.createElement("tr");
      tr.innerHTML = `<th scope="row"></th><td class="num">${r.selection_auc.toFixed(2)}</td><td class="num">${r.test_auc.toFixed(2)}</td><td class="num">${r.test_auc_ci[0].toFixed(2)}–${r.test_auc_ci[1].toFixed(2)}</td>`;
      tr.firstChild.textContent = k + (k === sc.chosen ? " (chosen)" : "");
      if (k === sc.chosen) tr.style.fontWeight = "600";
      return tr;
    }));
    $("sc-drivers").replaceChildren(...sc.drivers.map((x) => {
      const tr = document.createElement("tr");
      tr.innerHTML = `<th scope="row"></th><td>${x.weight > 0 ? "raises" : "lowers"} risk${Math.abs(x.weight) >= 0.5 ? " (strong)" : ""}</td>`;
      tr.firstChild.textContent = x.feature; return tr;
    }));
    const SETS = [{ value: "all", label: "All 2026 loans" }, { value: "after", label: "After checks relaxed" }, { value: "cash", label: "Cash loans" }];
    let set = "all";
    const profit = (r) => (r[idx("bad")] ? -lgd * r[idx("amount")] : rate * r[idx("term")] * r[idx("amount")]);
    const update = () => {
      const cut = +$("sc-cut").value;
      $("sc-cut-out").textContent = cut;
      const rows = sc.rows.filter((r) => set === "all" || (set === "after" ? r[idx("after_relaxed")] : r[idx("cash")]));
      const appr = rows.filter((r) => r[idx("score")] >= cut), declined = rows.filter((r) => r[idx("score")] < cut);
      const bad = (g) => g.reduce((a, r) => a + r[idx("bad")], 0);
      const p0 = rows.reduce((a, r) => a + profit(r), 0), p1 = appr.reduce((a, r) => a + profit(r), 0);
      $("sc-appr").textContent = `${(100 * appr.length / rows.length).toFixed(0)}%`;
      $("sc-bad").textContent = appr.length ? `${(100 * bad(appr) / appr.length).toFixed(1)}%` : "–";
      $("sc-profit").textContent = `${p1 - p0 >= 0 ? "+" : "−"}P${num(Math.abs(p1 - p0))}`;
      $("sc-finding").textContent = cut === 0
        ? `Approving everyone: ${num(rows.length)} loans, ${bad(rows)} went bad (${(100 * bad(rows) / rows.length).toFixed(1)}%). Move the cut-off to see the trade-off.` +
          (set === "all" ? ` Looking back, the most profitable cut-off on these loans was ${sc.best_cut.cut}: it declines ${sc.best_cut.declined} applicants, ${sc.best_cut.bad_declined} of the ${sc.best_cut.bad_total} bad ones, and adds about P${num(sc.best_cut.profit_gain)}. Push it higher and good customers lost cost more than bad loans saved.` : "")
        : `A cut-off of ${cut} turns away ${num(declined.length)} applicants: ${bad(declined)} of the ${bad(rows)} bad loans and ${num(declined.length - bad(declined))} good ones. ` +
          `Bad rate among approved loans: ${appr.length ? (100 * bad(appr) / appr.length).toFixed(1) : "–"}%, against ${(100 * bad(rows) / rows.length).toFixed(1)}% with no cut-off. ` +
          `Estimated profit ${p1 >= p0 ? "rises" : "falls"} by P${num(Math.abs(p1 - p0))}.`;
    };
    $("sc-cut").addEventListener("input", update);
    C.segmented($("sc-set"), SETS, "all", (v) => { set = v; update(); });
  }

  fetch("data.json").then((r) => r.json()).then((d) => {
    C.fillFigures(document, d);
    document.querySelectorAll('[data-fig="figures.fpd_alarm_known"], [data-fig="figures.par30_alarm"]').forEach((n) => (n.textContent = long(n.textContent)));
    book(d); warning(d); scoring(d);
  }).catch(() => { $("bk-finding").textContent = "The data could not be loaded."; });
})();
