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

  /* The gauge reads the same depths as the tags. Each zone's depth tag is an
     anchor; between two anchors the depth is interpolated, so the readout
     shows a tag's own depth as that tag passes the reading line. Crossing into
     a new zone shows its name beside the gauge for a moment. */

  function zoneName(zone) {
    const label = $(".depth-tag span:last-child", zone);
    if (!label) return "";
    return label.textContent.split("/")[0].trim();
  }

  function initDepthGauge() {
    const gauge = $(".depth-gauge");
    const zones = $all("[data-depth]");
    if (!gauge || !zones.length) return;
    const readout = $("output", gauge);
    const ata = $(".gauge-ata", gauge);
    const deepest = Math.max(...zones.map(z => Number(z.dataset.depth)));
    const sign = document.createElement("span");
    sign.className = "gauge-zone";
    gauge.append(sign);
    let frame, alarm, signTimer, anchors = [];
    let last = { depth: 0, time: performance.now() };
    let shown = null;

    function locate() {
      anchors = zones
        .map(zone => {
          const mark = $(".depth-tag", zone) || zone;
          return {
            zone,
            depth: Number(zone.dataset.depth),
            y: mark.getBoundingClientRect().top + window.scrollY,
          };
        })
        .sort((a, b) => a.y - b.y);
    }

    function measure() {
      const line = window.scrollY + innerHeight * 0.32;
      if (window.scrollY <= 1) return { depth: anchors[0].depth, at: anchors[0] };
      if (window.scrollY + innerHeight >= document.documentElement.scrollHeight - 2) {
        return { depth: deepest, at: anchors[anchors.length - 1] };
      }
      let at = anchors[0];
      let depth = at.depth;
      for (let i = 0; i < anchors.length; i += 1) {
        const here = anchors[i];
        if (line < here.y) break;
        at = here;
        const next = anchors[i + 1];
        depth = next
          ? here.depth + (next.depth - here.depth) * Math.min(1, (line - here.y) / Math.max(1, next.y - here.y))
          : here.depth;
      }
      return { depth, at };
    }

    function announce(at) {
      if (shown === at.zone) return;
      const first = shown === null;
      shown = at.zone;
      if (first) return;
      const name = zoneName(at.zone);
      sign.textContent = name ? `${String(at.depth).padStart(2, "0")} m · ${name}` : `${String(at.depth).padStart(2, "0")} m`;
      gauge.classList.remove("is-new-zone");
      void gauge.offsetWidth;
      gauge.classList.add("is-new-zone");
      window.clearTimeout(signTimer);
      signTimer = window.setTimeout(() => gauge.classList.remove("is-new-zone"), 2600);
    }

    function draw() {
      frame = null;
      const { depth, at } = measure();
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
      announce(at);
    }

    function update() {
      if (!frame) frame = requestAnimationFrame(draw);
    }
    function relocate() {
      locate();
      update();
    }
    locate();
    window.addEventListener("scroll", update, { passive: true });
    window.addEventListener("resize", relocate);
    window.addEventListener("load", relocate);
    window.addEventListener("scubadive:layout", relocate);
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(relocate);
    draw();
  }

  /* Sonar: when a section comes into view, its depth tag pings, its rule
     draws in and its depth counts up from the zone above. */

  function countUp(value, from, to) {
    const start = performance.now();
    const length = 700;
    function step(now) {
      const t = Math.min(1, (now - start) / length);
      const eased = 1 - Math.pow(1 - t, 3);
      value.textContent = `${String(Math.round(from + (to - from) * eased)).padStart(2, "0")} m`;
      if (t < 1) requestAnimationFrame(step);
    }
    requestAnimationFrame(step);
  }

  function initSonar() {
    const zones = $all("[data-depth]");
    if (!zones.length || !("IntersectionObserver" in window)) return;
    const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const order = zones
      .map(zone => Number(zone.dataset.depth))
      .sort((a, b) => a - b);
    root.classList.add("has-sonar");
    const observer = new IntersectionObserver(entries => {
      entries.forEach(entry => {
        if (!entry.isIntersecting) return;
        const zone = entry.target;
        zone.classList.add("is-sounded");
        observer.unobserve(zone);
        const value = $(".depth-tag .depth-value", zone);
        const depth = Number(zone.dataset.depth);
        const above = order.filter(d => d < depth).pop();
        if (value && !still && above !== undefined) countUp(value, above, depth);
      });
    }, { rootMargin: "0px 0px -30% 0px" });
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

  /* Sea life changes with depth: a school of small fish at the surface,
     reef fish in the shallows, a turtle and a mid-water school further down,
     then jellyfish, lanternfish and an anglerfish in the dark. Every sprite
     is drawn here, faces right and swims behind the content. Skipped when
     reduced motion is requested; layers pause while out of view. */

  const SPRITES = {
    minnow: {
      box: "0 0 40 16",
      body: '<path class="fin tail" d="M11 8 1.5 2.5 3.5 8 1.5 13.5Z"/><path d="M38 8C32 2.5 19 1.5 10 8 19 14.5 32 13.5 38 8Z"/><path class="belly" d="M36 9C30 12.5 20 13 12 9 20 11 30 11 36 9Z"/><path class="stripe" d="M14 7.6C20 6.4 28 6.4 35 7.6"/><circle class="eye" cx="32.5" cy="7" r="1.1"/>',
    },
    reef: {
      box: "0 0 50 34",
      body: '<path class="fin tail" d="M12 17 1 6.5Q4.5 17 1 27.5Z"/><path class="fin" d="M20 8C23 1.5 33 1 37 6.5Z"/><path d="M46 17C42 5.5 28 2.5 17 8.5 12.5 11 11 14 11 17 11 20 12.5 23 17 25.5 28 31.5 42 28.5 46 17Z"/><path class="band" d="M24 6.5C21 13 21 21 24 28.5L29 29.5C26 21 26 13 29 4.5Z"/><path class="belly" d="M44 19C40 26 28 29 17 24 27 26 38 25 44 19Z"/><path class="fin" d="M28 24 24 31 33 27Z"/><circle class="eye" cx="38.5" cy="14" r="1.6"/>',
    },
    tang: {
      box: "0 0 46 30",
      body: '<path class="fin tail" d="M11 15 2 6 5 15 2 24Z"/><path class="fin" d="M16 6Q28 -1 38 6Z M16 24Q28 31 38 24Z"/><path d="M44 15C40 5 24 3 14 9 11 11 10 13 10 15 10 17 11 19 14 21 24 27 40 25 44 15Z"/><path class="belly" d="M42 17C38 22 26 24 15 20 25 22 36 21 42 17Z"/><circle class="eye" cx="37" cy="12.5" r="1.4"/>',
    },
    ray: {
      box: "0 0 120 60",
      body: '<path class="fin tail" d="M24 30 0 29 0 31Z"/><path d="M104 30C98 22 88 18 78 16 64 4 46 2 34 4 52 12 58 20 60 26L44 30 60 34C58 40 52 48 34 56 46 58 64 56 78 44 88 42 98 38 104 30Z"/><path class="belly" d="M98 32C90 38 80 40 70 39 80 37 90 35 98 32Z"/><path class="fin" d="M104 30 112 25 109 30 112 35Z"/>',
    },
    turtle: {
      box: "0 0 84 52",
      body: '<path class="fin flipper" d="M48 16Q60 -1 74 5 62 12 54 21Z"/><path class="fin flipper back" d="M48 36Q60 52 72 47 61 40 54 31Z"/><path class="fin" d="M22 17Q12 8 7 12 13 17 22 21Z M22 35Q12 44 7 40 13 35 22 31Z"/><ellipse cx="70" cy="25" rx="9" ry="6.5"/><ellipse cx="40" cy="26" rx="24" ry="15.5"/><path class="shell" d="M34 20H46L51 26 46 32H34L29 26ZM34 20 30 13M46 20 50 13M34 32 30 39M46 32 50 39M29 26H18M51 26H62"/><circle class="eye" cx="74" cy="23" r="1.3"/>',
    },
    jelly: {
      box: "0 0 40 64",
      body: '<g class="tentacles"><path d="M10 21C7 32 13 41 9 54M16 22C14 36 19 44 15 60M24 22C26 36 21 44 25 60M30 21C33 32 27 41 31 54"/></g><path class="bell" d="M3 21C3 5 37 5 37 21 31 18 26 23 20 20 14 23 9 18 3 21Z"/>',
    },
    lantern: {
      box: "0 0 44 18",
      body: '<path class="fin tail" d="M12 9 1.5 3 3.5 9 1.5 15Z"/><path d="M42 9C36 2.5 21 1.5 11 9 21 16.5 36 15.5 42 9Z"/><g class="lights"><circle cx="18" cy="12" r="1"/><circle cx="23" cy="12.8" r="1"/><circle cx="28" cy="12.8" r="1"/><circle cx="33" cy="12" r="1"/><circle cx="36.5" cy="6" r="1.3"/></g>',
    },
    angler: {
      box: "0 0 96 64",
      body: '<path class="lure-line" d="M60 16Q66 0 82 5"/><path class="fin tail" d="M20 34 4 21 8 34 4 47Z"/><path class="fin" d="M34 17Q40 9 50 13Z"/><path d="M74 34C74 15 51 9 33 17 23 22 18 29 18 34 18 41 24 48 34 52 51 59 74 53 74 34Z"/><path class="jaw" d="M74 30 88 26 82 34 89 41 73 40Z"/><path class="teeth" d="M75 31 78 35 80 31 83 36M75 39 78 36 81 39"/><circle class="eye" cx="62" cy="27" r="2"/><circle class="lure" cx="82" cy="6" r="3.4"/>',
    },
  };

  /* Per zone: what lives there. school = fish swimming as one group. */
  const SEA = {
    0: [
      { kind: "minnow", school: 12, size: 22, y: [12, 40] },
      { kind: "minnow", school: 7, size: 18, y: [58, 82], left: true },
      { kind: "minnow", school: 5, size: 14, y: [44, 56], far: true },
    ],
    5: [
      { kind: "reef", size: 44, y: [18, 36], tint: "coral" },
      { kind: "reef", size: 34, y: [62, 82], left: true, tint: "gold" },
      { kind: "tang", size: 36, y: [40, 52], tint: "blue" },
      { kind: "tang", size: 26, y: [70, 88], left: true, tint: "blue", far: true },
      { kind: "minnow", school: 8, size: 18, y: [44, 58] },
    ],
    10: [
      { kind: "turtle", size: 96, y: [30, 64], slow: true },
      { kind: "minnow", school: 9, size: 20, y: [12, 26], left: true, tint: "deep", far: true },
    ],
    18: [
      { kind: "minnow", school: 14, size: 30, y: [20, 60], left: true, tint: "deep" },
      { kind: "ray", size: 150, y: [66, 84], slow: true },
    ],
    25: [
      { kind: "jelly", size: 40, x: 8 }, { kind: "jelly", size: 28, x: 88 }, { kind: "jelly", size: 20, x: 64 },
      { kind: "lantern", school: 6, size: 26, y: [60, 84] },
    ],
    32: [
      { kind: "lantern", school: 7, size: 28, y: [14, 34], left: true },
      { kind: "lantern", school: 4, size: 20, y: [70, 86], far: true },
      { kind: "jelly", size: 34, x: 52 },
    ],
    40: [
      { kind: "angler", size: 104, y: [46, 72], slow: true },
      { kind: "lantern", school: 5, size: 24, y: [12, 26], left: true },
      { kind: "lantern", school: 3, size: 18, y: [80, 90], far: true },
    ],
  };

  function sprite(kind, size) {
    const spec = SPRITES[kind];
    const [, , w, h] = spec.box.split(" ").map(Number);
    return `<svg class="critter ${kind}" viewBox="${spec.box}" width="${size}" height="${((size * h) / w).toFixed(1)}" aria-hidden="true" focusable="false">${spec.body}</svg>`;
  }

  function initSeaLife() {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    let seed = 41;
    const random = () => {
      seed = (seed * 16807) % 2147483647;
      return (seed - 1) / 2147483646;
    };
    const between = ([low, high]) => low + random() * (high - low);
    const layers = [];
    $all("[data-depth]").forEach(zone => {
      const plan = SEA[zone.dataset.depth];
      if (!plan) return;
      const layer = document.createElement("div");
      layer.className = "sealife";
      layer.setAttribute("aria-hidden", "true");
      plan.forEach(item => {
        if (item.kind === "jelly") {
          const jelly = document.createElement("span");
          jelly.className = "drifter";
          jelly.style.setProperty("--x", `${item.x}%`);
          jelly.style.setProperty("--d", `${(38 + random() * 18).toFixed(1)}s`);
          jelly.style.setProperty("--delay", `${(-random() * 40).toFixed(1)}s`);
          jelly.innerHTML = sprite("jelly", item.size);
          layer.append(jelly);
          return;
        }
        const swimmer = document.createElement("span");
        swimmer.className = `swimmer${item.left ? " to-left" : ""}${item.far ? " far" : ""}${item.tint ? ` tint-${item.tint}` : ""}`;
        swimmer.style.setProperty("--y", `${between(item.y).toFixed(1)}%`);
        const pace = (item.slow ? 70 : item.school ? 44 : 52) * (item.far ? 1.5 : 1);
        swimmer.style.setProperty("--d", `${(pace + random() * 18).toFixed(1)}s`);
        swimmer.style.setProperty("--delay", `${(-random() * pace).toFixed(1)}s`);
        const count = item.school || 1;
        let fish = "";
        for (let i = 0; i < count; i += 1) {
          const dx = count > 1 ? (random() * 2.6 * item.size).toFixed(0) : 0;
          const dy = count > 1 ? ((random() - 0.5) * 1.6 * item.size).toFixed(0) : 0;
          const bob = (2.4 + random() * 1.8).toFixed(2);
          fish += `<span class="fish" style="--dx:${dx}px;--dy:${dy}px;--bob:${bob}s;--lag:${(-random() * 3).toFixed(2)}s">${sprite(item.kind, (item.size * (0.85 + random() * 0.3)).toFixed(0))}</span>`;
        }
        swimmer.innerHTML = fish;
        layer.append(swimmer);
      });
      zone.prepend(layer);
      layers.push(layer);
    });
    pauseOutOfView(layers);
  }

  /* Light rays: every zone above the inside section gets a slice of one ray
     fan. Brightness falls with page depth and reaches zero at the inside
     section, so slices meet without a seam. The rays stay (still) when
     reduced motion is requested. */

  function initRays() {
    const zones = $all("[data-depth]").filter(zone => Number(zone.dataset.depth) < 25);
    if (!zones.length) return;
    const layers = zones.map(zone => {
      const layer = document.createElement("div");
      layer.className = "rays";
      layer.setAttribute("aria-hidden", "true");
      layer.innerHTML = '<i class="soft"></i><i class="main"></i><i class="fine"></i>';
      zone.prepend(layer);
      return layer;
    });
    const surface = document.createElement("div");
    surface.className = "undersurface";
    surface.setAttribute("aria-hidden", "true");
    surface.innerHTML = '<div class="plane"><i></i><i></i></div>';
    zones[0].prepend(surface);
    const floor = $("#inside") || zones.at(-1).nextElementSibling;
    function place() {
      const end = floor ? floor.getBoundingClientRect().top + scrollY : document.body.scrollHeight;
      const light = y => Math.max(0, 1 - y / end) ** 1.5;
      const sunX = -innerWidth * 0.12;
      const sunY = -innerHeight * 0.5;
      layers.forEach(layer => {
        const zone = layer.parentElement;
        const top = zone.getBoundingClientRect().top + scrollY;
        const height = zone.offsetHeight;
        layer.style.setProperty("--ray-a", light(top).toFixed(3));
        layer.style.setProperty("--ray-m", light(top + height / 2).toFixed(3));
        layer.style.setProperty("--ray-b", light(top + height).toFixed(3));
        layer.style.setProperty("--sun-x", `${sunX.toFixed(0)}px`);
        layer.style.setProperty("--sun-y", `${(sunY - top).toFixed(0)}px`);
      });
    }
    let frame;
    const schedule = () => {
      if (!frame) frame = requestAnimationFrame(() => { frame = null; place(); });
    };
    place();
    window.addEventListener("resize", schedule);
    document.fonts?.ready.then(schedule);
    if ("ResizeObserver" in window) new ResizeObserver(schedule).observe(document.body);
    /* Not paused out of view: every slice must keep the same swing phase or
       the rays would break at section edges. Transforms are cheap. */
    requestAnimationFrame(lockToSwell);
  }

  /* One clock for the water: start every surf, ray and ripple animation at
     the same moment, so each ray set stays in step with the swell it follows
     and the ray slices stay aligned at section edges. */

  function lockToSwell() {
    if (!document.getAnimations) return;
    document.getAnimations().forEach(animation => {
      const target = animation.effect && animation.effect.target;
      if (target && target.closest && target.closest(".surf, .rays, .undersurface")) animation.startTime = 0;
    });
  }

  function pauseOutOfView(layers) {
    if (!("IntersectionObserver" in window)) return;
    const watcher = new IntersectionObserver(entries => {
      entries.forEach(entry => entry.target.classList.toggle("is-resting", !entry.isIntersecting));
    });
    layers.forEach(layer => watcher.observe(layer));
  }

  /* Holds: the deeper the dive, the longer each section stays on screen.
     A held part pins in the middle of the screen while you keep scrolling,
     and the scroll position plays its content: the command groups page
     through, the loop stages light one by one, the ledger rows light up and
     the figures count, the wiki groups arrive. Hold length grows with
     depth. Scrolling back up plays it backwards. A part is held only when it
     fits on the screen, so tall content and phones scroll normally. */

  const HOLDS = [
    { zone: "#language", parts: [".section-head", ".lang-grid"], extra: 1.1, play: playLanguage },
    { zone: "#inside", parts: [".section-head", ".loop-figure"], extra: 1.3, play: playLoop },
    { zone: "#evidence", parts: [".section-head", ".evidence-grid"], extra: 1.5, play: playEvidence },
    { zone: "#wiki", parts: [".section-head", ".wiki-grid"], extra: 1.0, play: playWiki },
  ];

  function playLanguage(stage, p) {
    const tabs = $all('[role="tab"]', stage);
    if (!tabs.length) return;
    const i = Math.min(tabs.length - 1, Math.floor(p * tabs.length));
    if (stage.dataset.step !== String(i)) {
      stage.dataset.step = String(i);
      if (tabs[i].getAttribute("aria-selected") !== "true") tabs[i].click();
    }
  }

  function playLoop(stage, p) {
    const loop = $(".loop-figure", stage);
    const items = $all("li", stage);
    loop.style.setProperty("--draw", Math.min(1, p * 1.15).toFixed(3));
    const active = Math.min(items.length - 1, Math.floor(p * items.length));
    items.forEach((li, i) => {
      li.classList.toggle("is-lit", i <= active);
      li.classList.toggle("is-active", i === active);
    });
  }

  function playEvidence(stage, p) {
    const rows = $all(".identity-ledger > div", stage);
    const lit = Math.ceil(Math.min(1, p * 1.4) * rows.length);
    rows.forEach((row, i) => row.classList.toggle("is-on", i < lit));
    $all(".figure", stage).forEach((figure, i) => {
      const value = $(".value", figure);
      const text = value.dataset.final || value.textContent.trim();
      value.dataset.final = text;
      const target = Number(text.replace(/,/g, ""));
      if (!Number.isFinite(target)) return;
      const t = Math.max(0, Math.min(1, (p - 0.15 - i * 0.12) / 0.45));
      const n = Math.round(target * (1 - Math.pow(1 - t, 3)));
      value.textContent = t >= 1 ? text : text.includes(",") ? n.toLocaleString("en-US") : String(n);
      figure.classList.toggle("is-on", t > 0);
    });
  }

  function playWiki(stage, p) {
    const groups = $all(".wiki-group", stage);
    const lit = Math.ceil(Math.min(1, p * 1.25) * groups.length);
    groups.forEach((group, i) => group.classList.toggle("is-on", i < lit));
  }

  function initHolds() {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const holds = [];
    HOLDS.forEach(spec => {
      const zone = $(spec.zone);
      const container = zone && $(":scope > .container", zone);
      const parts = container ? spec.parts.map(sel => $(`:scope > ${sel}`, container)) : [];
      if (!parts.length || parts.some(part => !part)) return;
      const track = document.createElement("div");
      track.className = "hold-track";
      const stage = document.createElement("div");
      stage.className = "hold-stage";
      const meter = document.createElement("span");
      meter.className = "hold-meter";
      meter.setAttribute("aria-hidden", "true");
      parts[0].before(track);
      track.append(stage);
      parts.forEach(part => stage.append(part));
      stage.append(meter);
      holds.push({ ...spec, zone, track, stage, head: parts[0], on: false });
    });
    if (!holds.length) return;

    /* Command groups differ in length; reserve the tallest so the stage
       does not jump while the groups page through. */
    const panels = $all(".grammar-panel");
    if (panels.length) {
      const shown = panels.find(panel => !panel.hidden);
      let tallest = 0;
      panels.forEach(panel => {
        const was = panel.hidden;
        panel.hidden = false;
        tallest = Math.max(tallest, panel.offsetHeight);
        panel.hidden = was;
      });
      if (shown) shown.hidden = false;
      panels[0].parentElement.style.setProperty("--panel-min", `${tallest}px`);
      panels[0].parentElement.classList.add("has-panel-min");
    }

    function layout() {
      const h = window.innerHeight;
      const wide = window.innerWidth >= 700;
      holds.forEach(hold => {
        /* Hold heading and content together when they fit; otherwise hold
           the content alone and let the heading scroll past first. */
        const head = hold.head;
        if (head.parentElement !== hold.stage) hold.stage.prepend(head);
        hold.track.style.height = "";
        let height = hold.stage.offsetHeight;
        if (height > h - 48) {
          hold.track.before(head);
          height = hold.stage.offsetHeight;
        }
        hold.on = wide && height <= h - 48;
        hold.zone.classList.toggle("is-held", hold.on);
        if (!hold.on) {
          if (head.parentElement !== hold.stage) hold.stage.prepend(head);
          hold.stage.style.top = "";
          return;
        }
        hold.span = Math.round(h * hold.extra);
        hold.top = Math.max(24, Math.round((h - height) / 2));
        hold.track.style.height = `${height + hold.span}px`;
        hold.stage.style.top = `${hold.top}px`;
      });
      window.dispatchEvent(new Event("scubadive:layout"));
    }

    let frame = null;
    function update() {
      frame = null;
      holds.forEach(hold => {
        if (!hold.on) return;
        const r = hold.track.getBoundingClientRect();
        const p = Math.max(0, Math.min(1, (hold.top - r.top) / hold.span));
        hold.stage.style.setProperty("--hold", p.toFixed(3));
        hold.play(hold.stage, p);
      });
    }
    const schedule = () => {
      if (!frame) frame = requestAnimationFrame(update);
    };

    layout();
    update();
    let resizeFrame = null;
    window.addEventListener("resize", () => {
      if (!resizeFrame) resizeFrame = requestAnimationFrame(() => { resizeFrame = null; layout(); update(); });
    });
    document.fonts?.ready.then(() => { layout(); update(); });
    window.addEventListener("scroll", schedule, { passive: true });
  }

  /* Scroll reveal: below the top of the page, each section comes in as you
     reach it, and goes back as you scroll up past it, so the page reads the
     same in both directions. Two-column parts slide in from their own side:
     the left column from the left, the right column from the right. Lists
     arrive one item after another, the module bars fill and the evidence
     figures count up each time they come in. Nothing is hidden without the
     script or when reduced motion is requested. */

  const REVEAL = [
    [".section .section-head > div > *", "left"],
    [".section .section-head > p", "right"],
    [".run-index li", "left"],
    [".run-step", "right"],
    [".outcomes li", "right"],
    [".limits > div", "left"],
    [".grammar-note", "left"],
    [".grammar-tabs", "right"],
    [".grammar-panel:not([hidden])", "right"],
    [".loop-figure li", "up"],
    [".loop-figure figcaption", "up"],
    [".fixture-note", "up"],
    [".module-table tbody tr", "row"],
    [".identity-ledger > div", "left"],
    [".evidence-link", "left"],
    [".figure", "right"],
    [".evidence-meta", "right"],
    [".wiki-group h3", "up"],
    [".wiki-group li", "up"],
  ];

  function countFigure(figure) {
    if (figure.closest(".is-held")) return;
    const value = $(".value", figure);
    if (!value || value.dataset.counting) return;
    const text = value.dataset.final || value.textContent.trim();
    value.dataset.final = text;
    const target = Number(text.replace(/,/g, ""));
    if (!Number.isFinite(target) || target === 0) return;
    value.dataset.counting = "1";
    const grouped = text.includes(",");
    const start = performance.now();
    const length = Math.min(1400, 500 + target / 6);
    function step(now) {
      if (!figure.classList.contains("is-in")) {
        delete value.dataset.counting;
        value.textContent = text;
        return;
      }
      const t = Math.min(1, (now - start) / length);
      const n = Math.round(target * (1 - Math.pow(1 - t, 3)));
      value.textContent = grouped ? n.toLocaleString("en-US") : String(n);
      if (t < 1) requestAnimationFrame(step);
      else {
        value.textContent = text;
        delete value.dataset.counting;
      }
    }
    requestAnimationFrame(step);
  }

  function initReveal() {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    if (!("IntersectionObserver" in window)) return;
    const items = [];
    REVEAL.forEach(([selector, side]) => {
      const found = $all(selector).filter(el => !el.closest("[hidden]"));
      const counts = new Map();
      found.forEach(el => {
        const group = el.parentElement;
        const i = counts.get(group) || 0;
        counts.set(group, i + 1);
        el.style.setProperty("--i", String(Math.min(i, 12)));
        el.dataset.from = side;
        el.classList.add("reveal");
        items.push(el);
      });
    });
    if (!items.length) return;
    root.classList.add("has-reveal");
    const observer = new IntersectionObserver(entries => {
      entries.forEach(entry => {
        const el = entry.target;
        if (entry.isIntersecting) {
          el.classList.add("is-in");
          if (el.classList.contains("figure")) countFigure(el);
        } else if (entry.boundingClientRect.top > 0) {
          /* Left through the bottom edge: the reader scrolled back up past
             it, so it slides back out and plays again on the way down.
             Items that leave through the top stay in place. */
          el.classList.remove("is-in");
        }
      });
    }, { rootMargin: "0px 0px -8% 0px" });
    items.forEach(el => observer.observe(el));
    initScrub();
  }

  /* Scroll-linked parts: they follow the scroll position itself, in both
     directions, instead of playing once.
     - The loop figure draws its dashed track and lights each stage as the
       figure crosses the screen.
     - The Get started index marks the step you are reading and fills its
       rail as you go through the steps.
     - Each section heading drifts a little slower than the page, so the
       depth tags read as a layer above the text.
     One passive scroll listener, at most one update per frame, and only
     custom properties and classes change. */

  function initScrub() {
    const vh = () => window.innerHeight || 1;
    const clamp = n => Math.max(0, Math.min(1, n));
    const loop = $(".loop-figure");
    const loopItems = loop ? $all("li", loop) : [];
    const index = $(".run-index");
    const indexItems = index ? $all("li", index) : [];
    const steps = $all(".run-step");
    const runSteps = $(".run-steps");
    const heads = $all(".section .section-head");
    let frame = null;

    function update() {
      frame = null;
      const h = vh();
      if (loop && !loop.closest(".is-held")) {
        const r = loop.getBoundingClientRect();
        const p = clamp((h * 0.85 - r.top) / (h * 0.5));
        loop.style.setProperty("--draw", p.toFixed(3));
        loopItems.forEach((li, i) => li.classList.toggle("is-lit", p >= (i + 0.5) / loopItems.length));
      }
      if (index && runSteps) {
        let current = -1;
        steps.forEach((step, i) => {
          if (step.getBoundingClientRect().top < h * 0.5) current = i;
        });
        indexItems.forEach((li, i) => li.classList.toggle("is-current", i === current));
        /* The rail fills down to the marker of the step you are reading. */
        const li = indexItems[current];
        const fill = li ? (li.offsetTop + li.offsetHeight / 2) / Math.max(1, index.clientHeight) : 0;
        index.style.setProperty("--progress", clamp(fill).toFixed(3));
      }
      heads.forEach(head => {
        if (head.closest(".is-held")) {
          head.style.removeProperty("--drift-y");
          return;
        }
        const r = head.getBoundingClientRect();
        if (r.bottom < -100 || r.top > h + 100) return;
        head.style.setProperty("--drift-y", `${((r.top + r.height / 2 - h / 2) * -0.08).toFixed(1)}px`);
      });
    }

    const schedule = () => {
      if (!frame) frame = requestAnimationFrame(update);
    };
    window.addEventListener("scroll", schedule, { passive: true });
    window.addEventListener("resize", schedule);
    root.classList.add("has-scrub");
    update();
  }

  function init() {
    initTheme();
    initDepthGauge();
    initSonar();
    initBubbles();
    initRays();
    initSeaLife();
    initHolds();
    initReveal();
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
