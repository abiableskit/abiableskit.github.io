// Hero facts: show one at a time, change every 7 seconds; pausable, and still when the reader prefers reduced motion.
(function () {
  const items = Array.from(document.querySelectorAll(".facts-list li"));
  if (!items.length) return;
  const pauseBtn = document.getElementById("fact-pause"), nextBtn = document.getElementById("fact-next"), count = document.getElementById("fact-count");
  const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  let i = 0, timer = null, paused = still;
  const show = (k) => {
    items[i].classList.remove("on");
    i = (k + items.length) % items.length;
    items[i].classList.add("on");
    count.textContent = `${i + 1} / ${items.length}`;
  };
  const start = () => { stop(); if (!paused) timer = setInterval(() => show(i + 1), 7000); };
  const stop = () => { if (timer) clearInterval(timer); timer = null; };
  items[0].classList.add("on");
  count.textContent = `1 / ${items.length}`;
  const setPaused = (p) => { paused = p; pauseBtn.textContent = p ? "Play" : "Pause"; pauseBtn.setAttribute("aria-pressed", String(p)); start(); };
  pauseBtn.addEventListener("click", () => setPaused(!paused));
  nextBtn.addEventListener("click", () => { show(i + 1); start(); });
  const box = document.querySelector(".fact-rotator");
  box.classList.add("live");
  box.addEventListener("mouseenter", stop);
  box.addEventListener("mouseleave", start);
  box.addEventListener("focusin", stop);
  box.addEventListener("focusout", start);
  setPaused(paused);
})();
