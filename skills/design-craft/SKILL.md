---
name: design-craft
description: >
  Landing page, web app, mobile app, theme, color palette, typography, motion, or UI
  redesign: routes by surface, deals OKLCH DESIGN.md themes, and blocks AI slop
  (purple gradients, cliché copy, nested cards, stretched mobile-web layouts).
---

# Design craft (anti-slop router)

AI-generated frontends look machine-made because models collapse onto one visual mean:
pure `#000`/`#fff` or `slate-950` + indigo/purple gradients, `Inter` everywhere, eyebrow
chips over 3-card grids, fake `99.9% / 10x` claims, and stretched web pages on phones.
Our live measurement of 48 Framer templates and flagship sites plus a 20-template dual-viewport
(`1440×900` + `390×844`) component/journey/LCP audit (`research/38-findings-anti-slop-design-corpus.md`)
found only 3% of Framer templates use purple/indigo accents (0/20 in Wave 1), 59%–80% tint their
neutral grounds, and 83% use tonal shifts or hairlines instead of drop shadows — while 85% miss
`prefers-reduced-motion` and 53% blow past `2.5s` LCP from heavy hero canvases.

This skill is a **progressive-disclosure router**: lock one OKLCH Theme DNA first, load
only the matching surface reference so context stays lean, and run the deterministic slop
gate before finishing. Everything under `skills/design-craft/` is self-contained and
zero-dependency (Python stdlib + optional local Chrome CDP).

## Trigger

**Fire when:** designing, building, redesigning, styling, or polishing a landing page,
marketing website, SaaS web app, dashboard, mobile app (Expo/React Native, SwiftUI,
Jetpack Compose), color palette, typography scale, motion/animation, or `DESIGN.md`; or
when a user says a UI looks generic, templated, or like AI slop.

**Do not fire when:** the diff has no visual UI (API, CLI, SQL, worker), or only fixes
logic/tests without changing presentation. Engineering responsiveness/states/tokens are
owned by `ui-baseline`; per-component ARIA/focus semantics by `accessibility`; React
presentation/logic/domain layering by `frontend-architecture`.

## Surface router (load only one + motion)

Pick the single matching surface before writing markup and read **only** that reference:

| Surface | Read on demand | Primary concern |
|---|---|---|
| **Landing / marketing site** | `skills/design-craft/references/landing.md` | Domain restraint, fold discipline, real photos, anti-cliché copy |
| **Web app / SaaS dashboard** | `skills/design-craft/references/web-app.md` | Elevation ladders, tabular nums, dense-row invariants, `DESIGN.md` memory |
| **Mobile (Expo / React Native)** | `skills/design-craft/references/mobile-expo.md` | Native `Stack`/`NativeTabs`/`@expo/ui`, `FlashList`, Reanimated worklets |
| **Mobile (SwiftUI / Compose)** | `skills/design-craft/references/mobile-native.md` | HIG / Liquid Glass, Material 3 dynamic color, zero cross-platform costume |
| **Motion (any surface)** | `skills/design-craft/references/motion.md` | `ease-out` enters/exits, springs, compositor-only, subtraction gate |
| **Patterns & brief (on demand)** | `skills/design-craft/references/patterns.md` | Component → use-case matrix, journey blueprints, photo scrims, Mode C originality check |
| **Visuals & metaphors (on demand)** | `skills/design-craft/references/visuals.md` | 7 spatial metaphors, 60/40 blur test, inline chart labels, 7 OKLCH aesthetic presets |
| **Interactive craft & templates** | `skills/design-craft/references/interactive-craft.md` & `skills/design-craft/templates/INDEX.md` | Chameleon palettes, multi-lens explorers, `preserve-3d` objects, poster-first canvas, floating dock + bento menu |

## Zero-friction auto-inference router

For one-shot pages or visuals with no `DESIGN.md`, infer surface, archetype, and layout
silently instead of asking for a design questionnaire; render in one shot and open the reply
with a 1-line steering header (`Style: <Archetype / theme> | Structure: <Posture or metaphor>`):

| Detected context | Auto-selected archetype (`catalog.json`) | Default layout physics |
|---|---|---|
| **Dev tool / SaaS / dashboard** | **Linear Minimal** (`graphite-linear` / `crisp-saas-light`) | Hairline dividers, progressive disclosure, `tabular-nums`, inline chart labels |
| **Product launch / landing** | **Keynote Spatial** (`swiss-dark-obsidian` / `hardware-monochrome`) | >=4x display scale, negative space, 1 focal visual per fold |
| **Portfolio / editorial / essay** | **Swiss Editorial** (`editorial-paper` / `gallery-paper-monochrome`) | Warm paper, 1px hairlines, `0px-4px` radius, numbered rows over cards |
| **Architecture / tech docs** | **Technical Blueprint** (`terminal-slate-devtool` / `architectural-sand`) | Schematic SVG geometry, monospace annotations, 60/40 visual-to-text |
| **Analytics / finance / reports** | **Data Journalism** (`parchment-product` / `fintech-clarity-light`) | Proportional charts with direct inline labels (no legends) |
| **Social carousel / explainer** | **Whiteboard Sketch** or **Swiss Editorial** | 60/40 geometry + whitespace, 1 spatial metaphor per frame (`references/visuals.md`) |
| **Interactive portfolio / playground / explorer** | **Tactile Interactive Lab** (`editorial-paper` / `hardware-monochrome`) | Multi-lens data explorer, chameleon chapter washes, `preserve-3d` shelf & systems composer (`references/interactive-craft.md`) |

## Rules

1. **Lock a `DESIGN.md` Theme DNA and pre-build brief before writing UI.** On greenfield work
   (or when no `DESIGN.md` exists), first fill a brief (`100x design_taste brief new <file>`: user,
   frequency, one job, data extremes, three reference patterns, borrowing structure and never a
   company's look), then deal 3 non-slop OKLCH candidates from our 21-theme catalog via
   `100x design_theme deal`, choose one, run the Mode C originality check in `references/patterns.md`
   (borrow `<=1` major system per source; define one ownable signature move), and write `DESIGN.md`
   + `:root` tokens before building screens. Never start from raw Tailwind defaults. When the
   user wants speed or has no brand yet, skip the dealing: `100x design_theme resolve --surface
   <surface>` uses the project's `DESIGN.md` if one exists, else a verified modern default for
   that surface (a project file always wins; the default is a floor, not a brand). A distinct
   brand still goes through `deal`.
   *Enforced by:* `100x design_theme deal --surface <surface> --domain <domain>` and
   `100x design_slop_check --only slop-token-drift-hex-sprawl`

2. **Ban AI-slop palettes, gradient text, glow halos, noun-in-a-box grids, and tilted text gimmicks.**
   Never ship `background-clip: text` gradients, purple/violet/indigo-to-blue/cyan gradients,
   Tailwind Slate + Electric Blue (`#0F172A` + `#2563EB` / `bg-slate-950` + `blue-600`),
   `blur(>40px)` floating glow orbs, 3-column icon-on-top feature card walls, decorative
   icons above headings, or flat 2D tilted/rotated text gimmicks (`rotate-*` on headings/cards)
   unless explicitly specified by a client brand brief. Intentional `transform-style: preserve-3d`
   tactile physical objects (`data-tactile="3d"`) and schematic interactive diagrams
   (`data-diagram` / `data-spatial`) are permitted. Keep ONE unmistakable focal point per fold.
   *Enforced by:* `100x design_slop_check --only slop-ai-gradient-palette,slop-glow-halo,slop-pure-absolute-stock-swatch,slop-noun-in-a-box-grid,slop-tilted-text-gimmick`

3. **Use tinted OKLCH neutrals, a single disciplined accent, and 3-step surface ladders.**
   Tint light/dark grounds (`chroma >= 0.0015`, never pure `#000`/`#fff`) toward the theme's hue,
   keep `gray-on-color` contrast violations at zero, and prefer tonal surface steps or 1px
   hairlines over heavy drop shadows and nested cards. Contextual per-chapter/domain palette
   switching via `color-mix(in oklch, ...)` is permitted when every state keeps OKLCH neutral
   tinting and explicit WCAG AA `>= 4.5:1` contrast (`--color-accent-ink`).
   *Enforced by:* `100x design_slop_check --only slop-pure-absolute-stock-swatch,slop-gray-on-color,slop-nested-cards-side-stripe,slop-glassmorphism-heavy-shadow`

4. **Pair intentional typography and kill eyebrow/emoji chrome.** Avoid monoculture
   display fonts (`Inter`, `Roboto`, `Poppins`, `Space Grotesk`, `Geist`) unless paired
   with a distinct display face or native OS stack; use tight negative display tracking
   (`-0.02em` to `-0.04em`), `tabular-nums` on numbers, zero eyebrow kickers above
   headings, and real vector icons (never emoji) for UI chrome.
   *Enforced by:* `100x design_slop_check --only slop-overused-font,slop-eyebrow-kicker-spam,slop-emoji-as-icon`

5. **Write concrete copy with zero fabricated proof or placeholder assets.** Ban AI
   buzzwords (*elevate*, *seamless*, *supercharge*, *delve*, *unleash*, *revolutionize*),
   invented metrics (`99.9% uptime`, `10x faster`, `50,000+ teams`), fake-human avatar
   URLs (`pravatar`/`dicebear`), placeholder image hosts, and drawn browser chrome.
   *Enforced by:* `100x design_slop_check --only slop-banned-copy-cliches,slop-fake-metrics-cast,slop-placeholder-assets-contacts,slop-copy-cadence-punctuation`

6. **Keep motion crisp, compositor-only, and split by surface lane.** Animate `transform`,
   `opacity`, and `clip-path` only (ban `transition: all`, bounce easing, decorative pulsing
   dots, and `ease-in` UI exits). Follow **Lane A** (`<300ms`, delete animations on 100+/day
   actions, shortcuts, and repeated scroll reveals) for product/operate UI; **Lane B**
   (`400–700ms` compositor-only showcase choreography — circular `clip-path` wipes, masked
   reveals, hover-guarded `preserve-3d` tilts, SVG flow pulses) is permitted on launch pages
   and interactive explorers ONLY with an explicit pause control for ambient loops and a full
   `prefers-reduced-motion: reduce` static fallback (`references/motion.md`).
   *Enforced by:* `100x design_slop_check --only slop-motion-bounce-pulse,slop-a11y-focus-overflow-static`

7. **Ship native idioms on mobile, never stretched web layouts.** In React Native/Expo,
   use `FlashList`/`LegendList` (never `ScrollView` + `.map()`), native safe-area insets,
   `Pressable` (never hover-only states), fluid layouts (no hardcoded `>=360px` widths),
   and `@expo/ui` / `NativeTabs` / `formSheet`. On SwiftUI/Compose, follow HIG / Material 3
   with zero cross-platform costume.
   *Enforced by:* `100x design_slop_check --only slop-native-web-antipatterns`

8. **Verify in a real viewport and run a subtraction pass before calling a screen done.**
   On rendered web pages, run the optional Chrome CDP sweep (`--url` or `--html`) or inspect
   `1440×900` and `390×844` captures to confirm 2-second scannability, WCAG AA contrast, zero
   390px overflow, clear H1/body hierarchy, live images, and `<=8%` accent sprawl; strip every
   border, shadow, pill, and icon that is not strictly necessary.
   *Enforced by:* `100x design_slop_check --url http://127.0.0.1:<port>` (when Chrome + dev server are running); otherwise `review`

9. **Match visual drama and spatial metaphors to the domain.** Reserve WebGL shaders and dark
   atmospheric grounds for tech, developer-tool, and gaming surfaces; physical places,
   hospitality, clinics, and shops lead with real photography, flat grounds, and typography.
   For explanatory visuals and architecture sections, pick a spatial metaphor from
   `references/visuals.md` (60/40 visual-to-text, inline chart labels) instead of boxes and arrows.
   *Enforced by:* convention

## Verify

Static checks are diff-scoped (~0.2s). Pass `--url` to add the live Chrome CDP sweep (~3s):

```bash
100x design_theme verify
100x design_slop_check --base origin/main
100x design_slop_check --base origin/main --strict   # also fail on advisory reflex tells
```

## Failure modes

- **Purple-indigo or Slate+Blue SaaS clone:** `bg-slate-950` + `#2563EB` or `from-indigo-500 to-purple-500 bg-clip-text` + `blur-3xl` orb → rejected by `slop-ai-gradient-palette`, `slop-pure-absolute-stock-swatch`, and `slop-glow-halo`.
- **Noun-in-a-box grid & tilted gimmicks:** 3-column feature cards with an icon coin over every heading + `-rotate-2` callout titles → rejected by `slop-noun-in-a-box-grid` and `slop-tilted-text-gimmick`.
- **Buzzword & fake-proof hero:** *"Supercharge your workflow — trusted by 50,000+ teams with 99.9% uptime"* + `🚀` icons + `Learn more →` → rejected by `slop-banned-copy-cliches`, `slop-fake-metrics-cast`, `slop-emoji-as-icon`, and `slop-copy-cadence-punctuation`.
- **Card-in-card & gray-on-color sludge:** Nested `.card` with `border-l-4 border-indigo-500 rounded-xl` and `bg-blue-600 text-slate-400` → rejected by `slop-nested-cards-side-stripe` and `slop-gray-on-color`.
- **Stretched web page on Expo/RN:** `<ScrollView>{items.map(...)}</ScrollView>` with `width: 420`, `hover:bg-slate-800`, and no `SafeAreaView` → rejected by `slop-native-web-antipatterns`.

## Scale

`solo | small-team (2-10) | org (10+) | high-blast-radius`

## Sources

- `research/38-findings-anti-slop-design-corpus.md` (48 live Framer templates & flagship sites + 20-template dual-viewport component/journey/scrim/LCP audit via headless Chrome CDP)
- `research/42-findings-universal-anti-slop-bench.md` (3-arm × 3-task blind visual + Chrome CDP benchmark validating visual grammar, noun-in-a-box bans, and auto-inference routing with our OKLCH/a11y engineering floor)
- `pbakaus/impeccable@2ef15b9:crates/foundation/src/registry.rs`, `pbakaus/impeccable@2ef15b9:crates/detect/src/regex_matchers.rs`, `pbakaus/impeccable@2ef15b9:skill/SKILL.src.md`
- `Nutlope/hallmark@04977e1:skills/hallmark/references/gates.md`, `Nutlope/hallmark@04977e1:skills/hallmark/scripts/sloplint.mjs`, `Nutlope/hallmark@04977e1:skills/hallmark/scripts/sloplint-render.mjs`
- `Leonxlnx/taste-skill@952435f:skills/taste-skill/SKILL.md`, `Leonxlnx/taste-skill@952435f:skills/taste-skill/scripts/copy-lint.mjs`, `Leonxlnx/taste-skill@952435f:skills/taste-skill/scripts/consistency.mjs`
- `emilkowalski/skills@cdc447a:skills/emil-design-eng/SKILL.md`, `emilkowalski/skills@cdc447a:skills/animate/SKILL.md`, `emilkowalski/skills@cdc447a:skills/animate-expo/SKILL.md`, `emilkowalski/skills@cdc447a:skills/remove-animations/SKILL.md`
- `expo/skills@a857fb5:plugins/expo/skills/expo-design-system/references/native-slop.md`, `expo/skills@a857fb5:plugins/expo/skills/expo-ui/SKILL.md`
- `vercel-labs/agent-skills@5a37a63:skills/web-design-guidelines/references/command.md`, `vercel-labs/agent-skills@5a37a63:skills/react-native-skills/AGENTS.md`
- `VoltAgent/awesome-design-md@fcc7028:README.md`
