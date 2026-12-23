/* "Work" menu: tapping Work in the main menu opens a panel listing every project, grouped,
   with a link to the project and, where one exists, to its short insight.
   Without JavaScript the Work link simply opens the Work page. */
(function () {
  "use strict";
  const script = document.currentScript;
  const ROOT = script ? new URL("..", script.src).href : "/";

  const GROUPS = [
    { title: "Botswana's economy", note: "Real public data", items: [
      { t: "Botswana Open Stats", d: "Official statistics, rebuilt and checked", p: "botswana-open-stats/" },
      { t: "Trade Corridor", d: "Freight, tonnes and border waits", p: "bw-sa-corridor/", i: "insights/fuel-routes/" },
      { t: "Unemployment", d: "Why it rose when jobs didn't fall", p: "botswana-unemployment/", i: "insights/why-unemployment-rose/" },
      { t: "Economy Monitor", d: "Twelve numbers, updated weekly", p: "economy-monitor/", live: true },
      { t: "Food Imports", d: "Forecasting which imports rise", p: "botswana-food-imports/" },
    ] },
    { title: "Business analytics", note: "Simulated data", items: [
      { t: "Lesedi Copper", d: "A mine's data platform", p: "lesedi-copper/" },
      { t: "Microlender Loan Book", d: "Credit scoring and early warning", p: "loan-book/" },
      { t: "Fleet Exceptions", d: "P2.42 million in trip data", p: "fleet-dashboard/" },
      { t: "Route Optimiser", d: "Cheaper deliveries, same trucks", p: "route-optimiser/" },
      { t: "Customer Analysis", d: "Channels and an A/B test", p: "https://github.com/abiableskit/customer-insights-analysis/blob/main/notebooks/customer_analysis.ipynb" },
      { t: "Retail Data Pipeline", d: "Tested star schema with dbt", p: "https://github.com/abiableskit/retail-data-pipeline" },
    ] },
    { title: "Apps and more", note: "", items: [
      { t: "Talent Operations", d: "Hiring software for companies", p: "work/#product", v: "View product" },
      { t: "Sales Dashboard", d: "Streamlit", p: "https://abia-sales-analytics-dashboard.streamlit.app" },
      { t: "Expense Tracker", d: "React, FastAPI, Docker", p: "https://github.com/abiableskit/expense-tracker" },
      { t: "Taskflow", d: "Accessible Kanban board", p: "https://abiableskit.github.io/taskflow-kanban/" },
      { t: "Try the analysis", d: "Three interactive demos", p: "try/" },
      { t: "How it's built", d: "Engineering, code, live status", p: "engineering/" },
    ] },
  ];

  const nav = document.querySelector('.primary-nav[aria-label="Main"]');
  const trigger = nav && [...nav.querySelectorAll("a")].find((a) => /work\/?$/.test(a.getAttribute("href")));
  if (!trigger) return;

  const url = (p) => (/^https?:/.test(p) ? p : ROOT + p);
  const ext = (p) => (/^https?:/.test(p) ? ' target="_blank" rel="noopener"' : "");
  const esc = (s) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;");

  const panel = document.createElement("div");
  panel.className = "worknav";
  panel.id = "worknav";
  panel.hidden = true;
  panel.setAttribute("role", "dialog");
  panel.setAttribute("aria-label", "All projects");
  panel.innerHTML = `
    <div class="wrap worknav-inner">
      <div class="worknav-top">
        <p class="worknav-title">All projects</p>
        <button type="button" class="worknav-close" aria-label="Close">×</button>
      </div>
      <div class="worknav-grid">
        ${GROUPS.map((g) => `
          <section>
            <h2>${esc(g.title)}${g.note ? `<span>${esc(g.note)}</span>` : ""}</h2>
            <ul>
              ${g.items.map((it) => `
                <li>
                  <a class="wn-main" href="${url(it.p)}"${ext(it.p)}>
                    <strong>${esc(it.t)}${it.live ? '<em class="wn-live">Live</em>' : ""}</strong>
                    <span>${esc(it.d)}</span>
                  </a>
                  <span class="wn-links">
                    <a href="${url(it.p)}"${ext(it.p)}>${esc(it.v || "View project")}</a>${it.i ? `<a href="${url(it.i)}">Read insight</a>` : ""}
                  </span>
                </li>`).join("")}
            </ul>
          </section>`).join("")}
      </div>
      <a class="worknav-all" href="${ROOT}work/">See everything on one page →</a>
    </div>`;
  document.querySelector(".masthead").appendChild(panel);

  trigger.setAttribute("aria-expanded", "false");
  trigger.setAttribute("aria-controls", "worknav");
  trigger.classList.add("has-panel");

  function open(byKeyboard) {
    panel.hidden = false;
    trigger.setAttribute("aria-expanded", "true");
    document.body.classList.add("worknav-open");
    // move focus into the list only for keyboard users; a tap shouldn't leave a highlight on the first project
    if (byKeyboard) panel.querySelector(".wn-main").focus({ preventScroll: true });
  }
  function close(focusBack) {
    panel.hidden = true;
    trigger.setAttribute("aria-expanded", "false");
    document.body.classList.remove("worknav-open");
    if (focusBack) trigger.focus();
  }
  trigger.addEventListener("click", (e) => {
    e.preventDefault();
    panel.hidden ? open(e.detail === 0) : close(false);
  });
  panel.querySelector(".worknav-close").addEventListener("click", () => close(true));
  // a link to a section of the page you're already on doesn't reload it, so close the menu
  panel.addEventListener("click", (e) => { if (e.target.closest("a")) close(false); });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !panel.hidden) close(true); });
  document.addEventListener("click", (e) => {
    if (!panel.hidden && !panel.contains(e.target) && e.target !== trigger) close(false);
  });
})();
