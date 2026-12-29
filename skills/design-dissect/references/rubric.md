# Design Dissect Rubric & Schema

Reference specification for `skills/design-dissect/SKILL.md` and `scripts/design_dissect.py`.
Loaded on demand when authoring or fixing a `dissection.json` dossier.

## Contents

| # | section | what it answers |
|---|---|---|
| 1 | [dissection.json schema](#dissectionjson-schema) | required top-level keys, field types, and allowed enum values |
| 2 | [Telemetry probe fields](#telemetry-probe-fields) | what `100x design_dissect probe` measures and how to map it |
| 3 | [Screenshot-only grading rules](#screenshot-only-grading-rules) | which metrics must be graded `inferred` when no live DOM was probed |
| 4 | [Slop vs. craft rubric](#slop-vs-craft-rubric) | how to classify `not-slop`, `mixed`, and `ai-slop` with rule IDs |
| 5 | [Skill capability & gap audit rubric](#skill-capability--gap-audit-rubric) | `can_build` thresholds, rule citation syntax, and concrete vs. vague changes |
| 6 | [Mode C originality guard](#mode-c-originality-guard) | how to extract transferable mechanics without cloning a brand |

## `dissection.json` schema

Top-level required keys (all validated by `100x design_dissect check`):

| key | type | constraints |
|---|---|---|
| `schema` | integer | `1` |
| `slug` | string | `^[a-z0-9][a-z0-9-]{0,63}$`, matches folder name |
| `target` | object | `name` (required), `url` or non-empty `screenshots`, `mode` (`live \| screenshot \| hybrid`), `surface`, `viewports`, `telemetry` |
| `slop_verdict` | object | `verdict` (`not-slop \| mixed \| ai-slop`), `summary` (>=8 chars), non-empty `evidence`, optional `slop_rules_triggered` / `slop_rules_clean` (exact `slop_check.py` rule IDs) |
| `craft_signals` | array | non-empty; each item: `id`, `category`, `signal`, `why_not_slop`, `grade` (`verified \| inferred`), `evidence` |
| `motion_map` | array | each item: `id`, `name`, `trigger`, `easing`, `duration_ms`, `properties`, `reduced_motion_handled`, `grade` (`verified \| inferred`), `evidence` |
| `engineering_floor` | array | non-empty; each item: `check`, `skill` (installed skill name), `status` (`pass \| fail \| inferred`), `evidence` |
| `capability_matrix` | array | non-empty; each item: unique `id`, `pattern`, `can_build` (`yes \| partial \| no`), non-empty `skill_refs` (installed skills), optional `slop_rule_refs` (`slop_check.py` IDs), optional `blocked_by_rules` (`slop_check.py` IDs or `<skill>#rule-<n>`), `notes` |
| `skill_gaps` | array | must cover EVERY `capability_matrix` item with `can_build` in `("partial", "no")`; each item: `id`, `capability_id`, `severity` (`critical \| high \| medium \| low`), `kind` (`blocked-rule \| missing-pattern \| template-gap \| check-gap`), `target_file` (`skills/...`, `scripts/...`, or `tests/...`), optional `blocked_by`, concrete `change` (>=15 chars, no vague lead-ins) |
| `template_candidates` | array | each item: `id`, `name`, `mechanic`, `target_surface`, `originality_guard` (`borrowed_system`, non-empty `rejected_clone_elements`, `signature_move`) |

## Telemetry probe fields

Run `100x design_dissect probe` and execute the printed IIFE in the target page's browser
console (or `preview_evaluate`) at both desktop (`1440×900` or `1280×800`) and mobile
(`390×844`) viewports. Map the returned JSON into `target.telemetry`:

- **Layout:** `sections`, `scroll_height`, `mobile_overflow_px`, `small_targets_under_24px`
- **Color engine:** `css_custom_properties`, `color_mix_calls`, `oklch_calls`, `body_bg`, `body_color`
- **Typography:** `loaded_fonts`, `h1_count`, `h1_family`, `h1_size_px`, `body_size_px`, `h1_to_body_ratio`
- **Motion:** `keyframes_count`, `keyframes`, `cubic_beziers`, `transition_all_rules`, `prefers_reduced_motion_rules`
- **Accessibility:** `landmark_total`, `focus_visible_rules`, `outline_none_without_focus_visible`, `unnamed_buttons`, `missing_alt_imgs`
- **Media:** `canvas_count`, `svg_count`, `max_svg_primitives`, `img_count`, `broken_imgs`, `video_count`
- **Performance:** `resource_count`, `transfer_kb`, `lcp_ms`, `cross_origin_stylesheets_skipped`

Note: when `cross_origin_stylesheets_skipped > 0`, mention it in `engineering_floor` evidence
so stylesheet-derived counts (`prefers-reduced-motion`, `:focus-visible`, `@keyframes`) are
interpreted honestly.

## Screenshot-only grading rules

When `target.mode == "screenshot"` (or `target.url` is empty), the browser DOM was never
probed. `100x design_dissect check` mechanically rejects claiming runtime certainty on static
images:

- Runtime-only `engineering_floor` checks (`prefers-reduced-motion`, `focus-visible`,
  `landmarks`, `unnamed-buttons`, `transfer-size`, `lcp`, `dom-contrast-aa`,
  `dom-empty-zero-visuals`) **must** use `status: "inferred"`.
- Any `motion_map` entry **must** use `grade: "inferred"` (not `"verified"`).
- Visual observations visible in the screenshot (type hierarchy, card nesting, palette tint,
  eyebrow spam, copy clichés) may be graded `"verified"` if the screenshot path is cited in
  `evidence`.

## Slop vs. craft rubric

Evaluate every reference against the 24 deterministic rules in
`100x design_slop_check` (19 static + 5 live DOM) AND the engineering floor:

- **`not-slop`**: zero blocking `slop_check.py` tells, intentional typography and tinted
  neutrals, domain-appropriate focal hierarchy, concrete copy with zero fabricated proof.
  Still record engineering-floor slips (e.g. missing `prefers-reduced-motion` or `:focus-visible`
  is common even on award-winning sites!).
- **`mixed`**: strong craft in one axis (e.g. editorial typography or crisp layout) paired
  with real slop tells (e.g. glow halos, eyebrow kickers, generic copy, or un-tokenized sprawl).
- **`ai-slop`**: collapses onto default generator clichés (purple/indigo gradients or
  slate-950 + blue-600, monoculture display font, 3-card noun-in-a-box wall, fake metrics,
  emoji icons, or buzzword hero copy).

## Skill capability & gap audit rubric

Grade every standout pattern/mechanic extracted from the reference:

| `can_build` | meaning | requires `skill_gaps`? |
|---|---|---|
| `yes` | Installed skills already teach the pattern and no rule falsely blocks it. | Optional |
| `partial` | Skills cover part of it, but a reference lane, token recipe, or rule refinement is missing or over-broad. | **Required** |
| `no` | Installed skills lack the pattern/architecture or an existing rule blocks it outright. | **Required** |

**Rule citation syntax in `blocked_by_rules` and `blocked_by`:**
- `slop_check.py` rule ID: exact key from `RULES` (e.g. `slop-glow-halo`, `dom-accent-sprawl-fold`).
- Skill rule citation: `<installed-skill>#rule-<n>` or `<installed-skill>:rule-<n>` (e.g. `design-craft#rule-6`).

**Concrete vs. vague `skill_gaps[].change`:**
- **Rejected (vague):** `"Consider improving motion guidance in design-craft"`, `"Enhance accessibility checks"`.
- **Accepted (concrete):** `"Add an ambient editorial motion lane (scroll-linked reveal with prefers-reduced-motion fallback and cubic-bezier(0.22, 1, 0.36, 1)) to skills/design-craft/references/motion.md"`.

## Mode C originality guard

Every entry in `template_candidates` must transfer the **mechanic or layout architecture**,
never the reference site's brand identity, visual theme, or copy:

1. `borrowed_system`: name the **one** major system borrowed from this source (e.g., `"horizontal stepped curriculum timeline with sticky chapter rail"`). Never borrow two major systems from the same reference.
2. `rejected_clone_elements`: list the concrete brand/look/copy elements explicitly discarded (e.g., `["brand neon-green palette", "specific headline copy", "custom mascot illustrations"]`).
3. `signature_move`: define the new, ownable interaction or structural twist that makes the extracted template belong to its target product rather than the reference.
