(() => {
  "use strict";

  const root = document.documentElement;

  function $(selector, scope) {
    return (scope || document).querySelector(selector);
  }

  function $all(selector, scope) {
    return Array.from((scope || document).querySelectorAll(selector));
  }

  function initTheme() {
    const toggle = $("#theme-toggle");
    const stored = (() => {
      try {
        return localStorage.getItem("scubadive-theme");
      } catch {
        return null;
      }
    })();
    const prefersNight =
      window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
    let theme = stored === "night" || stored === "light" ? stored : prefersNight ? "night" : "light";

    function apply(next, persist) {
      theme = next;
      if (theme === "night") {
        root.setAttribute("data-theme", "night");
      } else {
        root.removeAttribute("data-theme");
      }
      if (persist) {
        try {
          localStorage.setItem("scubadive-theme", theme);
        } catch {
          /* Storage can be unavailable on file:// or private mode. */
        }
      }
      if (toggle) {
        toggle.setAttribute("aria-pressed", theme === "night" ? "true" : "false");
        toggle.textContent = theme === "night" ? "Light mode" : "Dark mode";
      }
    }

    apply(theme, false);
    if (toggle) {
      toggle.addEventListener("click", () => apply(theme === "night" ? "light" : "night", true));
    }
  }

  /* Tabs */

  function wireTabs(listSelector, panelSelector, onChange) {
    const list = $(listSelector);
    if (!list) return;
    const tabs = $all('[role="tab"]', list);
    const panels = $all(panelSelector);

    let selectedIndex;
    function select(tab, focus, automatic = false) {
      selectedIndex = tabs.indexOf(tab);
      tabs.forEach((t) => {
        const selected = t === tab;
        t.setAttribute("aria-selected", selected ? "true" : "false");
        t.tabIndex = selected ? 0 : -1;
      });
      panels.forEach((p) => {
        p.hidden = p.id !== tab.getAttribute("aria-controls");
        if (!p.hidden) p.setAttribute("aria-labelledby", tab.id);
      });
      if (focus) tab.focus();
      if (onChange) onChange(tab, automatic);
    }

    tabs.forEach((tab, index) => {
      tab.addEventListener("click", () => select(tab, false));
      tab.addEventListener("keydown", (event) => {
        let nextIndex = null;
        if (event.key === "ArrowRight") nextIndex = (index + 1) % tabs.length;
        if (event.key === "ArrowLeft") nextIndex = (index - 1 + tabs.length) % tabs.length;
        if (event.key === "Home") nextIndex = 0;
        if (event.key === "End") nextIndex = tabs.length - 1;
        if (nextIndex !== null) {
          event.preventDefault();
          select(tabs[nextIndex], true);
        }
      });
    });

    const initiallySelected = tabs.find((t) => t.getAttribute("aria-selected") === "true") || tabs[0];
    if (initiallySelected) select(initiallySelected, false);
    return () => select(tabs[(selectedIndex + 1) % tabs.length], false, true);
  }

  /* Copy buttons */

  function initCopyButtons() {
    $all(".copy-btn").forEach((btn) => {
      const target = document.getElementById(btn.getAttribute("data-copy"));
      if (!target) return;
      const original = btn.textContent;
      let timer = null;

      async function copy(text) {
        if (navigator.clipboard && window.isSecureContext) {
          await navigator.clipboard.writeText(text);
          return;
        }
        const area = document.createElement("textarea");
        area.value = text;
        area.setAttribute("readonly", "");
        area.style.position = "fixed";
        area.style.opacity = "0";
        document.body.appendChild(area);
        area.select();
        try {
          if (!document.execCommand("copy")) throw new Error("Copy unavailable");
        } finally {
          area.remove();
        }
      }

      btn.addEventListener("click", async () => {
        try {
          await copy(target.textContent);
          btn.textContent = "Copied";
          btn.classList.add("is-copied");
        } catch {
          const range = document.createRange();
          range.selectNodeContents(target);
          const selection = window.getSelection();
          selection.removeAllRanges();
          selection.addRange(range);
          btn.textContent = "Copy manually";
        }
        window.clearTimeout(timer);
        timer = window.setTimeout(() => {
          btn.textContent = original;
          btn.classList.remove("is-copied");
        }, 1600);
      });
    });
  }

  function initBench() {
    const data = $("#bench-data");
    if (!data) return;
    const { scenarios } = JSON.parse(data.textContent);
    const tape = $("#bench-tape");
    const play = $("#bench-play");
    const viewport = $("#demo-viewport");
    const cursor = $(".demo-cursor", viewport);
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)");
    const status = $(".step-info");
    const bench = $("#bench");
    let scenario, index, timer, submenu;
    let playing = false;
    let visible = true;

    function setPlaying(value) {
      playing = value;
      play.textContent = value ? "Pause" : "Play";
      status.setAttribute("aria-live", value ? "off" : "polite");
      schedule();
    }

    function show(next) {
      window.clearTimeout(submenu);
      index = next;
      const step = scenario.steps[index];
      const last = index === scenario.steps.length - 1;
      const view = step?.view || "editor";
      viewport.dataset.view = view;
      if (step) {
        const [x, y] = step.pointer;
        cursor.style.transform = `translate(${x}px, ${y}px)`;
        if (view === "pdf" && playing && !reduced.matches) {
          viewport.dataset.view = "formats";
          submenu = window.setTimeout(() => { viewport.dataset.view = view; }, 720);
        }
      }
      $("#bench-command").textContent = step ? step.actions.map(a => a.command).join(" · ") : "Ready";
      $("#bench-counter").textContent = `Step ${index + 1} of ${scenario.steps.length}`;
      $("#bench-result").textContent = step?.result || "Press Play to start the walkthrough.";
      $("#bench-step").textContent = last ? "First step" : "Next step";
      $all("button", tape).forEach((button, i) => {
        button.setAttribute("aria-current", i === index ? "step" : "false");
      });
      const progress = (index + 1) / scenario.steps.length;
      viewport.style.setProperty("--progress", progress);
    }

    function schedule() {
      window.clearTimeout(timer);
      if (!playing || document.hidden || !visible) {
        window.clearTimeout(submenu);
        if (viewport.dataset.view === "formats") viewport.dataset.view = "pdf";
        return;
      }
      const last = index === scenario.steps.length - 1;
      timer = window.setTimeout(() => {
        if (last) nextScenario();
        else show(index + 1);
        schedule();
      }, last ? 3200 : 2400);
    }

    const nextScenario = wireTabs(".scenario-tabs", ".scenario-panel", (tab, automatic) => {
      if (!automatic) setPlaying(false);
      scenario = scenarios.find(s => s.id === tab.dataset.scenario);
      $("#request").textContent = scenario.prompt;
      tape.replaceChildren();
      scenario.steps.forEach((step, i) => {
        const li = document.createElement("li");
        const button = document.createElement("button");
        button.type = "button";
        button.textContent = i + 1;
        button.setAttribute("aria-label", `Step ${i + 1}: ${step.result}`);
        button.title = step.result;
        button.addEventListener("click", () => { setPlaying(false); show(i); });
        li.append(button);
        tape.append(li);
      });
      show(0);
    });
    $("#bench-step").addEventListener("click", () => {
      setPlaying(false);
      show((index + 1) % scenario.steps.length);
    });
    $("#bench-reset").addEventListener("click", () => { setPlaying(false); show(-1); });
    play.addEventListener("click", () => {
      if (!playing && (index < 0 || index === scenario.steps.length - 1)) show(0);
      setPlaying(!playing);
    });
    bench.addEventListener("focusin", event => {
      if (event.target.closest(".scenario-tabs, .tape")) setPlaying(false);
    });
    reduced.addEventListener("change", () => {
      if (reduced.matches) setPlaying(false);
    });
    document.addEventListener("visibilitychange", schedule);
    new IntersectionObserver(([entry]) => {
      if (visible === entry.isIntersecting) return;
      visible = entry.isIntersecting;
      schedule();
    }).observe(bench);
    setPlaying(!reduced.matches);
  }

  function initWalkthrough() {
    const story = $("#walkthrough");
    if (!story) return;
    const beats = $all(".story-beat", story);
    const viewport = $(".viewport", story);
    const cursor = $(".demo-cursor", viewport);
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)");
    let frame, current;

    function draw() {
      frame = null;
      const bounds = story.getBoundingClientRect();
      if (bounds.top > innerHeight || bounds.bottom < 0) return;
      const narrow = matchMedia("(max-width: 799px)").matches;
      const line = innerHeight * (narrow ? .77 : .5);
      const beat = beats.find(item => item.getBoundingClientRect().bottom > line) || beats.at(-1);
      if (beat !== current) {
        current?.removeAttribute("data-active");
        current = beat;
        beat.setAttribute("data-active", "");
        viewport.dataset.view = beat.dataset.view;
        cursor.style.transform = `translate(${beat.dataset.x}px, ${beat.dataset.y}px)`;
      }
      const travel = Math.max(1, bounds.height - innerHeight);
      const progress = Math.max(0, Math.min(1, -bounds.top / travel));
      story.style.setProperty("--drift", reduced.matches ? "0px" : `${(progress - .5) * 110}px`);
    }

    function update() {
      if (!frame) frame = requestAnimationFrame(draw);
    }
    window.addEventListener("scroll", update, { passive: true });
    window.addEventListener("resize", update);
    reduced.addEventListener("change", update);
    document.fonts.ready.then(update);
    draw();
  }

  /* Depth gauge: reads the depth of the section at the middle of the viewport
     and interpolates toward the next one. Like a real dive computer, it shows
     pressure in atmospheres and warns when you ascend too fast (scroll up
     quickly). Purely decorative. */

  function initDepthGauge() {
    const gauge = $(".depth-gauge");
    const zones = $all("[data-depth]");
    if (!gauge || !zones.length) return;
    const readout = $("output", gauge);
    const ata = $(".gauge-ata", gauge);
    const deepest = Math.max(...zones.map(z => Number(z.dataset.depth)));
    let frame, alarm;
    let last = { depth: 0, time: performance.now() };

    function measure() {
      const line = innerHeight / 2;
      let depth = 0;
      zones.forEach((zone, i) => {
        const box = zone.getBoundingClientRect();
        if (box.top > line || box.bottom <= line) return;
        const here = Number(zone.dataset.depth);
        const next = zones[i + 1] ? Number(zones[i + 1].dataset.depth) : here;
        const t = Math.max(0, Math.min(1, (line - box.top) / Math.max(1, box.height)));
        depth = here + (next - here) * t;
      });
      if (window.scrollY + innerHeight >= document.documentElement.scrollHeight - 2) depth = deepest;
      return depth;
    }

    function draw() {
      frame = null;
      const depth = measure();
      const now = performance.now();
      const seconds = Math.max(0.016, (now - last.time) / 1000);
      const ascent = (last.depth - depth) / seconds;
      last = { depth, time: now };
      if (ascent > 30 && depth > 2) {
        gauge.classList.add("is-fast");
        window.clearTimeout(alarm);
        alarm = window.setTimeout(() => gauge.classList.remove("is-fast"), 1400);
      }
      gauge.style.setProperty("--dive", (depth / deepest).toFixed(4));
      readout.textContent = `${String(Math.round(depth)).padStart(2, "0")} m`;
      if (ata) ata.textContent = `${(1 + depth / 10).toFixed(1)} ata`;
    }

    function update() {
      if (!frame) frame = requestAnimationFrame(draw);
    }
    window.addEventListener("scroll", update, { passive: true });
    window.addEventListener("resize", update);
    draw();
  }

  /* Sonar: ping each depth tag once when its section comes into view. */

  function initSonar() {
    const zones = $all("[data-depth]");
    if (!zones.length || !("IntersectionObserver" in window)) return;
    const observer = new IntersectionObserver(entries => {
      entries.forEach(entry => {
        if (!entry.isIntersecting) return;
        entry.target.classList.add("is-sounded");
        observer.unobserve(entry.target);
      });
    }, { threshold: 0.2 });
    zones.forEach(zone => observer.observe(zone));
  }

  /* Bubbles rise through the shallow and middle zones, fewer as the water
     gets deeper. Skipped when reduced motion is requested. */

  function initBubbles() {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const counts = { 0: 11, 5: 7, 10: 6, 18: 5, 25: 4, 32: 3, 40: 2 };
    let seed = 7;
    const random = () => {
      seed = (seed * 16807) % 2147483647;
      return (seed - 1) / 2147483646;
    };
    $all("[data-depth]").forEach(zone => {
      const count = counts[zone.dataset.depth] ?? 3;
      const layer = document.createElement("div");
      layer.className = "bubbles";
      layer.setAttribute("aria-hidden", "true");
      for (let i = 0; i < count; i += 1) {
        const bubble = document.createElement("span");
        const size = 4 + random() * 12;
        bubble.style.setProperty("--x", `${(random() * 96 + 2).toFixed(1)}%`);
        bubble.style.setProperty("--s", `${size.toFixed(1)}px`);
        bubble.style.setProperty("--d", `${(9 + random() * 10 + (16 - size) * 0.4).toFixed(1)}s`);
        bubble.style.setProperty("--delay", `${(-random() * 18).toFixed(1)}s`);
        bubble.style.setProperty("--sway", `${(6 + random() * 14).toFixed(0)}px`);
        layer.append(bubble);
      }
      zone.prepend(layer);
    });
  }

  function init() {
    initTheme();
    initDepthGauge();
    initSonar();
    initBubbles();
    initCopyButtons();
    initBench();
    initWalkthrough();
    wireTabs(".grammar-tabs", ".grammar-panel");
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
