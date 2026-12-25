/* Κριτικές: «Περισσότερα» και βελάκια. Χωρίς JavaScript φαίνεται όλο το κείμενο. */
(function () {
  var rail = document.querySelector(".rv-rail");
  if (!rail) return;
  var track = rail.querySelector(".rv-track");
  var prev = rail.querySelector(".rv-prev");
  var next = rail.querySelector(".rv-next");

  rail.querySelectorAll(".rv-more").forEach(function (b) {
    var q = b.previousElementSibling;
    q.classList.add("is-cut");
    if (q.scrollHeight <= q.clientHeight + 4) { q.classList.remove("is-cut"); return; }
    b.hidden = false;
    b.addEventListener("click", function () {
      var cut = q.classList.toggle("is-cut");
      b.textContent = cut ? b.dataset.more : b.dataset.less;
      b.setAttribute("aria-expanded", String(!cut));
    });
  });

  function update() {
    prev.hidden = track.scrollLeft <= 4;
    next.hidden = track.scrollLeft + track.clientWidth >= track.scrollWidth - 4;
  }
  function step(dir) {
    var calm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    var w = track.querySelector(".rv-card").getBoundingClientRect().width + 20;
    track.scrollBy({ left: dir * w, behavior: calm ? "auto" : "smooth" });
  }
  prev.addEventListener("click", function () { step(-1); });
  next.addEventListener("click", function () { step(1); });
  track.addEventListener("scroll", update, { passive: true });
  window.addEventListener("resize", update);
  update();
})();
