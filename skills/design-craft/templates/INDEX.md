# Design Craft Reference Templates

Zero-dependency, slop-gate-verified interactive HTML/CSS/JS starters demonstrating concrete layout, motion, and accessibility mechanics under `skills/design-craft/`.

## Template Catalog

| Template | Primary Pattern | What It Demonstrates |
| --- | --- | --- |
| [`tactile-showcase.html`](tactile-showcase.html) | Interactive editorial & technical showcase | 3-domain OKLCH/`color-mix()` palette switcher (`:root` token-only), poster-first Canvas2D ambient hero with explicit pause control, role/depth visitor lens picker, pure CSS `preserve-3d` monograph spine shelf with live highlight dimming, interactive isometric SVG architecture composer with live TOML output, context-inverting floating bottom dock, full-screen `clip-path: circle()` bento menu, and `⌘K` / `/` search modal. |
| [`multi-lens-explorer.html`](multi-lens-explorer.html) | Multi-lens single-dataset explorer | One canonical `<script type="application/json">` dataset driving four synchronized views sharing `try/catch` `localStorage` completion and bookmark state: (1) Guided Track checklist with live `%` progress bar, (2) Tactile Index Shelf with instant highlight filter, (3) Topic Relationship Matrix without boxes-and-arrows, and (4) zero-animation `Ctrl K` / `/` keyboard search overlay. |

## Preview & Verification

Open either file directly in a browser, or run the full static + live headless Chrome CDP gate (both desktop `1280×800` and mobile `390×844` under `prefers-reduced-motion: reduce`):

```bash
100x design_slop_check --html skills/design-craft/templates/tactile-showcase.html --strict
100x design_slop_check --html skills/design-craft/templates/multi-lens-explorer.html --strict
```

Both templates must exit `0` under `--strict` (0 blocking findings and 0 advisory findings).

## Mode C Originality Rule

Treat these templates as **structural mechanics references**, never as copy-paste skins (see `skills/design-craft/references/patterns.md` §4):

1. **Max-1-system rule:** Borrow at most **one** major system (palette architecture, type scale, or interaction mechanic) from a reference template when building a production surface.
2. **Ownable signature move:** Replace all domain tokens, fictional copy, SVG geometry, and data shapes with concrete artifacts native to the target product.
3. **Cover-the-logo test:** Hide the brand name — if the finished page still looks like `tactile-showcase.html` or `multi-lens-explorer.html`, revise palette, typography, and layout posture before shipping.
