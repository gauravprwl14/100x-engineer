# Web App & SaaS Craft Reference

### Delegated Baseline (Do Not Duplicate)
- **`ui-baseline` owns:** 320px mobile-first reflow, zoom preservation (`user-scalable=no` ban), 24×24 CSS px web / 44pt iOS / 48dp Android touch-target floors, 130–300% i18n text expansion, loading/empty/error/partial states, reversible optimistic mutations with rollback & double-submit lock, blur/submit form validation + error summary, token-over-raw-hex enforcement, `prefers-color-scheme`/`prefers-reduced-motion` hooks, search-before-building components, SEO meta, Browserslist `defaults`, and `plan_feature cases` screen checklists.
- **`accessibility` owns:** semantic controls (`<button>`/`<a>` over `<div onClick>`), keyboard operability, `:focus-visible`, positive `tabIndex` ban, icon-button accessible names, `<label>`/`aria-describedby` wiring, `<img alt>`, valid `aria-*`, WCAG 2.2 AA contrast (4.5:1 / 3:1), modal focus traps, and `aria-live` regions.
- **`frontend-architecture` owns:** presentation (`*.tsx`) → logic (`use*.ts`) → business (`domain/`, `lib/`) separation (no I/O, money math, storage reads, or schema validation inside `.tsx` components).

### Surface Elevation Ladders & Hairline Borders vs. Shadows
- **Raised surfaces use semi-transparent shadows, not heavy wireframe borders.** Cards, popovers, and menus separate from the canvas via a 2–3 tier tokened shadow ladder (`card` → `raised` → `overlay`) rather than 1px `#E5E7EB` outlines or heavy drop shadows (`opacity ≥ 0.15, radius ≥ 10`); semi-transparent shadows adapt across light and dark themes (`emilkowalski/skills@cdc447a:skills/learn-taste/SKILL.md`; `expo/skills@a857fb5:plugins/expo/skills/expo-design-system/SKILL.md`; `expo/skills@a857fb5:plugins/expo/skills/expo-design-system/references/native-slop.md`).
- **Reserve 1px borders/hairlines for inputs, table dividers, and inset structural chrome.** Never apply blanket borders around every card (`emilkowalski/skills@cdc447a:skills/learn-taste/SKILL.md`).
- **Layered elevation & rim highlights for dark/glass chrome:** Combine a `1px` inset top/rim highlight with contact + ambient shadows (`emilkowalski/skills@cdc447a:skills/prototype/PICKER.md`; `emilkowalski/skills@cdc447a:skills/apple-design/SKILL.md`):
  ```css
  box-shadow:
    0 0 0 1px rgba(255, 255, 255, 0.08) inset, /* subtle inner rim light */
    0 2px 6px rgba(0, 0, 0, 0.12),             /* tight contact shadow */
    0 8px 24px rgba(0, 0, 0, 0.24);            /* soft ambient lift */
  ```
- **Material translucency encodes structural weight:** Heavier/darker `backdrop-filter` surfaces separate structural regions (sidebars); lighter materials float interactive chrome. Never stack light translucent on light translucent; replace hard 1px borders under sticky headers with scroll-edge fade masks (`emilkowalski/skills@cdc447a:skills/apple-design/SKILL.md`).
- **Transparency & contrast media queries:** Always pair translucent chrome with `@media (prefers-reduced-transparency: reduce)` (opaque background, `backdrop-filter: none`) and `@media (prefers-contrast: more)` (near-solid fill + contrasting border) (`emilkowalski/skills@cdc447a:skills/apple-design/SKILL.md`).
- **Native dark-mode chrome hygiene:** Set `color-scheme: dark` on `<html>` (fixes scrollbars/inputs), provide `<meta name="theme-color">` per `prefers-color-scheme` matching the top header background (not brand accent), and set explicit `background-color` + `color` on native `<select>` for Windows dark mode (`vercel-labs/agent-skills@5a37a63:skills/web-design-guidelines/references/command.md`; `emilkowalski/skills@cdc447a:skills/mobile-native/SKILL.md`).

### Typography, Tabular Numerals & Locale Precision
- **Tabular numerals everywhere numbers align or update:** Set `font-variant-numeric: tabular-nums` on table columns, KPIs, prices, live counters, and timestamps to prevent horizontal jitter (`emilkowalski/skills@cdc447a:ui-cheatsheet.md`; `emilkowalski/skills@cdc447a:skills/break-ui/SKILL.md`; `vercel-labs/agent-skills@5a37a63:skills/web-design-guidelines/references/command.md`).
- **Size-specific tracking & optical sizing:** Tighten display/heading tracking (`letter-spacing: -0.02em`, `line-height: 1.05`, `font-optical-sizing: auto`), keep body tracking near `0` at `1.5` line-height, and avoid one fixed `letter-spacing` across sizes (`emilkowalski/skills@cdc447a:skills/apple-design/SKILL.md`; `emilkowalski/skills@cdc447a:ui-cheatsheet.md`).
- **Measure & heading wrapping:** Cap prose width at `max-width: 65ch` and apply `text-wrap: balance` or `text-pretty` on headings to eliminate awkward widows (`emilkowalski/skills@cdc447a:ui-cheatsheet.md`; `vercel-labs/agent-skills@5a37a63:skills/web-design-guidelines/references/command.md`).
- **Micro-typography rules:** Use real ellipsis `…` (`"Loading…"`, `"Saving…"`), curly quotes, non-breaking spaces (`10&nbsp;MB`, `⌘&nbsp;K`), numerals for counts (`"8 deployments"`), and `translate="no"` on brand names and code tokens (`vercel-labs/agent-skills@5a37a63:skills/web-design-guidelines/references/command.md`).
- **Hoisted `Intl` formatting:** Format dates, currency, numbers, and plurals via module-scoped `Intl.DateTimeFormat`, `Intl.NumberFormat`, `Intl.PluralRules`, and `Intl.RelativeTimeFormat` — switch relative timestamps (`"340 days ago"`) to absolute dates after 7 days (`emilkowalski/skills@cdc447a:ui-cheatsheet.md`; `emilkowalski/skills@cdc447a:skills/break-ui/CATALOG.md`; `vercel-labs/agent-skills@5a37a63:skills/react-native-skills/rules/js-hoist-intl.md`).

### Optical Alignment, Nested Radius Math & Layout Resilience
- **Concentric nested border-radius math:** Set `outerRadius = innerRadius + padding` (or `innerRadius = max(0, outerRadius - padding)`) whenever rounded inputs, badges, or cards nest inside a padded rounded container so corners stay optically concentric (`SOURCE: original` — absent from all three surveyed repos; standard optical geometry rule).
- **Dense-row overflow invariants:**

| Failure Signature | Root Cause | Required CSS Fix | Citation |
|---|---|---|---|
| Squished oval avatar/icon | Flex shrinking | `flex-shrink: 0` on avatar, icon, trailing menu | `emilkowalski/skills@cdc447a:skills/break-ui/SKILL.md` |
| Text overflows flex/grid cell | Default `min-width: auto` | `min-width: 0` (`minmax(0, 1fr)` in grid) | `emilkowalski/skills@cdc447a:skills/break-ui/SKILL.md` |
| Email/URL breaks row | No break opportunities | `overflow-wrap: anywhere` (not `break-all`) | `emilkowalski/skills@cdc447a:skills/break-ui/SKILL.md` |
| Status badge wraps to 2 lines | Badge allowed to wrap | `white-space: nowrap; flex-shrink: 0` | `emilkowalski/skills@cdc447a:skills/break-ui/SKILL.md` |
| Avatar drifts on multi-line row | `align-items: center` | `align-items: flex-start` once text wraps | `emilkowalski/skills@cdc447a:skills/break-ui/SKILL.md` |

- **Field-specific truncation policy:**
  - **Wrap** primary identifiers (names, detail titles).
  - **End-truncate** secondary metadata, paired with `title`/tooltip or detail view.
  - **Middle-truncate** filenames, paths, and hashes (`Q3-report…v12.pdf`) where suffixes carry the distinction.
  - **Clamp** (`line-clamp-2`) multi-line card previews; **never truncate** numbers, money, or dates (`emilkowalski/skills@cdc447a:skills/break-ui/SKILL.md`).
- **Worst-case data checks:** Test hyphenated/diacritic names (`Đặng Thị Ngọc Hân`), grapheme-safe initials via `Intl.Segmenter` skipping suffixes (`Jr`/`III`), missing avatars (`onError` initials fallback + `object-fit: cover`), `0`/`1`/`1,284` counts, and `dir="rtl"` (`emilkowalski/skills@cdc447a:skills/break-ui/CATALOG.md`).

### Visual Hierarchy in Tables, Filters, Forms & Settings
- **Hairline-first density & direct inline chart labels:** Default to whitespace and `1px` hairline dividers over wrapped cards or status-pill sprawl, and place series/value labels directly inline on charts and sparklines instead of detached legend boxes (`research/42-findings-universal-anti-slop-bench.md`).
- **URL as state & list virtualization:** Persist filters, tabs, sort, pagination, and expanded panels in URL query params (deep-linkable via `nuqs` or router params); use `<a>`/`<Link>` for navigation (preserving Cmd/Ctrl/middle-click); virtualize tables/lists past ~50–1,000 rows (`Virtuoso`, `virtua`, or `content-visibility: auto`) (`vercel-labs/agent-skills@5a37a63:skills/web-design-guidelines/references/command.md`; `emilkowalski/skills@cdc447a:skills/pick-ui-library/SKILL.md`).
- **Form ergonomics (beyond `ui-baseline`):**
  - Never block paste (`onPaste` + `preventDefault`); declare `name`, `autocomplete` (`"off"` on non-auth inputs), `type`, `inputmode`, `enterkeyhint`, and `spellCheck={false}` on codes/emails/usernames (`vercel-labs/agent-skills@5a37a63:skills/web-design-guidelines/references/command.md`; `emilkowalski/skills@cdc447a:skills/mobile-native/SKILL.md`).
  - Make checkbox/radio + label a single contiguous hit target; keep submit enabled until request start (spinner while in-flight); warn on unsaved navigation (`beforeunload`/router guard).
  - Use specific action verbs (`"Save API Key"`, never `"Continue"`), active voice, and placeholders showing example syntax ending in `…` (`vercel-labs/agent-skills@5a37a63:skills/web-design-guidelines/references/command.md`).
- **Mobile-browser app floor:** Use `100dvh` for app shells (`100svh` for heroes — never `100vh`), `font-size: 16px` minimum on inputs under `@media (pointer: coarse)` to stop iOS zoom without disabling pinch-zoom, `touch-action: manipulation`, `-webkit-tap-highlight-color: transparent`, `overscroll-behavior: contain` inside sheets/modals, `viewport-fit=cover` + `env(safe-area-inset-*)`, `user-select: none` on controls only (never `body`), and `@media (hover: hover) and (pointer: fine)` around every `:hover` rule (`emilkowalski/skills@cdc447a:skills/mobile-native/SKILL.md`).
- **Headless primitives over hand-rolled widgets:** Default to `@base-ui/react` (dialogs, popovers, menus, drawers), `Sonner` (toasts), `cmdk` (`⌘K` palettes), `input-otp`, and `NumberFlow` (animated counters) (`emilkowalski/skills@cdc447a:skills/pick-ui-library/SKILL.md`).

### Cross-Session `DESIGN.md` Token Consistency
- **Distill corrections at the component-class level:** Capture explicit user corrections, silent edits, repeated nudges, and reverts into root `DESIGN.md` under `Surfaces · Color · Typography · Spacing & layout · Motion · Interaction · Copy` — generalized to component classes (e.g., "Raised surfaces"), never single instances or blanket universals (`emilkowalski/skills@cdc447a:skills/learn-taste/SKILL.md`).
- **Strict, self-contained rule format:** Write exact token names, `always`/`never` phrasing, the `Why`, and a dated quote comment so fresh agents need zero chat history (`emilkowalski/skills@cdc447a:skills/learn-taste/SKILL.md`):
  ```md
  - **Raised surfaces (cards, popovers, menus) use `shadow-raised`, never a solid border.**
    Why: solid borders look flat and heavy; semi-transparent shadows adapt across both themes.
    <!-- 2026-11-12: "no, semi-transparent shadow, not a border" -->
  ```
- **Enforce loading & mechanical checks:** Add `Before building or changing UI, read DESIGN.md.` to `AGENTS.md`/`CLAUDE.md`; promote code-matchable bans (raw hex, forbidden properties) to lint rules or tests; split any `DESIGN.md` section over ~40 lines into a scoped project skill (`emilkowalski/skills@cdc447a:skills/learn-taste/SKILL.md`).

