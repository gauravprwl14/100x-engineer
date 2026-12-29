# Interactive Craft, Chameleon Palettes & Spatial Explorers

> Load on demand when building tactile portfolios, developer playgrounds, launch showpieces,
> or multi-lens data explorers (`SOURCE: original`, enforcing the engineering floor from
> `research/38-findings-anti-slop-design-corpus.md` and
> `research/42-findings-universal-anti-slop-bench.md`). Pair with
> `skills/design-craft/templates/tactile-showcase.html` for a working reference implementation.

## 1. Contextual Multi-Palette Chameleon Engine

Seed **one** `--color-accent` per domain or chapter (`data-chapter` / `data-domain`) and
derive tinted neutral washes (`--s0..--s3`, `--deep`, `--border`) via `color-mix(in oklch, …)`.
Never compute button foreground contrast by guesswork — pair every chapter accent with an
explicit WCAG AA (`>= 4.5:1`) `--color-accent-ink` token:

```css
:root {
  --ink: oklch(19% 0.012 255);
  --base-paper: oklch(97.5% 0.008 85);
  --color-accent: oklch(46% 0.16 250);
  --color-accent-ink: oklch(98.5% 0.005 85); /* verified >= 4.5:1 on --color-accent */
  --s0: color-mix(in oklch, var(--base-paper) 96%, var(--color-accent));
  --s1: color-mix(in oklch, var(--base-paper) 91%, var(--color-accent));
  --s2: color-mix(in oklch, var(--base-paper) 84%, var(--color-accent));
  --s3: color-mix(in oklch, var(--base-paper) 74%, var(--color-accent));
  --deep: color-mix(in oklch, oklch(18% 0.02 255) 78%, var(--color-accent));
}
[data-chapter="systems"] { --color-accent: oklch(52% 0.17 34); --color-accent-ink: oklch(98.5% 0.004 85); }
[data-chapter="studio"]  { --color-accent: oklch(72% 0.15 72); --color-accent-ink: oklch(16% 0.015 85); }
```

- **Auto-inverting floating chrome (`.inv`):** Observe every dark or saturated section
  (`[data-surface="deep"]`) with an `IntersectionObserver` anchored to the dock/wordmark band
  and toggle `.inv` on floating chrome so pill surfaces flip cleanly (`background: var(--s0);
  color: var(--ink)` over `--deep`, and `background: var(--deep); color: var(--s0)` over `--s0`).

## 2. Multi-Lens Data Explorer IA

Replace linear marketing funnels with **one canonical structured dataset** exposed through
4–6 synchronized mental models sharing live state (selection, active filter, URL hash):

| Lens | User job | Synchronized state behavior |
|---|---|---|
| **Guided Path** | First-time orientation in order | Steps through core sequence; highlights active item across all lenses |
| **Lens Picker / Self-Diagnosis Quiz** | "Which part applies to me?" | 2–3 constraint questions filter the shared dataset and jump to matching items |
| **Tactile 3D Shelf + "Light up" Search** | Visual browsing & instant recall | Typing in the shelf filter dims non-matches (`opacity: 0.25`) and lifts matches |
| **Interactive Systems Composer** | Try combining parts before committing | Clicking stack nodes swaps real modules and emits runnable code/config/cost |
| **Constellation Graph** | Inspect dependencies & clusters | Interactive SVG nodes (`tabindex="0"`, `role="button"`) highlight connected edges |
| **`Ctrl K` / `⌘K` Instant Search** | Expert direct jump | Zero-animation (`0ms`) command palette filtering the same dataset (`motion.md`) |

## 3. Tactile CSS `preserve-3d` & Isometric 2.5D Craft

Build physical metaphors (book spines, boxed software kits with lids, stacked isometric tiles)
in pure CSS without heavy WebGL bundles — and keep flat 2D text upright:

```css
.shelf { perspective: 1100px; }
.book[data-tactile="3d"] {
  transform-style: preserve-3d;
  transition: transform 420ms cubic-bezier(0.2, 0.9, 0.2, 1);
}
@media (hover: hover) and (pointer: fine) {
  .book[data-tactile="3d"]:hover,
  .book[data-tactile="3d"]:focus-visible { transform: rotateY(-18deg) translateY(-6px); }
}
@media (prefers-reduced-motion: reduce) {
  .book[data-tactile="3d"] { transition: none; transform: none; }
}
```

- **Semantic opt-in markers:** Tag intentional 3D physical objects with `data-tactile="3d"`
  and schematic/isometric interactive SVG boards with `data-diagram` or `data-spatial` so
  `slop_check.py` distinguishes tactile craft from flat tilted-text gimmicks and cartoon SVGs.
- **Interactive isometric boards:** Use lightweight SVG or Canvas2D where clicking a node
  swaps a real stack part (model, runtime, store, deploy target) and updates a live output pane.
- **Keyboard & list fallback (mandatory):** Every 3D object and diagram node must be reachable
  via `Tab` (`<button>` or `tabindex="0" role="button"` + `Enter`/`Space`), carry an explicit
  `:focus-visible` ring, and expose a synced flat list/summary view for screen readers.

## 4. Poster-First Ambient Shaders & Canvas

Live canvases routinely blow LCP past `4.0s` (`research/38-findings-anti-slop-design-corpus.md`).
Keep first paint under `1.2s` by separating the static poster from runtime animation:

1. **Instant static poster:** Paint the hero with a pure CSS analogous gradient/tonal surface
   (or inline SVG poster) on frame 0 — zero JS required to read the H1 and primary CTA.
2. **Deferred hydration:** Boot WebGL/Canvas2D only after `requestIdleCallback` (or
   `IntersectionObserver` entry) and pause `requestAnimationFrame` whenever the canvas leaves
   the viewport or `document.hidden` is true.
3. **Explicit Play/Pause (`❚❚` / `▶`) control:** Every ambient loop ships a visible toggle
   button (`aria-pressed`, `aria-label="Pause ambient motion"`).
4. **Reduced-motion freeze:** When `matchMedia('(prefers-reduced-motion: reduce)').matches`
   is true, skip initializing the loop completely and leave the static CSS poster rendered.

## 5. Context-Inverting Floating Dock + Circular `clip-path` Bento Menu

Combine a compact bottom pill dock with a full-screen visual bento navigator:

- **Floating bottom pill dock:** Fixed `bottom: max(16px, env(safe-area-inset-bottom))` pill
  holding `↑` (back to top), 3–4 chapter/lens shortcuts, `Ctrl K` search trigger, and a live
  scroll-progress pill. Flip its contrast via `.inv` over dark/saturated sections.
- **Circular `clip-path` bento menu:** Reveal the full-screen visual overview with a
  compositor-only `clip-path: circle(0% at var(--ox) var(--oy))` → `circle(150% at var(--ox) var(--oy))`
  transition (`520ms cubic-bezier(0.2, 0.9, 0.2, 1)`, `emilkowalski/skills@cdc447a:skills/animation-performance/SKILL.md`).
  Populate bento tiles with live miniature previews of each lens; trap focus while open, close
  on `Escape`, and swap to an instant opacity reveal under `prefers-reduced-motion: reduce`.
- **Zero wordmark / H2 collision (mandatory):** Fixed top-left wordmarks or nav pills must
  never overlap section `<h2>` headings on anchor jumps or short viewports:

```css
:root { --chrome-top: 64px; }
html { scroll-padding-top: calc(var(--chrome-top) + 24px); }
section[id] { scroll-margin-top: calc(var(--chrome-top) + 24px); padding-top: max(calc(var(--chrome-top) + 24px), 5rem); }
```
