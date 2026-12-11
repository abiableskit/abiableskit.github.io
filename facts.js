// Hero carousel: slides move sideways every 7 seconds with a progress bar, dots, arrows and swipe.
// It stops while the reader hovers, focuses or has paused it, and never moves by itself for people who prefer reduced motion.
(function () {
  const box = document.querySelector(".fact-carousel");
  if (!box) return;
  const track = document.getElementById("fact-track"), slides = Array.from(track.children);
  const dotsBox = document.getElementById("fact-dots"), bar = document.getElementById("fact-bar");
  const count = document.getElementById("fact-count"), pauseBtn = document.getElementById("fact-pause");
  const DURATION = 7000, still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  let i = 0, paused = still, hold = false, start = 0, elapsed = 0, raf = 0;

  const dots = slides.map((_, k) => {
    const b = document.createElement("button");
    b.type = "button"; b.setAttribute("role", "tab"); b.setAttribute("aria-label", `Fact ${k + 1}`);
    b.addEventListener("click", () => go(k, true));
    dotsBox.appendChild(b);
    return b;
  });

  function go(k, byUser) {
    i = (k + slides.length) % slides.length;
    track.style.transform = `translateX(${-100 * i}%)`;
    slides.forEach((s, n) => { s.setAttribute("aria-hidden", String(n !== i)); s.querySelectorAll("a").forEach((a) => (a.tabIndex = n === i ? 0 : -1)); });
    dots.forEach((d, n) => d.setAttribute("aria-selected", String(n === i)));
    count.textContent = `${i + 1} / ${slides.length}`;
    track.setAttribute("aria-live", byUser ? "polite" : "off");
    elapsed = 0; start = performance.now();
  }

  function tick(now) {
    if (!paused && !hold) {
      elapsed += now - start;
      if (elapsed >= DURATION) go(i + 1, false);
    }
    start = now;
    bar.style.width = `${Math.min(100, (100 * elapsed) / DURATION)}%`;
    raf = requestAnimationFrame(tick);
  }

  const setPaused = (p) => { paused = p; pauseBtn.textContent = p ? "Play" : "Pause"; pauseBtn.setAttribute("aria-pressed", String(p)); };
  pauseBtn.addEventListener("click", () => setPaused(!paused));
  document.getElementById("fact-prev").addEventListener("click", () => go(i - 1, true));
  document.getElementById("fact-next").addEventListener("click", () => go(i + 1, true));
  box.addEventListener("mouseenter", () => (hold = true));
  box.addEventListener("mouseleave", () => (hold = false));
  box.addEventListener("focusin", () => (hold = true));
  box.addEventListener("focusout", () => (hold = false));
  box.addEventListener("keydown", (e) => {
    if (e.key === "ArrowRight") { go(i + 1, true); e.preventDefault(); }
    if (e.key === "ArrowLeft") { go(i - 1, true); e.preventDefault(); }
  });
  // Swipe on touch screens.
  let x0 = null;
  track.addEventListener("pointerdown", (e) => { x0 = e.clientX; });
  track.addEventListener("pointerup", (e) => {
    if (x0 === null) return;
    const dx = e.clientX - x0; x0 = null;
    if (Math.abs(dx) > 40) go(i + (dx < 0 ? 1 : -1), true);
  });

  setPaused(paused);
  go(0, false);
  raf = requestAnimationFrame(tick);
})();
