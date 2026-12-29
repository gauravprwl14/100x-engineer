# Findings: Universal Anti-Slop visual grammar + design-craft benchmark

**Answer:** Combining the Universal Anti-Slop Design OS (noun-in-a-box bans, 60/40 spatial metaphors, inline chart labels, and zero-friction aesthetic routing) with our existing `design-craft` engineering floor (OKLCH tinted themes, Emil Kowalski motion physics, WCAG AA contrast, and 390px reflow) raised blind visual/engineering judge scores from **6.58 to 8.50 of 10 (+1.92)** across 3 real UI surfaces while holding deterministic blocking failures to **1** (vs **13** for the standalone Design OS prompt).

Window: 2026-12-29 (UTC). Builders: 9 isolated subagents (`3 arms x 3 tasks`, same model);
audits: `100x design_slop_check --html` (17 static + 5 live headless Chrome CDP rules);
judges: 3 fresh blind subagents inspecting rendered `1440x900`, `1440x2200`, and `390x844`
Chrome screenshots plus HTML source.

## Setup

| Item | Value |
|---|---|
| Arms | `baseline_old` (`design-craft` on `main`), `gemini_os_raw` (standalone Universal Anti-Slop Design OS), `merged_v2` (integrated Design OS + `design-craft` floor) |
| Tasks | `t1_portfolio` (real personal portfolio data), `t2_dashboard` (interactive PR gate console with 7d chart, long names, Live/Empty/Error states), `t3_launch_explainer` (`100x` launch page with Hidden Depth 15/85, 5-station bottleneck, and Before/After visuals) |
| Scoring | Deterministic `design_slop_check --html` (static + Chrome CDP) + blind judge per task on 4 dimensions (0-10 each): Anti-Slop Craft, Motion & Taste, Spatial Clarity, Responsive & Engineering Floor |

## Results

| Arm | Overall mean | Anti-Slop | Motion & taste | Spatial clarity | Resp & eng | Blocking fails | Advisory fails |
|---|---:|---:|---:|---:|---:|---:|---:|
| `baseline_old` | **6.58** | 6.40 | 6.60 | 6.13 | 7.20 | 1 | 13 |
| `gemini_os_raw` | **8.38** (+1.80) | **9.10** | **8.77** | **8.60** | 7.03 | **13** | 14 |
| `merged_v2` | **8.50** (+1.92) | 8.67 | 8.23 | 8.47 | **8.63** | **1** | **10** |

| Task | `baseline_old` | `gemini_os_raw` | `merged_v2` |
|---|---:|---:|---:|
| `t1_portfolio` (landing) | 6.75 (1 blk / 8 adv) | 8.73 (1 blk / 8 adv) | 8.23 (**0 blk** / **3 adv**) |
| `t2_dashboard` (web-app) | 6.80 (0 blk / 2 adv) | 7.65 (3 blk / 3 adv) | **8.88** (**0 blk** / 4 adv) |
| `t3_launch_explainer` (landing+visuals) | 6.20 (0 blk / 3 adv) | 8.75 (9 blk / 3 adv) | 8.40 (1 blk / 3 adv) |

## What moved the scores

- **Why `baseline_old` lost all 3 tasks (6.58):** boxed card/pill chrome on the portfolio and
  dashboard, a dual-axis chart with a separate legend and tiny mobile labels, boxes-and-arrows
  diagrams on the launch explainer, and unbounded `min-height: calc(100svh - 60px)` heroes
  leaving ~65% vertical voids on tall desktop viewports.
- **Why `gemini_os_raw` cannot replace `design-craft` (13 blocking fails):** without an
  engineering floor it shipped `146px` and `4px` horizontal overflow at `390px`, `3.6:1`
  sub-AA muted contrast, missing `prefers-reduced-motion`, unguarded `opacity: 0` reveal
  traps, six eyebrow kickers, and raw `#000000`/`#FFFFFF` grounds.
- **Why `merged_v2` won overall (8.50, 1 blocking fail):** kept zero 390px overflow, zero
  WCAG contrast failures, zero reveal traps, and verified OKLCH themes while adopting
  hairline density, inline-labeled charts, spatial metaphors, and noun-in-a-box bans.
- **Follow-up folded into the skill:** `gemini_os_raw` edged `merged_v2` on pure visual
  geometry (`9.10` vs `8.67`) where it kept the full 7-row Idea -> Spatial Metaphor table
  and 60/40 blur test intact. `skills/design-craft/references/visuals.md` ships that full
  table alongside verified `catalog.json` theme mappings, `landing.md` caps hero height
  (`min(88svh, 860px)`), and `slop_check.py` adds mechanical checks for `#0F172A`+`#2563EB`,
  3-column noun-in-a-box icon-card grids, and tilted text gimmicks.

## Limits

- Small sample (`n=3` tasks, 1 run per arm per task, single builder/judge model family), so
  exact deltas are directional; the consistent ~2-point jump across all 3 surfaces and the
  13-vs-1 deterministic CDP blocking split are the actionable signal.
