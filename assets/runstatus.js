/* Live status of a GitHub Actions workflow: <div class="run-status" data-repo="owner/repo" data-workflow="file.yml"> */
(function () {
  "use strict";
  const fmt = (s) => new Date(s).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
  document.querySelectorAll(".run-status[data-repo]").forEach((box) => {
    const repo = box.dataset.repo, wf = box.dataset.workflow;
    const url = `https://api.github.com/repos/${repo}/actions/workflows/${wf}/runs?per_page=10`;
    const page = `https://github.com/${repo}/actions/workflows/${wf}`;
    fetch(url).then((r) => (r.ok ? r.json() : Promise.reject(r.status))).then((d) => {
      const runs = d.workflow_runs || [];
      if (!runs.length) { box.innerHTML = `No runs yet · <a href="${page}" target="_blank" rel="noopener">workflow on GitHub</a>`; return; }
      const last = runs[0];
      const state = last.status !== "completed" ? ["run", "Running now"] : last.conclusion === "success" ? ["ok", "Succeeded"] : ["bad", "Failed"];
      const ok = runs.filter((r) => r.conclusion === "success").length;
      const good = runs.find((r) => r.conclusion === "success");
      const done = runs.filter((r) => r.status === "completed").length;
      box.innerHTML = `<span><span class="dot ${state[0]}"></span><strong>${state[1]}</strong> · last run ${fmt(last.created_at)}</span>` +
        `<span>${ok} of ${done} recent completed runs succeeded</span>` +
        (good ? `<span><a href="${good.html_url}" target="_blank" rel="noopener">Last successful run: ${fmt(good.created_at)} →</a></span>` : "") +
        `<span><a href="${page}" target="_blank" rel="noopener">Every run, with logs →</a></span>`;
    }).catch(() => {
      box.innerHTML = `Live status unavailable right now · <a href="${page}" target="_blank" rel="noopener">see every run on GitHub</a>`;
    });
  });
})();
