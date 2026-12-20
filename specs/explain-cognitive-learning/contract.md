# explain-cognitive-learning — contract

Pinned before parallel implementation (Wave 1, updated per `R-T0` architect review). Every producer (`scripts/flow.py`, `skills/explain/assets/*`, `skills/explain/*`, `tests/*`) implements this exact schema, DOM/CSS, and markdown contract.

## Contents

| section | answers | size |
|---|---|---|
| [1. Backward Compatibility Invariants](#1-backward-compatibility-invariants) | which guarantees preserve classic/readable pages, probes, and opt-in defaults | ~15 lines |
| [2. Schema 1 Additive Keys (`scripts/flow.py`)](#2-schema-1-additive-keys-scriptsflowpy) | every new key, shape, budget, validation rule, working-memory note, and `--evolution` CLI flag | ~100 lines |
| [3. Markdown Export Contract (`explain.md`)](#3-markdown-export-contract-explainmd) | exact section order, headings, `contents_answers()` alignment, and `checks`/callout rendering | ~25 lines |
| [4. Renderer & UI Contract (`flow-player.js`, `flow-player.css`, `system-map.js`)](#4-renderer--ui-contract-flow-playerjs-flow-playercss-system-mapjs) | exact HTML section order, DOM placement/wiring constraints, stepped focus, and CSS/a11y rules | ~65 lines |
| [5. Acceptance Criteria Mapping](#5-acceptance-criteria-mapping) | which task owns which files and acceptance criteria | ~15 lines |

## 1. Backward Compatibility Invariants

- `schema` remains `1`.
- Every new key is strictly optional.
- Classic pages (no `layout` key and no new keys) keep their existing DOM structure, `smoke-probe.js` contract, and `explain.md` structure; classic `light` pages that already carry `checks` (e.g., `stale-writeback` light) intentionally gain interactive `.check.light-check` cards per AC-6.
- Existing `"layout": "readable"` pages default to **New here (Full map)** (`data-entry="full"`) on initial load so `tests/flow/readable-probe.js` and `tests/flow/bench-picture.mjs` pass unchanged.
- `evolution` NEVER appears in starter output (unless `--evolution` is passed to `flow new`), and NEVER appears in HTML/CSS/Contents/`explain.md` unless `doc.evolution` is present.
- `lenses` NEVER appears unless `doc.lenses` is present; when present, `#sec-lenses` starts **closed** by default.

## 2. Schema 1 Additive Keys (`scripts/flow.py`)

Every object uses `check_keys` (strict unknown-key rejection with did-you-mean). `Text` is a non-empty string or `{"en": "...", "ja"?: "..."}`. All prose fields pass `check_prose` (`{{name}}` bare-number check) and titles/labels pass `check_jargon`. Generalize `validate_evidence_refs(loc, node, what, ctx, f)` to accept `what in ("link", "about", "visual aid", "evolution stage", "lens")` with matching finding text `<what> has no evidence: cite ev ids or tag it inferred`.

### 2.1 Top-level optional keys (added to `KEYS["top"][1]`)

| key | type | light budget | heavy budget | notes |
|---|---|---|---|---|
| `visual_aids` | list of VisualAid | ≤ 3 | ≤ 6 | optional; cognitive visual mental-model cards |
| `evolution` | object (Evolution) | 2–3 stages | 2–4 stages | strictly opt-in ONLY when user asks for iterative progression |
| `lenses` | list of Lens | ≤ 4 | ≤ 6 | optional collapsible real-world stress-test lenses |

### 2.2 Active Retrieval in `light` tier (`checks`)

- `checks` shape unchanged: `[{"scenario", "step", "q", "answer"}]`.
- Light tier supports `checks`:
  - Remove `"checks"` from the light-tier ignored-field `NOTE` (keep `"compare"` in that note).
  - Light budget: `LIGHT_CHECKS_MAX = 2` (recommended 1 micro-prediction). If `tier == "light"` and `len(checks) > 2`, emit finding: `over budget (light): N checks, max 2; keep 1-2 micro-predictions or use --tier heavy`.
  - Heavy tier: unrestricted (existing behavior).

### 2.3 Spatial Contiguity Callouts

- **`step.callouts`** (optional key on `KEYS["step"][1]`): non-empty list of 1–3 objects (`[]` is a finding; `KEYS["step-callout"] = ({"node", "text"}, set())`):
  - `node`: must exist in `nodes` (`unknown node '<id>'`) and be unique within that step's `callouts` (`duplicate callout for node '<id>'`).
  - `text`: `Text`, max 100 chars per language (`STEP_CALLOUT_MAX = 100`), checked by `check_prose` and `check_jargon` ("step callout").
- **`sys-part.callout`** (optional key on `KEYS["sys-part"][1]`): `Text`, max 80 chars per language (`SYSTEM_CALLOUT_MAX = 80`), checked by `check_prose` and `check_jargon` ("part callout").

### 2.4 `visual_aids` (Visual Learning Aids)

Non-empty list of 1–N objects (light ≤ 3, heavy ≤ 6; empty list `[]` is a finding). Unique `id` matching `ID_RX`.
Always check `isinstance(aid, dict)` and validate `kind in ("analogy", "contrast", "cards")` **before** indexing `KEYS["aid-" + kind]` so wrong-type fuzzing never raises.
Required on all kinds: `id`, `kind`, `title` (`Text`, ≤ 100 chars, jargon-checked as `"visual aid title"`), plus `ev` (list of known evidence ids) OR `tag: "inferred"`. Optional on all kinds: `caption` (`Text`, ≤ 200 chars).

- **`kind: "analogy"`** (`KEYS["aid-analogy"] = ({"id", "kind", "title", "anchor", "maps"}, {"caption", "breaks_when", "ev", "tag"})`):
  - `anchor`: `Text` ≤ 200 chars (the concrete familiar mental model).
  - `maps`: non-empty list of 1–5 objects (`KEYS["aid-map"] = ({"familiar", "concept"}, set())`), each `Text` ≤ 100 chars.
  - `breaks_when`: optional `Text` ≤ 200 chars (where the analogy stops holding).
- **`kind: "contrast"`** (`KEYS["aid-contrast"] = ({"id", "kind", "title", "before", "after"}, {"caption", "ev", "tag"})`):
  - `before` / `after`: objects (`KEYS["aid-side"] = ({"label", "state", "outcome"}, {"visual"})`):
    - `label`: `Text` ≤ 60 chars (jargon-checked as `"contrast label"`).
    - `state`: `Text` ≤ 180 chars.
    - `outcome`: `Text` ≤ 160 chars.
    - `visual`: optional non-empty list of 1–4 `Text` strings (≤ 60 chars each), rendered as compact visual state chips/frames.
- **`kind: "cards"`** (`KEYS["aid-cards"] = ({"id", "kind", "title", "cards"}, {"caption", "ev", "tag"})`):
  - `cards`: list of 2–5 objects (`KEYS["aid-card"] = ({"label", "summary"}, {"visual", "highlight"})`):
    - `label`: `Text` ≤ 60 chars (jargon-checked as `"visual card label"`).
    - `summary`: `Text` ≤ 180 chars.
    - `visual`: optional `Text` ≤ 80 chars (compact inline visual token/diagram line).
    - `highlight`: optional `Text` ≤ 100 chars (key takeaway callout).

### 2.5 `evolution` (Opt-in `v1 -> v2 -> v3` Solution Ladder)

Object (`KEYS["evolution"] = ({"stages"}, {"title", "caption"})`):
- `title`: optional `Text` ≤ 100 chars (jargon-checked as `"evolution title"`).
- `caption`: optional `Text` ≤ 200 chars.
- `stages`: list of 2–4 objects (light ≤ 3, heavy ≤ 4; <2 is a finding; >budget is `over budget (<tier>)`), each (`KEYS["evo-stage"] = ({"version", "label", "idea"}, {"breaks", "fixes_from_prev", "scenario", "ev", "tag"})`):
  - `version`: non-empty string ≤ 16 chars (e.g. `"v1"`, `"v2"`, `"v3"`), unique case-insensitively within `stages` (badge label, not prose).
  - `label`: `Text` ≤ 80 chars (jargon-checked as `"evolution stage label"`).
  - `idea`: `Text` ≤ 220 chars.
  - `breaks`: optional `Text` ≤ 220 chars (where/why this stage breaks; omit on final robust stage when solved).
  - `fixes_from_prev`: optional `Text` ≤ 200 chars.
  - `scenario`: optional known scenario id.
  - Evidence: `ev` (list of known evidence ids) OR `tag: "inferred"`.

### 2.6 `lenses` (Optional Real-World Stress-Test Lenses)

Non-empty list of 1–N objects (light ≤ 4, heavy ≤ 6; empty list `[]` is a finding).
`LENS_KINDS = ("security", "concurrency", "ux", "scale", "failure", "ops")`.
Each item (`KEYS["lens"] = ({"id", "kind", "label", "question", "impact"}, {"mitigation", "severity", "scenario", "ev", "tag"})`):
- `id`: `ID_RX`, unique within `lenses`.
- `kind`: one of `LENS_KINDS`.
- `label`: `Text` ≤ 40 chars (jargon-checked as `"lens label"`).
- `question`: `Text` ≤ 160 chars.
- `impact`: `Text` ≤ 240 chars.
- `mitigation`: optional `Text` ≤ 240 chars.
- `severity`: optional one of `SEVERITIES`.
- `scenario`: optional known scenario id.
- Evidence: `ev` (list of known evidence ids) OR `tag: "inferred"`.

### 2.7 Working-Memory Guardrails (Non-Blocking `NOTE`s)

`WORKING_MEMORY_MAX = 5`. During `run_checks` (when structurally valid), emit `f.note(...)` (never a finding; exit code remains 0):
- For every `system` group with `len(group["items"]) > 5`:
  `working memory: system group '<id>' has <N> items (recommended <= 5 per visual chunk)`
- For top-level `system.items` with `len(items) > 5`:
  `working memory: system map has <N> top-level items (recommended <= 5 per visual chunk)`
- For every non-inherited step state with `len(state["active"]) > 5`:
  `working memory: scenario <sid> step <origin_step> activates <N> nodes (recommended <= 5 active elements per step)`

### 2.8 `flow new --evolution` Opt-in Flag

- `100x flow new <slug>` default output is UNCHANGED (no `evolution` key!).
- `100x flow new <slug> --evolution` adds a valid 2-stage `inferred` starter `evolution` block that passes `flow check`.

## 3. Markdown Export Contract (`explain.md`)

Only emit new sections when the corresponding data is present in `scenario.json`. Exact `##` section order in both `render_markdown()` and `contents_answers()`:
1. `Before you watch` (if `context`)
2. `Terms` (if `terms`)
3. `System map` (if `system`)
4. `The parts` (if `has_about`)
5. `Visual mental models` (if `visual_aids`)
6. `Diagrams` (if `diagrams`)
7. `Workflow outline` (if `outline`)
8. `Map` (always)
9. `<scenario titles>` (one `##` per scenario)
10. `Solution evolution` (if `evolution` — fixed `## Solution evolution` heading, with optional `evolution.title` in bold and `evolution.caption` beneath it, matching `render_system_md`)
11. `Stress-test lenses` (if `lenses`)
12. `Decision` (if `decision`)
13. `Numbers` (if `numbers`)
14. `Code reference` (if `reference`)

Details:
- Register `"Visual mental models"`, `"Solution evolution"`, and `"Stress-test lenses"` in `MD_SECTION_ANSWERS`.
- `step.callouts`: append inline `Callouts: Node: text; …` inside the step's `what happens` cell (or below the step's code block) only when `step.callouts` is present.
- `sys-part.callout`: append ` — <callout>` in `The parts` / system connections notes only when present.
- `checks` in `explain.md`: emit `> **Predict (step N):** <q> — *Answer:* <a>` after a scenario's code blocks **only when `layout == "readable"`**, keeping classic `explain.md` output untouched.

## 4. Renderer & UI Contract (`flow-player.js`, `flow-player.css`, `system-map.js`)

All new DOM uses `h()`/`txNode()` (zero raw HTML interpolation); `system-map.js` escapes all text with `esc()`. All strings live in `UI.en` and `UI.ja`. All styles use existing CSS custom properties (dark mode, reduced motion, <640px responsive).

Exact HTML section order (matching `contentsCard` and `SECTION_TITLE`):
`system`, `before`, `visuals`, `outline`+`diagrams` (`outlineAndDiagrams`), `walk`/`steps`, `issues`, `evolution`, `lenses`, `decision`, `numbers`, `evidence`, `reference`.

1. **Dual-Entry Mode (`layout: "readable"` only):**
   - Compact segmented bar `.entrybar` (`id="entrybar"`, `role="group"`) rendered **inside `header.hero`** (right under `.hero-top` / above or inside hero tools, never as a sibling below `header.hero`, so `layoutDoc()` and `topPx` stay intact):
     - Button `[data-entry="full"]` (`aria-pressed="true"` at load): **New here (Full map)**
     - Button `[data-entry="delta"]` (`aria-pressed="false"` at load): **Have context (Delta)**
   - Compact `.delta-strip` (`id="delta-strip"`, inside `header.hero`, `hidden` when `entry === "full"`, visible when `entry === "delta"`): shows verdict/how/watch_out, worst issue + fix jump, and chosen decision + deciding factor.
   - Switching to `delta` sets `<html data-entry="delta">`, closes onboarding sections (`system`, `before`, `outline`, `diagrams`, `numbers`, `evidence`, `reference`), and opens delta sections (`walk`/`steps`, `visuals`, `issues`, `evolution`, `lenses`, `decision`) when present.
   - Switching back to `full` sets `<html data-entry="full">` and restores `!closedByDefault(key)` (respecting `READABLE_CLOSED` on non-PR readable pages and keeping `evidence`/`lenses` closed). Persist `P.entry` across `rerender()`.
   - NEVER rendered on classic pages.

2. **Stepped Visual Focus (`svg.map` and `svg.sysmap`):**
   - `svg.map`: when `info.active && info.active.length > 0`, add `.has-focus` to `svg.map`; dim non-active, non-failed `.node:not(.on):not(.failed)` (`opacity: 0.35`) and non-active `.edge:not(.edge-on)` (`opacity: 0.3`); highlight edges connecting any step arrow with `.edge-on`.
   - `svg.sysmap`: when `sys.journey && sys.journey.length > 0`, render `.sys-stepper` and `.sys-step-callout` directly **below `.sys-holder`** (never above, so `svg.sysmap` `topPx` never shifts down!).
     - Controls: `All steps` (pressed at load), `Prev`, `Step N / M`, `Next`.
     - **Probe invariant:** NEVER place any `.btn` focus button inside `.sys-journey` (preserve `readable-probe.js:68` `document.querySelector(".sys-journey .btn")` matching the Watch button). Clicking a journey item's `.sys-n` badge or delegated `.sys-jump` on `holder` focuses step `n`.
     - Delegate `.sys-jump` clicks on `holder` (not `<svg>`, because `P.sysRefit()` replaces `holder.innerHTML`), and re-apply the active step focus inside `draw()`.
     - Focusing step `n` adds `.has-focus` to `svg.sysmap`, marks links `[data-n="n"]`, tags `[data-n="n"]`, endpoint parts/groups, and every ancestor `g.sys-group` along `data-parent` with `.sys-focus`, and dims all other parts/groups/links/tags with `.sys-dim`.
     - Displays step `n`'s title, `why`, and endpoint `callout` annotations in `.sys-step-callout` directly below `.sys-stepper`.
     - At load: `All steps` active (nothing dimmed; `.sys-step-callout` `hidden`), keeping `bench-picture.mjs` 100% green.

3. **Spatial Contiguity Callouts:**
   - `step.callouts`: drawn on `svg.map` inside `layers.labels` **after `drawArrows()`** (since `drawArrows()` clears `layers.labels`), anchored to each target node as `.callout-pill` with `font-size >= 10.5px`, coordinates clamped inside `svg.map` `viewBox`, and full `<title>`. Also rendered as inline `.step-callouts` badges inside light cards, heavy captions, and readable steps.
   - `sys-part.callout`: included in SVG `<title>`, rendered as `.sys-part-callout` in part cards and in `.sys-step-callout` when focused (keeping `svg.sysmap` box sizes and `tagOverlaps == 0` untouched).

4. **Visual Mental-Model Aids (`#sec-visuals`):**
   - Foldable section `sec-visuals` ("Visual mental models"), open by default when authored.
   - Renders `analogy` (familiar ↔ concept mapping table + `breaks_when` note), `contrast` (two-column Before/Broken vs After/Fixed cards with `.va-visual-chips`, stacked <640px), and `cards` (numbered stepped visual cards with `→` connectors, `visual` badge, `highlight` takeaway), each with evidence chips / inferred tag.

5. **Active Retrieval in `light` tier & Readable Mode (`checks`):**
   - `lightCard`: if `checkFor(sid, i)` exists, render `.check.light-check` with `chk.q` and `<button type="button" class="btn primary light-reveal" aria-expanded="false">` toggling hidden `.check-ans`.
   - `readPanel` (readable article mode): render the same inline interactive Predict/Reveal card inside `.rd-step` before its outcome/changes.

6. **Opt-in Evolution Ladder (`#sec-evolution`, ONLY when `doc.evolution` exists):**
   - Foldable section `sec-evolution` ("How the solution evolves" or `evolution.title`), open by default when authored.
   - Interactive stage rail (`.evo-rail`: `All stages` + `v1`, `v2`, `v3`... buttons; all stages shown by default, clicking a version filters/focuses it), showing version badge, label, `fixes_from_prev`, `idea`, highlighted `breaks` callout (or "Holds up" badge when omitted on final stage), evidence chips, and scenario jump button.

7. **Optional Stress-Test Lenses (`#sec-lenses`, ONLY when `doc.lenses` exists):**
   - Foldable section `sec-lenses` ("Stress-test lenses"), **closed by default** (`CLOSED_BY_DEFAULT` includes `"lenses"`) so initial spine pass stays uncluttered; opens in 1 click or automatically in `Have context (Delta)` mode.
   - Category filter pills (`All` + present kinds from `security`, `concurrency`, `ux`, `scale`, `failure`, `ops`) + lens cards with severity badge, question, impact, mitigation, evidence chips, and scenario jump button.

## 5. Acceptance Criteria Mapping

| Task | Owner | Owned Files | ACs |
|---|---|---|---|
| T0 (contract) | solution-architect | `specs/explain-cognitive-learning/contract.md` | AC-9 |
| T1 (engine) | backend-engineer | `scripts/flow.py` | AC-3, AC-4, AC-5, AC-6, AC-7, AC-8, AC-9 |
| T2 (renderer) | frontend-engineer | `skills/explain/assets/flow-player.js`, `skills/explain/assets/flow-player.css`, `skills/explain/assets/system-map.js` | AC-1, AC-2, AC-3, AC-4, AC-6, AC-7, AC-8, AC-9 |
| T3 (skill/docs) | backend-engineer | `skills/explain/SKILL.md`, `skills/explain/references/schema.md`, `skills/explain/references/readable.md`, `skills/explain/references/research-recipe.md`, `skills/explain/references/system-map.md` | AC-10 |
| T4 (QA & probes) | qa-engineer | `tests/test_flow.sh`, `tests/flow/reduce.test.mjs`, `tests/flow/system.test.mjs`, `tests/flow/readable-probe.js`, `tests/flow/bad/**` | AC-1, AC-2, AC-3, AC-4, AC-5, AC-6, AC-7, AC-8, AC-9 |
