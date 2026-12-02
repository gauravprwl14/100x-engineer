# Anti-Slop Frontend & Mobile Design Corpus

Empirical study behind `skills/design-craft/SKILL.md`, `skills/design-craft/themes/catalog.json`,
`skills/design-craft/references/patterns.md`, and the deterministic `design_slop_check` /
`design_theme` tools. Combines a live headless-Chrome measurement of **48 production websites**
(32 Framer Marketplace templates + 16 flagship product sites), a **20-template dual-viewport
(`1440×900` + `390×844`) component, journey, scrim, and LCP audit**, and a source-level audit of
**7 pinned GitHub agent-skill repositories**.

## Contents

| # | section | what it answers | size |
|---|---------|-----------------|------|
| 1 | [Methodology and corpus](#methodology-and-corpus) | how the 48 live sites, 20 dual-viewport audits, and 7 pinned repos were measured without external dependencies | ~25 lines |
| 2 | [Live Framer and flagship measurements](#live-framer-and-flagship-measurements) | exact numbers on purple-accent scarcity, tinted OKLCH grounds, elevation ladders, type scale, and radii | ~40 lines |
| 3 | [Cross-repo audit of anti-slop detectors](#cross-repo-audit-of-anti-slop-detectors) | which deterministic rules and false-positive guardrails come from each pinned repo | ~35 lines |
| 4 | [Mobile and motion findings](#mobile-and-motion-findings) | why mobile apps fail as stretched web pages, why `ease-in` is banned on UI exits, and when to delete animations | ~30 lines |
| 5 | [Reconciled tensions and design decisions](#reconciled-tensions-and-design-decisions) | how conflicting rules across repos were resolved into one progressive-disclosure router | ~25 lines |
| 6 | [Wave 1 dual-viewport component, scrim, and engineering audit](#wave-1-dual-viewport-component-scrim-and-engineering-audit) | exact `n=20` component frequencies, 4 measured photo-scrim recipes, LCP/CLS spread, and real-world a11y gaps | ~45 lines |

## Methodology and corpus

Two evidence streams were gathered locally on 2026-12-02:

1. **Live rendered DOM & computed-style extraction (`1440×900`, headless Chrome CDP):**
   An offline headless Chrome CDP collector visited **48 live URLs** (32 live Framer
   Marketplace demos across 9 categories — `saas`, `agency`, `architecture`, `fintech`,
   `ecommerce`, `hospitality`, `apps`, `publishing`, `portfolio` — plus 16 flagship product
   sites: `linear.app`, `stripe.com`, `vercel.com`, `raycast.com`, `resend.com`, `framer.com`,
   `figma.com`, `arc.net`, `anthropic.com`, `superhuman.com`, `monzo.com`, `wise.com`,
   `teenage.engineering`, `layers.to`, `posthog.com`, `mercury.com`). All 48/48 URLs succeeded
   with zero Cloudflare/CAPTCHA skips. Computed RGB values were converted to OKLCH and scored
   for WCAG 2.1 contrast, font scale, tracking, border-radius median, and shadow-vs-hairline use.
   The one-off collector is not shipped in the plugin so the repository remains strictly Python
   standard library and git only (`AGENTS.md` rule 12).

2. **Source-level audit of 7 pinned GitHub skill repositories:**
   - `pbakaus/impeccable@2ef15b9` (62-rule Rust/CSS/HTML slop detector + 24 steering verbs)
   - `Nutlope/hallmark@04977e1` (Floor/Reflex/Finish gates + `sloplint.mjs` / `sloplint-render.mjs`)
   - `Leonxlnx/taste-skill@952435f` (domain restraint + `copy-lint.mjs` + `consistency.mjs`)
   - `emilkowalski/skills@cdc447a` (`emil-design-eng`, `animate`, `animate-expo`, `apple-design`, `gestures`, `remove-animations`, `learn-taste`)
   - `expo/skills@a857fb5` (`expo-design-system/references/native-slop.md`, `expo-ui`, `expo-router`, `expo-native-ui`)
   - `vercel-labs/agent-skills@5a37a63` (`web-design-guidelines`, `react-native-skills`)
   - `VoltAgent/awesome-design-md@fcc7028` (17 real-brand `DESIGN.md` specifications)

## Live Framer and flagship measurements

The measured distribution contradicts default LLM styling on every major visual axis:

| Measured axis | Live Framer (n=32) | Flagships (n=16) | Combined (n=48) | Default LLM ("AI slop") |
|---|---:|---:|---:|---|
| Light polarity | 81% (26/32) | 56% (9/16) | 73% (35/48) | Dark `slate-950` default |
| Purple/indigo accent (`H 265–315°`) | **3% (1/32)** | 6% (1/16) | 4% (2/48) | Dominant `#6366f1`/`#8b5cf6` gradient |
| Monochrome / achromatic accent | 41% (13/32) | 38% (6/16) | 40% (19/48) | Multi-accent rainbow pills |
| Tinted off-white / charcoal ground | **59% (19/32)** | 50% (8/16) | 56% (27/48) | Pure `#ffffff` or `#000000` |
| Non-shadow elevation (`tonal-shift` / `hairline` / `flat`) | 84% (27/32) | 81% (13/16) | **83% (40/48)** | Heavy `shadow-xl/2xl` cards |
| Negative H1 tracking (`< 0`) | 83% | 77% | **81% (35/43)** | Unadjusted `0em` / loose caps |
| Median H1 / body ratio | **5.0×** | 3.58× | 4.38× (median H1 72px) | Flat `<2.0×` hierarchy |
| Median card border-radius | 10px (`p25=0`, `p75=20`) | 6px (`p25=0`, `p75=12`) | Bimodal `0px` vs `12–20px` | Uniform `rounded-xl` everywhere |

Key color findings used to construct `skills/design-craft/themes/catalog.json` (21 themes — 18 initial + 3 Wave 1 additions filling monochrome gallery, dark botanical SaaS, and warm linen craft gaps):
- **Absence of purple/indigo slop:** When live Framer sites use a chromatic accent, hues cluster in
  vermilion/orange (`H ≈ 32–44°`), forest/emerald (`H ≈ 154–162°`), and warm brass/ochre
  (`H ≈ 70–85°`), not indigo-to-violet gradients.
- **Tinted neutrals unify surfaces:** Grounds like Anthropic `#faf9f5`, PostHog `#eeefe9`,
  Linear `#08090a`, and Framer templates (`#f2f4ef`, `#f5f3ef`, `#161719`) carry subtle chroma
  (`0.005–0.015` in OKLCH) and step elevation via lightness (`tonal-shift` 22/48, `hairline` 9/48)
  rather than drop shadows (only 8/48).
- **Programmatic theme verification:** All 21 distilled themes in `catalog.json` verify via
  `design_theme verify` at `ink/bg` `>=14:1`, `ink_muted/bg` `>=6.1:1`, `accent_ink/accent`
  `>=4.9:1`, zero purple-indigo accents, zero pure `#000`/`#fff` grounds, and 21/21 live HTTP 200
  Google Fonts URLs.

## Cross-repo audit of anti-slop detectors

Three repos ship real mechanical checks rather than prompt-only prose; their highest-signal
engineering contribution is **false-positive suppression**:

1. **From `pbakaus/impeccable@2ef15b9`:**
   - Ternary-arm splitting and state-variant filtering for `gray-on-color` so
     `active ? "bg-blue-600 text-white" : "text-slate-400"` never false-positives
     (`crates/detect/src/regex_matchers.rs`).
   - Square-callout exemption on side-stripe borders (`<blockquote>` and `rounded-none` boxes are
     valid callouts, while rounded cards with `border-l-4` are AI slop; `crates/core/src/checks/rules.rs`).
   - Bar-series exemption on inline `<svg>` illustration checks and negative-heading parsing when
     reading `DESIGN.md` allowlists (`crates/core/src/checks/html_patterns.rs`, `crates/detect/src/design_system.rs`).
2. **From `Nutlope/hallmark@04977e1`:**
   - Two-tier enforcement: non-waivable `blocking` hard floor vs. waivable `advisory` reflex tells
     requiring a `>=24`-char specific reason (`skills/hallmark/references/gates.md`).
   - Static viewport & reveal traps: `overflow-x: hidden` on `html`/`body`, `width: 100vw`,
     hero `vh` units, `opacity: 0` reveal traps without `.js`/`@starting-style` (`scripts/sloplint.mjs`).
3. **From `Leonxlnx/taste-skill@952435f`:**
   - Literal trade-noun guardrails on copy linting (*climbing harness*, *seamless knit*,
     *unlock the door*, *elevated walkway*) and client brand-name exemptions (`scripts/copy-lint.mjs`).
   - Strict domain restraint restricting WebGL/shader grounds to tech/gaming/software surfaces
     (`skills/taste-skill/references/effects-usage.md`).

## Mobile and motion findings

- **Native Slop on mobile (`expo/skills@a857fb5`, `vercel-labs/agent-skills@5a37a63`):**
  LLM-generated React Native screens routinely resemble shrunk web pages: `<ScrollView>` + `.map()`
  instead of `FlashList`/`LegendList`, `headerShown: false` with hand-rolled titles instead of
  native `Stack` headers, custom pill tab bars instead of `NativeTabs`, `<Modal>` pickers instead
  of `formSheet` / `@expo/ui` `BottomSheet`, `TouchableOpacity` instead of `Pressable`, hover-only
  classes, hardcoded `>=360px` widths, and cross-platform uncanny valley (FAB/ripple on iOS or
  SF Symbols/large titles on Android).
- **Motion reversal (`emilkowalski/skills@cdc447a`):**
  - `ease-in` is **banned on UI elements**, including exits (use strong `ease-out`
    `cubic-bezier(0.23, 1, 0.32, 1)` for both enters and exits, with exits ~20% faster).
  - Product UI transitions stay `<300ms` and animate compositor-only `transform`/`opacity`.
  - **Subtraction Gate (`skills/remove-animations/SKILL.md`):** Delete animations on 100+/day
    interactions (`⌘K` palettes, keyboard shortcuts, tab switches), subsequent toolbar tooltips
    (`[data-instant]`), repeated scroll fade-ins, and chart mount redraws.

## Reconciled tensions and design decisions

1. **Progressive disclosure over monolithic skills:** `taste-skill`'s single `SKILL.md` is ~31 KB.
   `skills/design-craft/SKILL.md` stays under 150 lines as a surface router, loading only one
   reference (`landing.md`, `web-app.md`, `mobile-expo.md`, or `mobile-native.md`) plus
   `motion.md` and one dealt theme — cutting active context by ~85%.
2. **Zero runtime dependencies & detachable boundary:** Both `theme_deal.py` and `slop_check.py`
   (including its RFC 6455 Chrome CDP client) use Python 3 stdlib only and live inside
   `skills/design-craft/scripts/`, with 10-line entrypoints in `scripts/design_theme.py` and
   `scripts/design_slop_check.py` so the entire skill can be detached cleanly.
3. **Deduplicated against `100x` baselines:** 320px reflow, loading/empty/error states, and
   form validation stay in `ui-baseline`; ARIA/focus semantics stay in `accessibility`;
   React layering stays in `frontend-architecture`.

## Wave 1 dual-viewport component, scrim, and engineering audit

A follow-up headless Chrome CDP audit measured **20 diverse live Framer Marketplace templates**
across 15 verticals (`saas`, `ai`, `startup`, `agency`, `portfolio`, `ecommerce`, `architecture`,
`restaurant`, `real-estate`, `photography`, `fintech`, `health`, `education`, `documentation`,
`blog`, `app`) at both **`1440×900`** desktop and **`390×844`** mobile, injecting live
`PerformanceObserver` telemetry for LCP/CLS and classifying components, journeys, and gradients
into `skills/design-craft/references/patterns.md`:

| Axis measured (`n=20`, LCP/CLS `n=15`) | Observed rate / median | Engineering implication |
|---|---|---|
| Purple/indigo AI gradients | **0/20 (0%)** | Confirms Wave 0 finding; functional photo scrims (`11/18`) and analogous spotlights (`7/18`) replace decorative gradients |
| Monochrome / accent-on-neutral harmony | **19/20 (95%)** (`12` mono, `7` accent) | Added `gallery-paper-monochrome`, `botanical-forest-dark`, and `atelier-linen-espresso` to `catalog.json` (`18 → 21`) |
| Tinted neutral grounds (`warm` 10, `cool` 6) | **16/20 (80%)** | Only `4/20` used raw `#000`/`#fff` |
| Mobile `390px` horizontal overflow | **0/20 (0%)** (`19/20` redesigned) | Responsive layout is table stakes; `15/15` also held `CLS <= 0.1` (`median 0.0093`) |
| Desktop `LCP <= 2500ms` | **7/15 (47%)** (`median 2656ms`, range `288–6012ms`) | Minimal layouts (`porta` `288ms`, `docly` `296ms`, `artvyra` `956ms`) outperform heavy hero canvases/scroll sequences (`4.2–6.0s`) by 5–20× |
| `prefers-reduced-motion` rules present | **3/20 (15%)** | Visual templates routinely omit motion-safety fallbacks; `slop_check.py` must enforce them |
| `:focus-visible` rules present | **8/20 (40%)** | Focus craft is systematically under-shipped on marketing templates |
| `aria-expanded` / `aria-controls` present | **1/20 (5%)** (`eventide` only) | Interactive drawers, accordions, and sliders need explicit ARIA verification |
| Sites with `>=1` image missing `alt` | **16/20 (80%)** | Alt-text hygiene fails on 4 in 5 templates |
| Distinct `(font, size, weight)` styles | **median `20`** (range `9–34`) | Style sprawl (`>7` styles) is the #1 visual-discipline defect even on high-craft templates |

Recurring patterns synthesized into `skills/design-craft/references/patterns.md`:
- **Components (`n >= 3`):** `hero-poster` (`12`), `case-study-list` (`7`), `feature-cards` (`5`),
  `hero-product-stage` (`5`), `feature-rows` (`3`); standout domain outliers (`n=1`) include
  playable hero configurators (`scoop`, `palazzo`), live chaos→order SVG routing (`metrivo`),
  persistent spatial floor rails (`formtecture`), and AI-ready docs bars (`docly`: `⌘K` +
  `llms.txt` + `Copy page`).
- **Four reusable photo-scrim & wash recipes:** bottom editorial scrim (`n=3`), dual top+bottom
  edge scrim (`n=3`), directional `270deg` left-text scrim (`n=3`), and analogous radial spotlight
  (`n=3`).
- **Recurring contrast traps caught by DOM sweep:** white text on vermilion/coral accents
  (`atlas-design` `#ffffff` on `#ff4112` = `3.49:1`; `platform` `#ffffff` on `#fa6e43` = `2.85:1`)
  and light-gray captions on off-white (`2.54–2.85:1` across `inv-rix`, `lerova`, `docly`, `aldena`).
