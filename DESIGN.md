# Design direction: a dive down the page

Direction for the project site under `site/`, built by `tools/build_site.py`.
The headline is “Give your AI a desktop.” The illustration answers why:
export a report, find a tool without clicking, or test that Cancel works.
The site replays Python memory events against an illustrated editor. Its
Documents folder is part of the example. No model runs in the browser.

## Reading

Reading this as: open-source systems project page for engineers and
design-minded developers, told as a single descent from the surface to the
sea floor, dial ENERGY 3 / RHYTHM 3 / MOTION 2.

## Identity and personality

- **Mood:** calm, cool and exact, like a dive computer. Technical without
  terminal costume.
- **Audience:** engineers who want to read the contract and run it locally.
- **One idea per screen:** the hero pairs one oversized title with a working
  dive-computer bench. Each later section is one depth zone, and the page gets
  darker as the reader goes down.

## Palette (2 core + 1 accent + 1 signal, neutrals excluded)

- **Water (light):** seven zones from `#F1F6F4` at the surface through
  `#CADEDD` at 25 m, then `#0E2A35`, `#0A1F28` and the `#06151C` floor.
  Text is abyss navy `#0A1B23`.
- **Water (dark):** the same descent at night, from `#0F2D39` to `#040D12`.
  Text is foam `#E4F0EE`.
- **Marker-buoy orange accent:** `#A9370A` on light water, `#FF6A2B` on dark.
  It appears only on the title's period, the selected bench scenario, the
  cursor annotations, link hover and focus, and the gauge marker. Chosen
  from the orange of a surface marker buoy.
- **Teal signal:** `#0A5A62` on light water, `#5ED6C8` on dark. Readouts only:
  depth values, step counters, command syntax and measured figures.
- **Bezel:** the bench and code slabs are always dark (`#0A1B23`), in both
  themes, like an instrument held up to the light.
- Text pairs meet WCAG AA on every zone they sit on, including accent text on
  the 25 m zone.

## Typography

- **Instrument Sans (display, body and UI):** one variable family. Titles at
  700 with tight tracking carry the voice; body at 400 to 600.
- **IBM Plex Mono (commands and readouts):** commands, depth tags, gauge
  values and table headers. Never used for headings.

## Composition and motif

- **Identity motif:** depth. Every home section carries a depth tag (`00 m`
  to `40 m`) and a `data-depth` attribute. On wide screens a fixed gauge on
  the right reads the depth of the section at the middle of the viewport.
  The waterline under the hero marks the surface.
- **Hero:** title and actions on the left, the bench on the right. The bench
  is a dark bezel with segmented scenario tabs and a teal readout strip.
- **Walkthrough (05 m):** keep the simulated editor in view while four beats
  follow File, PDF, Save and Documents. Sonar rings drift behind the editor,
  not behind the text. The same four frames drive the HyperFrames export.
- **Get started (10 m):** a left rail of steps and dark code slabs with copy
  buttons.
- **Command language (18 m):** a grid of limit readouts beside a tabbed
  command reference.
- **Inside (25 m):** the request loop drawn as a dashed dive profile, then the
  module table with a bar for each module's line count.
- **Evidence (32 m):** the first dark zone in light mode. Identity ledger on
  the left, measured figures as readout cards on the right.
- **Logbook (40 m):** the wiki index grouped by guides, topics and references.
- **Footer:** the sea floor, one row.

## Dials and motion reasons

- **ENERGY 3:** oversized title, dark bench and the descent carry the page.
  Accent stays rare.
- **RHYTHM 3:** each zone has its own layout (split hero, scroll story, step
  rail, readout grid, profile and table, ledger, index).
- **MOTION 2:** the three scenarios loop on load. Keep each action in view
  for 2.4 seconds and each outcome for 3.2 seconds. The format menu appears
  for 720 ms. Pause when visitors step, select a tab or reset. Never move
  keyboard focus during playback. Suspend the clock offscreen or when hidden.
  Reduced motion disables automatic playback, drift, transitions and smooth
  scrolling. Scrolling still selects each frame. Play is always available.

## Rule reasons

- **Color:** pulled from water at depth, a marker buoy and a dive computer's
  readout, with a full dark mode.
- **Layout:** built from what each section contains: a real interactive bench,
  a real grammar, real module inventory, real evidence, real commands.
- **Typography:** two faces with distinct jobs.
- **Spacing:** a 4 px base scale with section gaps that vary by density.
- **Cards:** the bench, code slabs, limit readouts and evidence figures are
  bordered; everything else sits on open water with rules and whitespace.
- **Icons:** the reticle identifies Scubadive. Tool and folder icons locate
  the controls referenced in the instructions.
- **Radius:** 10 px on controls and slabs, 18 px on the bench, 999 px only on
  the theme switch and the gauge.
- **Shadow:** only under the bench and the walkthrough editor, to lift the
  instrument off the water.
- **Social card:** `site/assets/og-card.png` is rendered from
  `tools/og_card.html` with `tools/render_og_card.py` (Playwright). Re-render
  it after a palette change.
