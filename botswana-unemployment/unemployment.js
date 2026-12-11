/* Botswana unemployment page. Data: data.json, written by build_data.py from the World Bank snapshot. */
(function () {
  "use strict";
  const C = window.MiniCharts, $ = (id) => document.getElementById(id);
  const pct = (v) => `${v.toFixed(1)}%`;

  const VIEWS = [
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
      const view = VIEWS.find((x) => x.value === v), [ka, na, ca, lka] = view.a, [kb, nb, cb, lkb] = view.b;
      $("tr-explain").textContent = view.explain;
      $("tr-finding").textContent = view.finding(d.figures);
      $("tr-cap").innerHTML = `<span class="lk ${lka}"></span>${na} <span class="lk ${lkb}" style="margin-left:12px"></span>${nb}. Per cent of the labour force, ILO modelled estimates. Hover or tap for values.`;
      const show = (i) => {
        $("tr-a-l").textContent = `${na}, ${s.years[i]}`; $("tr-a").textContent = pct(s[ka][i]);
        $("tr-b-l").textContent = nb; $("tr-b").textContent = pct(s[kb][i]);
        $("tr-gap").textContent = `${(s[ka][i] - s[kb][i]).toFixed(1)} pts`;
      };
      C.lines($("tr-chart"), [{ cls: cb, values: s[kb] }, { cls: ca, values: s[ka] }],
        { labels, min: 0, fmt: (x) => `${x}%`, tickEvery: 4, onHover: show, onLeave: () => show(s.years.length - 1) });
      show(s.years.length - 1);
    });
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

  fetch("data.json").then((r) => r.json()).then((d) => {
    C.fillFigures(document, d);
    trend(d); official(d);
  }).catch(() => { $("tr-finding").textContent = "The data could not be loaded."; });
})();
