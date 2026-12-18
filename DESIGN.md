# Design direction: a dive down the page

Direction for the project site under `site/`, built by `tools/build_site.py`.
The headline is “Give your AI a desktop.” The illustration answers why:
export a report, find a tool without clicking, or test that Cancel works.
The site replays Python memory events against an illustrated editor. Its
Documents folder is part of the example. No model runs in the browser.

## Reading

Reading this as: open-source systems project page for engineers and
design-minded developers, told as a single descent from the surface to the
sea floor, dial ENERGY 4 / RHYTHM 3 / MOTION 3.

## Identity and personality

- **Mood:** calm, cool and exact, like a dive computer. Technical without
  terminal costume.
- **Audience:** engineers who want to read the contract and run it locally.
- **One idea per screen:** the hero pairs one oversized title with a working
  dive-computer bench. Each later section is one depth zone in a single water
  column. The page goes from sunlit shallows to dark water at the
  thermocline and ends on the sea floor.

## Palette (water column + 1 accent + 1 signal)

- **Water column (light):** nine stops. The shallows run from the sunlit
  surface `#EAF8F5` through `#CBECE9` to `#B0DFDD`. The thermocline at the
  top of Get started drops to `#155E6D`, then the water darkens through
  `#124F60`, `#0F4153`, `#0C3445` and `#09283A` to `#071D2A`. The floor is
  `#04131C`. Each section is a gradient from its zone's top stop to its
  bottom stop, so there are no bands.
- **Water column (dark):** a night dive, from a moonlit `#0E3140` to
  `#050E14` and a `#03090D` floor.
- **Text:** abyss navy `#082029` (muted `#23444D`) in the shallows, foam
  `#F2FAF9` (muted `#CFE7E6`) below the thermocline.
- **Accent that loses its red:** red is the first colour water absorbs. The
  accent is marker-buoy orange `#983007` in the shallows (`#FF6A2B` at
  night), amber `#FFD3A3` below the thermocline, and the blue-green of
  bioluminescence `#A8F6EA` in the logbook and on the sea floor.
- **Signal:** `#0A5A62` in the shallows, `#A8F6EA` in dark water. Readouts
  only: depth values, step counters, command syntax and measured figures.
- **Bezel:** the bench and code slabs are always dark (`#0A1B23`) with the
  orange accent, at every depth, like an instrument held up to the light.
- Text pairs meet WCAG AA on the stops they sit on. The lowest pairs are
  orange `#983007` on `#B0DFDD` (5.2:1) and amber `#FFD3A3` on `#155E6D`
  (5.3:1).

## Typography

- **Instrument Sans (display, body and UI):** one variable family. Titles at
  700 with tight tracking carry the voice; body at 400 to 600.
- **IBM Plex Mono (commands and readouts):** commands, depth tags, gauge
  values and table headers. Never used for headings.

## Composition and motif

- **Identity motif:** depth. Every home section carries a depth tag (`00 m`
  to `40 m`) and a `data-depth` attribute. The tag's sonar dot pings once
  when its section comes into view.
- **Dive computer:** on wide screens a fixed gauge on the right reads the
  depth at the middle of the viewport, with pressure in atmospheres
  (`1 + depth / 10`). Scroll up fast and it flashes “Ascend slowly”. On
  narrower screens it is a 4 px depth bar along the right edge.
- **Hero (surface):** title and actions on the left, the bench on the right.
  Light rays sway down from the surface. The waterline under the hero
  swells.
- **Walkthrough (05 m, safety stop):** keep the simulated editor in view
  while four beats follow File, PDF, Save and Documents. Sonar rings drift
  behind the editor, not behind the text. The same four frames drive the
  HyperFrames export.
- **Get started (10 m):** the thermocline. A left rail of steps and dark
  code slabs with copy buttons.
- **Command language (18 m):** a grid of limit readouts beside a tabbed
  command reference.
- **Inside (25 m):** the request loop drawn as a dashed dive profile, then the
  module table with a bar for each module's line count. Marine snow starts
  here.
- **Evidence (32 m):** identity ledger on the left, measured figures as
  readout cards on the right. Denser marine snow.
- **Logbook (40 m):** the wiki index grouped by guides, topics and references,
  with a faint bioluminescent glow.
- **Footer (sea floor):** a ridge of sand and rock rises into the logbook.
  “Ascend to the surface” returns to the top, which sets off the gauge's
  ascent warning.
- **Bubbles:** a few bubbles rise through each zone, fewer as the water gets
  deeper. The script adds them, so no-JavaScript and reduced-motion visitors
  get none.
- **Sea life:** each zone has its own animals, drawn by the script and
  swimming behind the content. A school of small fish at the surface, reef
  fish in the shallows, a sea turtle at the thermocline, a darker mid-water
  school, then jellyfish, lanternfish with glowing photophores and an
  anglerfish with a lit lure at the logbook. Layers pause offscreen. No
  JavaScript or reduced motion means no animals.
- **Arrival:** each section announces itself. The depth tag pings, its rule
  draws in and its depth counts up from the zone above. The gauge reads the
  tags' own depths and names each zone beside the instrument for a moment
  as you cross into it.
- **Scroll reveal:** below the top, headings and text rise in as you reach
  them, lists and steps arrive one after another, the module bars fill and
  the evidence figures count up. Without the script or with reduced motion,
  everything shows at once.

## Dials and motion reasons

- **ENERGY 4:** oversized title, dark bench and a full descent from light to
  dark water carry the page. Accent stays rare.
- **RHYTHM 3:** each zone has its own layout (split hero, scroll story, step
  rail, readout grid, profile and table, ledger, index).
- **MOTION 2:** the three scenarios loop on load. Keep each action in view
  for 2.4 seconds and each outcome for 3.2 seconds. The format menu appears
  for 720 ms. Pause when visitors step, select a tab or reset. Never move
  keyboard focus during playback. Suspend the clock offscreen or when hidden.
  Reduced motion disables automatic playback, drift, transitions and smooth
  scrolling. Scrolling still selects each frame. Play is always available.
- **MOTION 3, atmosphere:** rays, swell, bubbles, sea life, marine snow and
  glow are slow loops behind the content, with no pointer events. Reduced
  motion stops all of them and the script adds no bubbles or animals. The gauge, sonar and
  ascent warning are hidden from assistive technology.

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
- **Shadow:** only under the bench, the walkthrough editor and the gauge, to
  lift the instruments off the water.
- **Social card:** `site/assets/og-card.png` is rendered from
  `tools/og_card.html` with `tools/render_og_card.py` (Playwright). Re-render
  it after a palette change.
