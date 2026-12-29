# Visual Grammar, Spatial Metaphors & Aesthetic Presets

> Load on demand alongside your surface reference when building explanatory visuals,
> architecture hero graphics, infographics, slides, carousels, or conceptual product pages
> (`research/42-findings-universal-anti-slop-bench.md`; `SOURCE: original`).

## 1. Visual Grammar (Idea -> Spatial Metaphor)

Never default to generic boxes connected by arrows when explaining a concept, trade-off,
bottleneck, or architecture. Match the core claim to one spatial metaphor whose **geometry**
explains the relationship even if you blur the text:

| If the idea is about... | Use this spatial metaphor | Concrete shape |
|---|---|---|
| **Scale / proportion** ("X is tiny vs Y") | **Concentric Core** or **Proportional Split** | Small "Code" circle nested inside a large "Ops" ring |
| **Exclusion / disconnect** ("X lives outside Y") | **Inside vs. Outside Boundary** | Dotted boundary for "Codebase"; items floating outside |
| **Bottleneck / flow** ("1 step fast, others stall") | **Assembly Line / Track** | N stations on one continuous rail; 1 fast highlighted, others stalled |
| **Trade-off / tension** ("more X means less Y") | **2x2 Matrix** or **Balance Scale** | Speed vs. Quality quadrant plotted with real examples |
| **Before vs. after** ("old way vs new way") | **Split Mirror** | Left: tangled rework paths; Right: single direct path |
| **Hidden depth** ("what you see vs underneath") | **Iceberg / Layered Stack** | Top 15% visible demo above waterline; bottom 85% submerged foundation |
| **Sequence / simplicity** ("just 3 steps") | **Open Node Rail** | 3 nodes on a single axis — zero boxes around steps |

## 2. Explanatory Visual Physics (60/40 Rule)

- **60/40 canvas split:** Keep at least 60% of an explanatory visual as geometric shape and
  whitespace; cap slide/panel copy at ~25 words (excluding short diagram labels).
- **Blur test:** Squint or blur the rendered frame — if the shape alone does not convey
  proportion, flow, boundary, or contrast, replace the layout before styling it.
- **Direct inline data labels:** Place series names and values directly on chart lines, bars,
  or endpoints — never detach them into a separate legend box that forces eye-tennis.
- **One focal point per frame:** Remove every border, shadow, pill, eyebrow chip, and
  decorative icon that does not speed up recognition (navigation, status, or action).

## 3. Seven Aesthetic Archetypes Mapped to Verified OKLCH Themes

Pick **one** archetype per project. Every preset maps to a WCAG-verified tinted OKLCH theme
in `skills/design-craft/themes/catalog.json` (never raw `#000000`/`#ffffff` grounds, never
`#0F172A` + `#2563EB` Slate + Electric Blue, never purple/indigo/cyan AI gradients):

| Archetype | Best for | Verified `catalog.json` theme(s) | Visual physics |
|---|---|---|---|
| **Linear Minimal** | Dev tools, SaaS, ops dashboards | `graphite-linear`, `crisp-saas-light` | Tinted deep/crisp neutral surfaces, 1px hairline dividers, zero nested cards, `tabular-nums`, progressive disclosure |
| **Keynote Spatial** | Product launches, landing pages | `swiss-dark-obsidian`, `hardware-monochrome`, `gallery-paper-monochrome` | Tinted obsidian or alabaster ground, >=4x display scale (`-0.03em` tracking), generous negative space, subtle analogous focal spotlight only |
| **Swiss Editorial** | Portfolios, essays, print-led sites | `editorial-paper`, `vermilion-poster`, `gallery-paper-monochrome` | Warm archival paper + matte ink + 1 sharp accent, 1px hairlines, `0px-4px` radius, numbered index rows over card walls |
| **Technical Blueprint** | Architecture pages, technical docs | `terminal-slate-devtool`, `architectural-sand` | Schematic SVG geometry, monospace annotations, dimension/boundary lines, explicit callout brackets |
| **Data Journalism** | Analytics, finance, benchmark reports | `parchment-product`, `fintech-clarity-light` | Warm neutral canvas, muted data inks, serif headline + sans labels, proportional charts with inline labels |
| **Whiteboard Sketch** | Social carousels, human explanations | `editorial-paper` (or off-white dot-grid canvas) | Organic single-stroke geometry, restrained marker ink palette (ink + 1-2 semantic inks), zero UI chrome |
| **Tactile Interactive Lab** | Interactive portfolios, developer playgrounds, multi-lens explorers | `editorial-paper`, `hardware-monochrome`, `vermilion-poster` | Chameleon `color-mix(in oklch, ...)` chapter washes with verified `>=4.5:1` ink pairs, `preserve-3d` shelf (`data-tactile="3d"`), isometric `data-diagram` composer, `.inv` floating dock + circular `clip-path` bento menu (`references/interactive-craft.md`; `templates/tactile-showcase.html`) |

## 4. Purposeful Compositor-Only Motion Graphics

When a launch page, portfolio, or interactive explainer benefits from motion graphics, keep
every animation compositor-only (`transform`, `opacity`, `clip-path`) and gated by
`prefers-reduced-motion`:

- **Interactive spatial state:** Toggle a diagram between two real states (e.g., manual
  bottleneck vs gated rail; clean diff vs tampered receipt) using `transform`/`opacity`
  transitions (`200-280ms`, `cubic-bezier(0.23, 1, 0.32, 1)`).
- **Scroll-linked progress without JS jank:** Use CSS scroll-driven progress bars via
  `@supports (animation-timeline: scroll())` wrapped in
  `@media (prefers-reduced-motion: no-preference)`.
- **Visible at rest:** Never hide sections at `opacity: 0` without a `.js` or
  `@starting-style` guard and a `prefers-reduced-motion: reduce` override.
- **No decorative loops:** Ban infinite pulsing status dots (`animate-pulse`), bouncing
  icons, and scroll-jacking (`skills/design-craft/references/motion.md`).
