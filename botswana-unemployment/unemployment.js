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

  fetch("data.json").then((r) => r.json()).then((d) => {
    C.fillFigures(document, d);
    trend(d); compare(d); official(d);
  }).catch(() => { $("tr-finding").textContent = "The data could not be loaded."; });
})();
