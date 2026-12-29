# Landing Pages & Marketing Sites Playbook

> Distilled, non-contradictory synthesis from `pbakaus/impeccable@2ef15b9`, `Nutlope/hallmark@04977e1`, and `Leonxlnx/taste-skill@952435f`. Applies to **Persuade** and **Experience** surfaces (`impeccable@2ef15b9:skill/SKILL.src.md`); dashboards/editors (`Operate`) and docs (`Read`) follow stricter utility conventions.

## 1. Domain & Mode Classification (Decide Before Layout)

Classify two axes on line 1 of the plan — the domain decides surface, imagery, and whether effects are legal:

| Business Kind | Visual Lead | Palette / Ground | Effects & WebGL | Citation |
|---|---|---|---|---|
| **Tech** (`software`, `gaming`, `hardware`/devices) | Real product UI / live app-frame (software), key art (game), hardware photo/CAD | Light or dark; OKLCH tokens; max 1 brand/dark band | Legal: max 1 focal effect, `<=4` live WebGL contexts, still fallback | `Leonxlnx/taste-skill@952435f:skills/taste-skill/SKILL.md` |
| **Product / Service** (physical brand, clinic, agency, trade) | Real photographs of product, work, rooms, people | Flat tokenized light grounds; 1 brand band max | Banned: no shaders, WebGL grounds, blur-glass, or particle loops (3D render only if brief asks for 3D) | `Leonxlnx/taste-skill@952435f:skills/taste-skill/references/effects-usage.md` |
| **Place** (cafe, bakery, hotel, shop, venue) | Daylight photographs of the real room/goods (full-bleed hero) | Flat palette derived from place/trade; square corners | Banned: zero shaders, loops, diagrams, or decorative grounds | `Leonxlnx/taste-skill@952435f:skills/taste-skill/references/layout-v4.md` |

- **Job-driven anatomy:** Name the visitor's primary job (`buy`, `book`, `subscribe`, `try`, `visit`, `hire`, `attend`) and build sections around that category's native proof (menu, lineup, pricing table, live UI) — never the default `hero → 3 icon cards → stats → email band → footer` (`Nutlope/hallmark@04977e1:skills/hallmark/SKILL.md`).
- **Brief wins:** Honor explicit client aesthetics, palettes, or fonts over generic anti-slop heuristics (`pbakaus/impeccable@2ef15b9:skill/SKILL.src.md`).

## 2. Hero Architecture & Fold Discipline

- **First-screen contract:** At `1280×800`, H1, 1-sentence subhead, primary CTA, and the visual's focal point sit completely above the fold; at `1440×900`, the hero fills the first screen cleanly without the next section peeking in (`Nutlope/hallmark@04977e1:skills/hallmark/references/gates.md` `44b`/`44c`; `Leonxlnx/taste-skill@952435f:skills/taste-skill/references/layout-v4.md`).
- **Viewport units & tall-screen cap:** Use `min-height: min(88svh, 860px)` (or `100svh` capped with `max-height`) — never `100vh` (breaks on mobile browser bars), never unbounded `100svh` that leaves empty voids on tall viewports (`research/42-findings-universal-anti-slop-bench.md`), and never `width: 100vw` (scrollbar overflow). Put `overflow-x: clip` on both `html` and `body`, never `overflow-x: hidden` (`Nutlope/hallmark@04977e1:skills/hallmark/SKILL.md`).
- **Posture variety:** Rotate beyond left-text / right-picture (`Settled`/`Stage`) — use `Poster` (full-bleed photo + ink scrim), `Product` (head row over wide product stage), `Counter` (working booking/buy control as visual), `Index` (live schedule/menu leads), or `Corridor`/`Statement` (`Nutlope/hallmark@04977e1:skills/hallmark/references/layout.md`).
- **Container & grid cap:** One centered `.container`/`.wrap` capped at `1280–1520px` (at `1920×1080`, outer gutters grow; measure and column counts hold). Image-bearing CSS Grid tracks use `minmax(0, 1fr)`, never bare `1fr` (`Nutlope/hallmark@04977e1:skills/hallmark/references/gates.md` `44d`, `50`).
- **Section rhythm:** 5–9 sections total; vary compositions across neighbors (Split, Showcase, Bento, Rows, Table, Switcher, Pinned, Statement, Offer). Never stack two identical grids or pad a thin head-and-paragraph into a full screen (`Nutlope/hallmark@04977e1:skills/hallmark/references/layout.md`).

## 3. Typography Scale & Surface System

- **Families & weights:** At most **2 font families** (display + body), plus 1 optional single-role outlier (wordmark or code/tabular numerals). Max **3 weights** across the page. Avoid monoculture display defaults (`Inter`, `Roboto`, `Open Sans`, `Poppins`, `Lato`, `Space Grotesk`, `Plus Jakarta Sans`, `Geist`, `Fraunces`) unless paired intentionally or pinned by the brief (`pbakaus/impeccable@2ef15b9:crates/foundation/src/constants.rs`; `Nutlope/hallmark@04977e1:skills/hallmark/references/craft.md`).
- **Scale & measure:** Desktop H1 `60–84px` (clamp to fold, max 3 lines), below-hero H2 `>=40–52px`, H3 `24–28px`, body `>=16px` (`1.5–1.65` line-height, `45–75ch` measure), functional UI floor `11px`. Tracking floor `-0.04em` on display; `text-wrap: balance` on headings, `text-wrap: pretty` on body, `tabular-nums` on prices/tables (`Nutlope/hallmark@04977e1:skills/hallmark/references/craft.md`; `pbakaus/impeccable@2ef15b9:skill/reference/craft-floor.md`).
- **Headings & labels:** Keep headings one style/weight/color (never one italicized or accent-colored word inside a roman heading). Set labels, nav links, and table heads in body face, sentence case, untracked — no eyebrows above headings and no monospace costume on non-code labels (`Nutlope/hallmark@04977e1:skills/hallmark/references/gates.md` `38i`, `54`, `64`, `67`).
- **Color & surfaces:** Define all colors/fonts as `:root` OKLCH tokens. Tint neutrals (`chroma >= 0.0015`, never pure `#000`/`#fff`) toward the anchor hue and avoid purple-blue/cyan-on-dark gradients. Under default `Restrained` posture, keep accent `<=5%` of viewport (`Committed`/`Drenched` must be declared). Climb the surface ladder (`whitespace → 1px hairline → tinted well → card`), never nest cards inside cards, and never pair a 1px border with a wide diffuse shadow (`Nutlope/hallmark@04977e1:skills/hallmark/references/craft.md`; `pbakaus/impeccable@2ef15b9:skill/reference/craft-floor.md`).
- **Theme browser chrome:** Style `:focus-visible` (instant, `>=3:1`), `::selection`, `caret-color`, and `scrollbar-color` from tokens (`pbakaus/impeccable@2ef15b9:skill/reference/craft-floor.md`).

## 4. Visual, Photo & Product Capture Discipline

- **Asset priority order:** (1) User-supplied photos/video → (2) Real screenshots of the running product (`1440×900` & `390×844` at 2x, stripped of personal data) → (3) Built HTML/CSS product UI sample inside a `data-slot` (only when the product does not run yet) → (4) Verified CC/licensed stand-in photos (clearly reported as stand-ins) → (5) Type at scale (`Nutlope/hallmark@04977e1:skills/hallmark/references/imagery.md`).
- **Hard visual bans:** Never ship primitive-assembled inline SVG illustrations, unDraw/Lottie mascots, fake-human avatar services (`pravatar`/`dicebear`), uncredited stock hotlinks, empty gradient wash placeholders, hand-drawn browser traffic-light bars, or emoji standing in for icons (`Nutlope/hallmark@04977e1:skills/hallmark/references/imagery.md`; `pbakaus/impeccable@2ef15b9:crates/foundation/src/registry.rs`).
- **Photo balance & framing:** Show the product/place big (`>=6` columns / `>=440px` tall) or cut it; keep photos `<=1/3` of page area below the hero on non-gallery pages, never repeat the same view twice, and put all photo credits in **one** footer line (`Nutlope/hallmark@04977e1:skills/hallmark/references/imagery.md`; `Leonxlnx/taste-skill@952435f:skills/taste-skill/SKILL.md`). Text over photography requires a calm region + ink scrim at `>=4.5:1`.
- **No noun-in-a-box grids or tilted text:** Never default to 3-column equal-weight cards each stacking a decorative icon over a bold title and 2-line gray blurb; use numbered editorial rows, hairline indexes, or interactive split showcases instead. Keep reading order strictly horizontal/vertical — never tilt or rotate headings/cards for decorative effect (`research/42-findings-universal-anti-slop-bench.md`).
- **Icons:** One icon set per page (e.g., Lucide/Phosphor/Heroicons), `currentColor`, never inside decorative colored coins above feature headings (`Nutlope/hallmark@04977e1:skills/hallmark/references/imagery.md`).

## 5. Domain Restraint on WebGL, Shaders & Motion

- **Tech-only shaders:** Reserve WebGL/canvas/shader grounds, ambient loops, and dark glowing worlds strictly for `tech`/`software`/`gaming`/`hardware`. Cap at **1 focal effect** + **<=4 live WebGL contexts**; never put a live shader inside a card, behind body prose, or on a cafe/shop/service site. Every WebGL piece ships a still fallback when shaders fail or on mobile/reduced motion (`Leonxlnx/taste-skill@952435f:skills/taste-skill/references/effects-usage.md`).
- **Motion craft:** Animate `transform` and `opacity` only (never `transition: all`, `width`, `height`, `top`, or `left`). Use exponential ease-out (`120ms` micro, `220ms` hover/menu, `420ms` modal/reveal); ban bounce/elastic easing on UI states, decorative pulsing dots, scroll-jacking, and unpausable loops `>5s` (`Nutlope/hallmark@04977e1:skills/hallmark/references/craft.md`).
- **Visible at rest:** Content must render at `opacity: 1` with JS disabled and under `prefers-reduced-motion: reduce` (scope reveal hides under `.js` or `@starting-style`) (`Nutlope/hallmark@04977e1:skills/hallmark/references/gates.md` `27`, `62`).

## 6. Copy Voice & Anti-Cliché Discipline

- **Fact sheet before prose:** Pull nouns, numbers, limits, and customer phrases from the brief. Run the **swap test**: if a headline fits a competitor unchanged, rewrite it with a product-specific noun (`Nutlope/hallmark@04977e1:skills/hallmark/references/craft.md`; `Leonxlnx/taste-skill@952435f:skills/taste-skill/references/copy-voice.md`).
- **Screen budget:** H1 `<=7` words (`<=50` chars) naming what is sold + for whom/where; subhead `<=12` words; `<=80` visible words per `900px` screen (`<=450` words for a standard landing page). One filled primary CTA per screen (verb + object, e.g., *Book a fitting* — never *Learn more →*) (`Nutlope/hallmark@04977e1:skills/hallmark/references/craft.md`).
- **Zero fabrication & device budgets:** Never invent metrics (`99.9%`, `10x faster`, `50,000+ teams`), testimonials, logos, or fake form-send confirmations. Ban AI buzzwords (*elevate*, *seamless*, *supercharge*, *delve*, *unleash*, *next-generation*, *world-class*) and virtue-signaling (*honest*, *calm*, *quietly*). Cap rhetorical devices per page: `<=1` two-fragment heading (`"X. Y."`), `<=1` negation run (`"No X. No Y."`), `<=2` contrast frames (`"not X, Y"` / `"rather than"`), `<=2` em-dashes (`Leonxlnx/taste-skill@952435f:skills/taste-skill/references/copy-voice.md`).

## 7. Steering Verbs & Verification Loop

Use targeted refinement verbs instead of vague "make it nicer" passes (`pbakaus/impeccable@2ef15b9:skill/SKILL.src.md`):
- **Plan/Structure:** `shape` (UX plan) · `layout` (grid/rhythm) · `typeset` (scale/fonts) · `colorize` (palette/posture)
- **Calibrate/Refine:** `bolder` (lift bland UI) · `quieter` (cut noise/slop) · `distill` (strip complexity) · `clarify` (rewrite copy/CTAs) · `harden` (states/errors/edge cases) · `adapt` (mobile/390px) · `polish` (final pass)
- **Verify:** Run static + live-DOM slop gate (0 `blocking` FAILs; fix or waive `advisory` REFLEXes with guard + reason) and inspect rendered screenshots at `1440×900`, `1280×800`, and `390×844` in a fresh review context (`Nutlope/hallmark@04977e1:skills/hallmark/references/gates.md`; `Leonxlnx/taste-skill@952435f:skills/taste-skill/scripts/gate.mjs`).

## 8. Reconciled Cross-Repo Tensions

| Axis | Tension Across Reference Repos | Adopted Non-Contradictory Standard |
|---|---|---|
| Hover on photos | `hallmark` bans image hover scale (`11`); `taste-skill` uses `1.02–1.03` zoom inside clipped frame | **Default still** on editorial/place photos (`hallmark`); allow subtle `<=1.03` clipped zoom **only** on clickable linked cards where container signals interactivity (`taste-skill`). Never rotate/tilt. |
| Hero viewport unit | `hallmark` allows `dvh`/`svh`; `taste-skill` prefers `100svh` | **Prefer `svh`** for stable first-screen hero height (`dvh` acceptable for full-bleed modals/posters); **always ban `vh`**. |
| Eyebrow labels | `hallmark`/`impeccable` ban kickers (`0`); `taste-skill` warns at `>=5` | **Default 0 eyebrows** above headings; allow a single real semantic notice/breadcrumb/link (`<time>`, `<a href="/changelog">`, `role="status"`). |
| Image captions | `taste-skill` bans all captions under visuals; `hallmark` allows factual captions (dish/price) | **Ban explanatory/apologetic captions** (*"Photo showing…"*); allow concise factual metadata (price, room, date) beside/under editorial items; put all license credits in one footer line. |
