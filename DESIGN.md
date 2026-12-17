# Design direction: field manual for a screen agent

Direction for the project site under `site/`, built by `tools/build_site.py`.
The headline is “Give your AI a desktop.” The illustration answers why:
export a report, find a tool without clicking, or test that Cancel works.
The site replays Python memory events against an illustrated editor. Its
Documents folder is part of the example. No model runs in the browser.

## Reading

Reading this as: open-source systems project page for engineers and
design-minded developers, in an editorial field-manual / capture-frame visual
language, dial ENERGY 3 / RHYTHM 3 / MOTION 2.

## Identity and personality

- **Mood:** precise, warm, a little print-shop. Technical without terminal
  costume.
- **Audience:** engineers who want to read the contract and run it locally.
- **One idea per screen:** the hero pairs one oversized editorial title with a
  working command bench. Later sections alternate dense reference, inverted
  evidence ledger, and a numbered run path.

## Palette (2 core + 1 accent, neutrals excluded)

- **Paper and ink (light):** `#F3EDE2` page, `#17130E` text, `#FAF6EE` raised
  paper. Chosen for a printed field-manual feel rather than a white SaaS page.
- **Night capture (dark):** `#10171A` page, `#F3EDE2` text. Slate menus, a dark
  editor and a moonlit ocean keep the illustration in the same palette.
- **Vermilion accent:** `#B92E0C` on paper, `#FF6B45` on night. It appears only
  on the title's cursor mark, the active bench state, link hover/focus, the
  annotations in the editor, and the primary control. Chosen as the
  classic capture/cursor annotation color.
- **Inverted ledger:** the evidence section uses dark ink in paper mode and
  a lighter slate in night mode, without a full white flash.
- **Viewport:** a dark desktop with a cream report, a coral reef illustration,
  menus and a Documents folder. The same report stays visible across tasks.

## Typography

- **Fraunces (display):** high-contrast variable serif with optical sizing for
  section titles and the hero. It gives the manual an authored voice and is not
  a default model grotesk. Used upright only, never an italic word inside a
  roman heading.
- **Instrument Sans (body and UI):** a slightly condensed humanist without
  being the usual Inter/Geist pick. Carries prose, nav, buttons, and captions.
- **IBM Plex Mono (commands only):** commands are literal input, so monospace
  earns its place on the tape, code blocks, and field values. Never used for
  headings or as a background aesthetic.

## Composition and motif

- **Identity motif:** the coordinate reticle. The homepage and share card use
  the same editable illustration of a reef survey and its File menu.
- **Hero:** title and actions on the left, replay on the right. The primary
  action links to the scroll walkthrough. Get started leads to a copyable
  memory example.
- **Walkthrough:** keep the simulated editor in view while four beats follow
  File, PDF, Save and Documents. The chart contours move behind the editor,
  not behind the text. The same four frames drive the HyperFrames export.
- **Language:** wide heading and narrow limits ledger above a tabbed command
  reference with a vertical manual index.
- **Inside:** follow a request from model to application. The four labels stack
  on phones so readers never have to zoom a diagram.
- **Evidence:** inverted block with the shipped-app identity ledger on the
  left and measured repository figures on the right.
- **Run:** left rail of numerals, right column of code slabs with working copy
  buttons.
- **Wiki:** single-column index of real pages grouped by guides, references,
  and source notes.
- **Footer:** one row, not a four-column template.

## Dials and motion reasons

- **ENERGY 3:** oversized title, inverted ledger, and replay carry the
  page. Accent stays rare.
- **RHYTHM 3:** every section uses a different composition (split hero,
  reference strip, diagram + table, inverted ledger, numbered path, index).
- **MOTION 2:** the three scenarios loop on load. Keep each action in view
  for 2.4 seconds and each outcome for 3.2 seconds. The format menu appears
  for 720 ms. Pause when visitors step, select a tab or reset. Never move
  keyboard focus during playback. Suspend the clock offscreen or when hidden.
  Reduced motion disables automatic playback, parallax, transitions and smooth
  scrolling. Scrolling still selects each frame. Play is always available.

## Rule reasons

- **Color:** pulled from paper, ink, and a capture-mark vermilion, with a full
  night mode.
- **Layout:** built from what each section contains: a real interactive bench,
  a real grammar, real module inventory, real evidence, real commands.
- **Typography:** three faces with distinct jobs; no face chosen by default.
- **Spacing:** a 4 px base scale with section gaps that vary by density.
- **Cards:** only the command bench and code slabs are bordered surfaces;
  sections otherwise sit on open paper with rules and whitespace.
- **Icons:** the reticle identifies Scubadive. Tool and folder icons locate
  the controls referenced in the instructions.
- **Radius:** 2 px on buttons, inputs, and code slabs; 12 px on the viewport
  frame only. No pills.
- **Shadow:** none; borders and inverted blocks carry hierarchy.
- **No background grid:** the reticle and pointer belong to the replay.
