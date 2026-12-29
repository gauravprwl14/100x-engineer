# Motion Physics & Subtraction Craft Reference

### Easing Curves & Interruptible Spring Physics
- **Easing decision order (critical corpus finding):**
  - **Entering OR exiting → `ease-out`** (starts fast, feels responsive). **Never use `ease-in` on UI elements** — even on exits, `ease-in` delays initial movement right when the user is watching and reads as lag; use `ease-out` and make exits ~20% faster than enters (`emilkowalski/skills@cdc447a:skills/emil-design-eng/SKILL.md`; `emilkowalski/skills@cdc447a:skills/animate/SKILL.md`; `emilkowalski/skills@cdc447a:skills/animate-expo/RECIPES.md`). *(Deliberately supersedes legacy Material guidance prescribing `ease-in` for exits.)*
  - **Moving or morphing on screen → `ease-in-out`.**
  - **Hover / color change → `ease`.**
  - **Constant motion or time progress (marquees, progress bars, hold-to-confirm) → `linear`** (`emilkowalski/skills@cdc447a:skills/animate/SKILL.md`).
- **Exact custom cubic-beziers (built-in CSS/RN curves are too weak):**
  ```css
  --ease-out:    cubic-bezier(0.23, 1, 0.32, 1);     /* UI enter, exit, press */
  --ease-in-out: cubic-bezier(0.77, 0, 0.175, 1);    /* on-screen movement / morph */
  --ease-drawer: cubic-bezier(0.32, 0.72, 0, 1);     /* edge-attached iOS sheet (500ms) */
  /* floating (non-edge) drawer override: 200ms cubic-bezier(0.165, 0.84, 0.44, 1) */
  ```
  In Reanimated 4.1.1/4.5.1, CSS transitions require `cubicBezier(...)` (raw `'cubic-bezier(...)'` strings are rejected), while `withTiming` uses `Easing.bezier(...)` (`emilkowalski/skills@cdc447a:skills/animate/SKILL.md`; `emilkowalski/skills@cdc447a:skills/gestures/SKILL.md`; `expo/skills@a857fb5:plugins/expo/skills/expo-animation/SKILL.md`).
- **Interruptible spring physics:** Use springs for any drag, fling, or redirectable interaction — springs preserve live velocity on interruption, whereas `@keyframes` restart from zero (`emilkowalski/skills@cdc447a:skills/apple-design/SKILL.md`; `emilkowalski/skills@cdc447a:skills/gestures/SKILL.md`). Prefer Apple's designer parameters (`dampingRatio` + `response`, or Motion's `bounce` + `duration`):
  - Critically damped default (zero bounce): `{ duration: 400, dampingRatio: 1 }` / Motion `{ type: "spring", bounce: 0, duration: 0.4 }`.
  - Momentum release / flick / sheet: `{ duration: 300, dampingRatio: 0.8, velocity }` / Motion `{ type: "spring", duration: 0.5, bounce: 0.2 }` (keep bounce `0.1–0.3` and **only** when a gesture imparted force; add `overshootClamping: true` at hard edges) (`emilkowalski/skills@cdc447a:skills/apple-design/SKILL.md`; `emilkowalski/skills@cdc447a:skills/animate-expo/SKILL.md`).
- **Physicality & spatial consistency:**
  - Never animate from `scale(0)` — start at `scale(0.9–0.97)` + `opacity: 0` (`emilkowalski/skills@cdc447a:skills/emil-design-eng/SKILL.md`).
  - Anchor popovers, dropdowns, menus, and tooltips to their trigger with `transform-origin: var(--transform-origin)` (modals stay centered) (`emilkowalski/skills@cdc447a:skills/animate/SKILL.md`).
  - Pressable feedback is `:active { transform: scale(0.97) }`; exit along the exact axis of entry; prefer CSS transitions + `@starting-style` over `@keyframes` for rapidly-triggered UI (toasts, toggles); mask stubborn crossfades with subtle `filter: blur(2px)` (`<20px`) (`emilkowalski/skills@cdc447a:skills/emil-design-eng/SKILL.md`).

### Duration Budgets & Choreography (Two Explicit Lanes)
Split motion decisions by **surface lane** — never apply showcase durations to 100+/day
product controls, and never confuse purposeful compositor-only showcase choreography with
AI bounce/pulse slop (`emilkowalski/skills@cdc447a:skills/animate/SKILL.md`; `SOURCE: original`).

#### Lane A — Utility / Operate UI (Product, Dashboards, Forms)
- **Strict cap: stay under `300ms`**, zero bounce, and aggressive subtraction on 100+/day
  interactions (all Emil Kowalski rules below remain unchanged):

| Surface / Interaction | Duration Budget | Notes | Citation |
|---|---|---|---|
| Button press feedback | `100–160ms` (`100–150ms` mobile) | `:active { scale(0.97) }`, `ease-out` | `emilkowalski/skills@cdc447a:skills/animate/SKILL.md` |
| Tooltips, small popovers | `125–200ms` | `[data-instant]` → `0ms` after first | `emilkowalski/skills@cdc447a:skills/emil-design-eng/SKILL.md` |
| Dropdowns, selects, layout swaps | `150–250ms` (cap `<300ms`) | Exits ~20% faster than enters | `emilkowalski/skills@cdc447a:skills/animate/SKILL.md` |
| Modals, drawers, sheets (exception) | `200–500ms` (`~300ms` spring) | Edge-attached sheet `500ms`; floating `200ms` | `emilkowalski/skills@cdc447a:skills/gestures/SKILL.md` |
| Toasts (exception) | `400ms ease` web; `≤300ms` native | Enter/exit same edge; exit `250ms` native | `emilkowalski/skills@cdc447a:skills/animate-expo/RECIPES.md` |

- **Asymmetric timing:** Slow and `linear` where the user decides (hold-to-confirm: `2s linear` via `clip-path: inset(0 100% 0 0)`), snappy `200ms ease-out` on cancel/release (`emilkowalski/skills@cdc447a:skills/emil-design-eng/SKILL.md`).
- **Choreography discipline:** Enforce **one entrance per container** (never slide a panel AND stagger its children); make exits simultaneous and shorter; use `AnimatePresence mode="popLayout"` so exiting items vacate layout immediately; cap occasional group staggers at non-uniform shrinking `30–80ms` steps (`~300ms` total) without blocking interaction (`emilkowalski/skills@cdc447a:skills/choreograph/SKILL.md`).

#### Lane B — Expressive / Showcase Choreography (Launch Pages, Interactive Portfolios, Explorers)
- **Sanctioned `400–700ms` compositor-only choreography** using a signature deceleration curve
  (`--ease-showcase: cubic-bezier(0.2, 0.9, 0.2, 1);`, zero overshoot/bounce) for low-frequency
  spatial transitions (`SOURCE: original`; `skills/design-craft/references/interactive-craft.md`):

| Showcase Move | Budget & Curve | Guardrails (mandatory) |
|---|---|---|
| Circular `clip-path` bento menu wipe | `450–600ms` `cubic-bezier(0.2, 0.9, 0.2, 1)` | Origin anchored to trigger; instant opacity fallback under reduced motion |
| Masked display reveal | `500–700ms` `cubic-bezier(0.2, 0.9, 0.2, 1)` | `translateY(105%)` inside `overflow: clip`; never hide rest content without `.js` / `@starting-style` guard |
| CSS `preserve-3d` physical tilt (book/box/tile) | `400–500ms` `cubic-bezier(0.2, 0.9, 0.2, 1)` | Gate hover with `@media (hover: hover) and (pointer: fine)`; mark `data-tactile="3d"` |
| SVG `stroke-dashoffset` flow pulse | `600–1400ms` `linear` / `ease-out` | Signal active data flow in schematic `data-diagram` only; never decorative pulsing dots |
| Ambient shader / Canvas2D backdrop | Continuous (`<=30–60fps`, paused offscreen) | Instant CSS poster first (`<1.2s` LCP), explicit Play/Pause (`❚❚`) control, static poster under `prefers-reduced-motion: reduce` |

- **Non-negotiable Lane B floor:** Every ambient loop MUST expose an explicit Play/Pause control,
  and every Lane B transition MUST collapse to an instant-static fallback (zero translation,
  zero 3D tilt, static poster) under `@media (prefers-reduced-motion: reduce)`. Never leak Lane B
  durations into Lane A controls (`⌘K` palettes, tabs, buttons, form inputs stay `<300ms` or `0ms`).

### Compositor-Only Performance (16.7ms @ 60Hz / 8ms @ 120Hz)
- **Animate `transform` and `opacity` only** (sanctioned exceptions: `clip-path`, measured accordion `height`, and an out-of-flow childless pill's `width` to preserve corner radius). Ban `transition: all`, layout properties (`width`/`height`/`margin`/`padding`/`top`/`left`), animated `box-shadow` (use `filter: drop-shadow()` or crossfade a static layer), animated `BlurView` intensity, and Android `elevation` (`emilkowalski/skills@cdc447a:skills/animation-performance/SKILL.md`; `emilkowalski/skills@cdc447a:skills/animate-expo/SKILL.md`).
- **Off-main-thread execution:** Use CSS transitions/animations or WAAPI (`element.animate()`) whenever motion overlaps navigation, hydration, or fetching; in Motion `<14.2` animate full `transform` strings (`layout`/`layoutId` stay on main thread in every version). Never `setState` per frame (`ref.current.style.transform` or motion/shared values) (`emilkowalski/skills@cdc447a:skills/animation-performance/SKILL.md`).
- **Hidden traps:** **Never animate an inherited CSS variable on a parent** (recalculates styles for every descendant — set `transform` directly on the element); keep animated `blur()` under `20px`; add `will-change: transform` only after observing a 1px shift or measured dropped frames (`emilkowalski/skills@cdc447a:skills/animation-performance/SKILL.md`).

### Gesture Velocity Tracking & Direct Manipulation
- **Track phase (pointer down):** Map position **1:1** to pointer with zero easing, springs, or transitions (`[data-swiping] { transition: none }`), using `setPointerCapture`, preserved grab offset, multi-touch guard (`if (isDragging) return`), axis-scoped `touch-action` (`pan-y`/`pan-x`), and linked backdrop opacity derived from the same motion value (`emilkowalski/skills@cdc447a:skills/apple-design/SKILL.md`; `emilkowalski/skills@cdc447a:skills/gestures/SKILL.md`).
- **Release phase (pointer up) & physics primitives:** Dismiss on **distance OR velocity** (web flick `|distance| / elapsedMs > 0.11`), project resting endpoints with Apple's exponential decay, resist past boundaries with rubber-banding, and hand release velocity to the settling spring from the live on-screen transform (`cancelAnimation` + capture on re-grab) (`emilkowalski/skills@cdc447a:skills/apple-design/SKILL.md`; `emilkowalski/skills@cdc447a:skills/animate-expo/RECIPES.md`):
  ```js
  const project    = (v, d = 0.998) => ((v / 1000) * d) / (1 - d);
  const rubberband = (o, dim, c = 0.55) => (o * dim * c) / (dim + c * Math.abs(o));
  ```

### When to REMOVE Animations (Subtraction Gate)
- **Reverse the burden of proof:** Keep an animation only if it names a purpose (`feedback`, `spatial consistency`, `state indication`, `preventing jarring change`, `explanation`, or rare-only `delight`) and survives the frequency gate (`emilkowalski/skills@cdc447a:skills/remove-animations/SKILL.md`):
  - **DELETE (100+/day & keyboard-initiated):** Command palettes (`⌘K` like Raycast), keyboard shortcuts, focus jumps, arrow-key nav, tab switches (`animation: 'none'`), and in-app route transitions.
  - **DELETE (subsequent toolbar tooltips):** First hover waits + enters in `125ms`; once open, adjacent tooltips apply `[data-instant] { transition-duration: 0ms }` with zero delay.
  - **DELETE (scroll fade-in on every section):** Repeated `whileInView` / IntersectionObserver / AOS reveals hold content back from fast scrollers.
  - **DELETE (functional data & decoration):** Charts redrawing from zero on mount/refresh, numbers counting up on load (animate only real user-triggered deltas), table rows animating in, infinite pulse/glow loops, and spinners/shimmers on `<300ms` loads.
  - **REDUCE (tens/day):** Hover scale/lift → color/opacity only (`≤150ms`); frequent slide/scale → `150ms` opacity fade; UI motion `>300ms` → `200–250ms` (`emilkowalski/skills@cdc447a:skills/emil-design-eng/SKILL.md`; `emilkowalski/skills@cdc447a:skills/remove-animations/SKILL.md`).
- **Reduced motion & removal hygiene:** Under `prefers-reduced-motion: reduce` / `useReducedMotion()`, drop translation, scale, parallax, bounce, stagger delays, and decorative loops while keeping short opacity/color fades (`animation: 'fade'` on native stacks); gate hover motion with `@media (hover: hover) and (pointer: fine)`. When deleting an animation, always strip its hidden start state (`opacity: 0` / `initial`), `onAnimationEnd`/`onExitComplete` timers, and orphaned `motion.*` wrappers (`emilkowalski/skills@cdc447a:skills/remove-animations/SKILL.md`; `emilkowalski/skills@cdc447a:skills/choreograph/SKILL.md`; `vercel-labs/agent-skills@5a37a63:skills/web-design-guidelines/references/command.md`).
