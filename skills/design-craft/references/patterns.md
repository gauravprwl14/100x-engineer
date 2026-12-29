# Component Patterns, User Journeys, Scrim Recipes & Project Brief

> Synthesized from our Wave 1 dual-viewport (`1440×900` + `390×844`) audit of **20 live Framer templates** across 15 verticals (`research/38-findings-anti-slop-design-corpus.md`). Load on demand alongside your surface reference when planning page anatomy, selecting components, writing photo scrims, or running a pre-build project brief.

## 1. Component → Use-Case Matrix (`n=20` corpus)

Pick components by **user job and data shape**, never by visual habit (`research/38-findings-anti-slop-design-corpus.md`):

| Pattern | Observed (`n=20`) | Use it when | Avoid when | Data shape | Build cost |
| --- | ---: | --- | --- | --- | --- |
| `hero-poster` | `12` | Editorial/brand/place sites where full-bleed photography or monumental display type sets tone fast | Complex SaaS needing immediate interactive UI proof | `{headline, cover/wordmark, scrim, 1 primary CTA}` | `css` |
| `case-study-list` | `7` | Portfolios, agencies, and lookbooks; prefer staggered 2-col or borderless editorial grids over 3-card walls | Catalogs needing dense side-by-side spec filtering | `4–6 × {cover, title, tags/metrics[], href}` | `css` |
| `feature-cards` | `5` | 3–6 distinct treatments, courses, or capabilities where each needs an equal entry point | Stacking two identical card grids back-to-back | `3–6 × {title, summary, media?, href}` | `css` |
| `hero-product-stage` | `5` | SaaS, apps, and modular e-commerce where the hero shows a live workflow diagram, real UI board, or playable configurator | Brochure sites without real product screens or interactive state | `{headline, ctas[1–2], liveWidget/board/configurator}` | `small-js` |
| `feature-rows` | `3` | Dense editorial feeds, contrast-framed SaaS claims, or numbered capability indexes (`01…05`) | Fewer than 3 rows or pure visual showcases | `N × {index/heading, summary, visual?}` | `css` |
| `hero-split` | `2` | High-trust B2B fintech or luxury craft pairing copy on one half with fine art / UI / interior photography on the other | Ultra-narrow content that leaves one half empty | `{copy, pillars[3], ctas[], media/widgets}` | `css` |
| `stepper` | `2` | Explaining a 3-step sequential flow (`Intake → Route → Chase`) anchored to one concrete transaction | Non-sequential feature lists | `3 × {step, title, body, contextualVisual}` | `small-js` |
| `tabs` | `2` | Peer views sharing one slot (floorplans `01–04`, docs sections, billing periods) | Linear steps that must be read in order | `2–6 × {label, specs/panel}` | `small-js` |
| `accordion` | `2` | Optional FAQ objections or expandable service indexes where visitors scan titles first | Core value proposition every visitor must read | `4–8 × {title, body}` | `small-js` |
| `stat-counters` | `2` | 3–4 sourced operational figures inside hairline cells or mini bar-sparklines (`5h 18m`, `40 sec`) | Unsourced/fabricated counts; never animate count-up on load on product UI | `3–4 × {value, unit, caption, source}` | `css` |
| `tree-view` + `command-palette` | `1` | Developer docs & dense apps (`⌘K` + collapsible nav tree + `Copy page` + `llms.txt` + `69ch` prose + right TOC) | Marketing sites with `<8` pages | `{sections[], searchIndex[], headings[]}` | `small-js` |
| `systems-composer` *(original)* | `—` | Interactive playgrounds/docs where clicking isometric/schematic nodes swaps stack parts and emits real output (`references/interactive-craft.md`) | Brochure pages with no real configurable artifact | `{slots[], options[], selectedMap, outputCode}` | `med-js` |
| `tactile-3d-shelf` *(original)* | `—` | Curated libraries, toolkits, or books rendered as `preserve-3d` spines/boxes (`data-tactile="3d"`) with live "Light up" search | Dense tabular specs needing multi-column sorting | `N × {id, title, spineColor, tags[], detail}` | `css+js` |
| `lens-picker-quiz` *(original)* | `—` | Multi-audience explorers where 2–3 constraint questions filter one shared dataset into a tailored path | Single-persona pages with one obvious CTA | `{questions[2–3], rules[], matchedIds[]}` | `small-js` |
| `constellation-graph` *(original)* | `—` | Relationship maps showing dependencies/clusters as interactive `data-diagram` SVG nodes with keyboard + list fallback | Linear 3-step flows better served by an open node rail | `{nodes[], edges[], activeNodeId}` | `med-js` |
| `floating-dock-bento` *(original)* | `—` | Long spatial portfolios/explorers pairing a `.inv`-inverting bottom pill dock (`↑`, lenses, `Ctrl K`) with a circular `clip-path` visual bento overlay | Dense SaaS apps already using a persistent left sidebar | `{sections[], activeId, progressPct, previews[]}` | `small-js` |

**Standout outliers (`n=1`) worth adapting at principle level:**
- **Playable product-as-hero:** Interactive mix-and-match garment configurator (`scoop`), draggable 8-course tasting turntable (`palazzo`), or live chaos→order SVG routing diagram (`metrivo-untangle`) — turns the hero into a 2-second demonstration.
- **Persistent spatial index rail:** Domain-native left chapter/floor rail (`formtecture`: `30 INDEX → B2 CONTACT`) replacing generic top nav bars on long monographs.
- **Fine-art backdrop behind crisp UI cards:** Painterly canvas behind high-contrast light treasury widgets (`inv-rix`, `576ms` LCP) breaks sterile B2B SaaS monotony.

## 2. Section-Sequence & User-Journey Blueprints

Map every section to the visitor's silent question before writing markup (`research/38-findings-anti-slop-design-corpus.md`):

| Page type | Proven section sequence | Above-the-fold proof + CTA rule |
| --- | --- | --- |
| **B2B / AI SaaS** (`n=7`) | `hero (diagram or UI stage)` → `live product board` → `integrations grid` → `problem manifesto + sparkline KPIs` → `3-step walkthrough` → `pricing` → `FAQ` | Lead with real product UI or chaos→order flow + `Start free` / `Book a demo`; avoid generic `3-icon-card` walls. |
| **Agency / Studio** (`n=4`) | `hero (positioning + live proof card)` → `client strip` → `about + 3 hairline KPIs` → `staggered case studies` → `numbered service index` → `pricing/contact` | Drop secondary floating hero cards on `390px` mobile; show concrete project outcomes (`+91%`), never `Logoipsum`. |
| **Portfolio** (`n=3`) | `hero (editorial masthead + work reel/preview)` → `selected works (borderless 2-col)` → `philosophy + portrait` → `direct email CTA` | 4 tightly edited sections beat padded 10-section templates; let work photography own 100% of color (`0` accent sprawl). |
| **E-commerce / Hospitality** (`n=3`) | `hero (configurator, turntable, or craft split)` → `category/flavour picker` → `new-in rail` → `editorial campaign` → `shop-the-look bundles` | Put real price (`€145` / `€610`) and direct conversion (`Add the look` / `Book a table`) in the first viewport. |
| **Clinic / Local Service** (`n=1`) | `left-scrim clinical photo hero` → `treatment catalog` → `contrast benefits band` → `clinician portraits` → `reviews/FAQ` | Put a clickable phone number in the nav and pair standard booking with an urgent/emergency CTA above the fold. |
| **Docs / Editorial Blog** (`n=2`) | **Docs:** `⌘K + llms.txt bar` → `left tree + 69ch prose + right TOC`. **Blog:** `split masthead + inline Subscribe` → `full-bleed lead + 3-up strip` → `2-col feed + topic/spotlight rail`. | Optimize for `<500ms` LCP (`docly` `296ms`), clear reading measure (`45–69ch`), and zero scroll-blocking motion. |
| **Multi-Lens Interactive Explorer / Spatial Portfolio** *(SOURCE: original)* | `poster-first hero + primary lens switcher` → `guided path or lens-picker quiz` → `tactile 3D shelf ("Light up" filter)` → `systems composer / constellation graph` → `floating bottom dock + circular clip-path bento menu` | Render an instant static poster (`<1.2s` LCP), sync all lenses to one dataset, guarantee `scroll-padding-top` clearance above `<h2>`, and ship Pause (`❚❚`) + reduced-motion fallbacks (`references/interactive-craft.md`). |

## 3. Non-Slop Gradient & Photo-Scrim Recipes

In the 20-template audit, **0/20** used purple/indigo AI gradients; **11/18** measured gradients were functional photo scrims and **7/18** were analogous spotlights (`research/38-findings-anti-slop-design-corpus.md`):

```css
/* 1. Bottom editorial scrim (n=3: kendi, lerova, auvr-n) — protects bottom headlines over photos */
--scrim-bottom: linear-gradient(180deg, rgba(10, 10, 12, 0.05) 0%, rgba(10, 10, 12, 0.35) 45%, rgba(10, 10, 12, 0.92) 100%);

/* 2. Dual edge scrim (n=3: artvyra, skyline-residences, habitline) — protects top nav + bottom title, keeps center bright */
--scrim-dual: linear-gradient(180deg, rgba(14, 14, 14, 0.35) 0%, rgba(14, 14, 14, 0.05) 40%, rgba(14, 14, 14, 0.92) 100%);

/* 3. Directional left-text scrim (n=3: reodental, palazzo, kendi) — left copy over right photo subject */
--scrim-left: linear-gradient(270deg, rgba(18, 18, 18, 0) 0%, rgba(18, 18, 18, 0.70) 64%, rgba(18, 18, 18, 1) 100%);

/* 4. Analogous deep-canvas spotlight (n=3: metrivo, palazzo, auvr-n) — same hue (<=15° shift), zero neon glow */
--wash-spotlight: radial-gradient(120% 90% at 50% 0%, var(--color-surface-2) 0%, var(--color-surface-1) 45%, var(--color-bg) 100%);
```

- **Measured contrast trap (`n=2` live failures):** Never put `#ffffff` text on bright vermilion/coral accents (`#ff4112` = `3.49:1`, `#fa6e43` = `2.85:1`); always pair warm orange/coral/mint buttons with dark `--color-accent-ink` (`>=4.5:1`).
- **LCP static-poster rule (`n=15` LCP measurements):** Heavy hero canvases/scroll-sequences pushed LCP to `4.2–6.0s` (`skyline` `6.01s`, `eventide` `5.14s`), while restrained layouts hit `288–956ms` (`porta`, `docly`, `artvyra`). Always render a fast static poster first and lazy-hydrate heavy media.
- **Engineering craft floor (where visual templates fail):** In Wave 1, only `15%` (`3/20`) shipped `prefers-reduced-motion`, `40%` (`8/20`) styled `:focus-visible`, `5%` (`1/20`) used ARIA controls, and `80%` (`16/20`) had untagged `<img>` elements. Always ship all four plus `<=7` text styles (corpus median was `20`).

## 4. Pre-Build Inspiration Brief & Originality Check (Mode C)

Before writing screens on a greenfield site or redesign, lock a **1-page decision sheet** (`SOURCE: original`, validated in `research/38-findings-anti-slop-design-corpus.md`):

1. **Parse the brief (`<=6` lines):** the `100x design_taste brief new <file>` brief (user, frequency, one job, worst mistake, data extremes, success signal, references) is this step; add the tone (`1–5`), real content/assets on hand and hard constraints it does not hold. On a landing page, the job is the primary visitor job (`buy | book | try | subscribe | hire | read`).
2. **Lock 8 explicit decisions:** `Theme DNA` (`100x design_theme deal`) · `Scrim/Gradient recipe` · `Type pairing` · `Journey blueprint` · `Components + data shapes` · `Motion budget + subtraction rules` · `Imagery/icon family` · `Copy fact sheet`.
3. **Pass all 3 originality checks:**
   - **Max-1-system rule:** Borrow at most **one** major system (palette, type pairing, or layout rhythm) from any single reference; combine from independent sources.
   - **Ownable signature move:** Define **one** concrete craft choice native to this product's domain that appears in no single reference.
   - **Cover-the-logo test:** Hide the brand mark — if someone could name a source template, revise before building.
