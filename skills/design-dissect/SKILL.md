---
name: design-dissect
description: >
  Dissect a reference website, live URL, or UI screenshot: run browser telemetry probe,
  verdict AI slop vs craft, audit skill capability gaps, and extract Mode C template
  candidates. Not for auditing your own app (→ ux-audit).
---

# Design dissect (reference reverse-engineering & skill-gap audit)

Admiring a reference website without measuring how it works produces vague inspiration and
cargo-culted copies. This skill turns one or more live URLs or UI screenshots into an
evidence-backed four-stage dissection: runtime browser telemetry, an AI-slop vs. craft
verdict against our 24 `slop_check.py` rules and engineering floor, a capability audit
showing which mechanics our installed UI/UX skills can build today versus which rules block
or miss them, and Mode C template candidates that extract architecture without cloning brand.

The agent writes structured facts into `dissection.json`; `100x design_dissect check`
mechanically verifies every cited skill name, `slop_check.py` rule ID, gap action, and Mode C
guard before `report` renders a deterministic `report.md`.

## Trigger

**Fire when:** given a reference website, live URL, or UI screenshot and asked to dissect it,
explain why it does or does not look like AI slop, reverse-engineer its typography/color/motion,
test whether our design skills can build it, find skill gaps, or extract reusable template
mechanics.

**Do not fire when:** auditing your own app's usability and flows end to end (`ux-audit`);
building a new page or picking an OKLCH theme (`design-craft`); reviewing one code diff
(`ui-baseline`, `accessibility`, `diff-review`).

## Procedure

```mermaid
flowchart TD
    A["0 Scaffold: 100x design_dissect new <slug>"] --> B["1 Probe: desktop + mobile captures & JS telemetry"]
    B --> C["2 Verdict: craft signals vs slop_check & engineering floor"]
    C --> D["3 Audit: capability_matrix + concrete skill_gaps"]
    D --> E["4 Extract: Mode C template_candidates"]
    E --> F["5 Gate: check -> report -> index"]
```

| # | stage | action |
|---|---|---|
| 0 | **Scaffold** | Run `100x design_dissect new <slug> [--url URL] [--screenshots ...]`. Never overwrite an existing slug. Read `references/rubric.md` for the full schema and grading rules. |
| 1 | **Live / visual probe** | Capture desktop (`1280×800` or `1440×900`) and mobile (`390×844`) views. On live URLs, run the JS snippet from `100x design_dissect probe` in the browser console or `preview_evaluate` to record sections, CSS custom properties, `oklch`/`color-mix`, loaded fonts, `@keyframes`, `cubic-bezier` curves, `prefers-reduced-motion`, `:focus-visible`, landmarks, unnamed buttons, canvas/SVG/img counts, mobile overflow, and transfer size. On screenshot-only inputs, grade runtime-only metrics explicitly as `"inferred"`. |
| 2 | **Slop vs. craft verdict** | Classify `slop_verdict` (`not-slop`, `mixed`, or `ai-slop`) with evidence against `100x design_slop_check` (24 rules). Record positive `craft_signals`, every observed `motion_map` mechanic, and `engineering_floor` checks (`ui-baseline`, `accessibility`, `web-vitals`). |
| 3 | **Skill capability & gap audit** | For each standout pattern/mechanic, grade `can_build` (`yes`, `partial`, or `no`) against installed UI/UX skills (`design-craft`, `ui-baseline`, `ui-guardrail`, `ux-audit`, `accessibility`, `web-vitals`), list any `blocked_by_rules`, and log a concrete `skill_gaps` entry (exact `target_file` + exact rule/reference/template `change`) for every `partial` or `no`. |
| 4 | **Template extraction (Mode C)** | Extract reusable `template_candidates` capturing the mechanic/architecture only — each with an explicit `originality_guard` (`borrowed_system` max 1 per source, `rejected_clone_elements`, and ownable `signature_move`). |
| 5 | **Gate & publish** | Run `100x design_dissect check <dir>`, then `100x design_dissect report <dir>` and `100x design_dissect index`. |

## Rules

1. **Every dissection begins from a scaffolded dossier and never clobbers an existing slug.**
   Create `<records_root>/design-dissections/<slug>/dissection.json` via `new`; refuse duplicate
   slugs, symlinks, and path traversal.
   *Enforced by:* `100x design_dissect new <slug>` (exit 2 on existing slug or invalid path)

2. **Grade runtime-only metrics honestly: never mark screenshot guesses as verified.**
   On live URLs, run `100x design_dissect probe` and record measured numbers; on screenshot-only
   inputs, grade runtime-only engineering checks (`prefers-reduced-motion`, `focus-visible`,
   `landmarks`, `unnamed-buttons`, `transfer-size`, `lcp`) and `motion_map` entries as `"inferred"`.
   *Enforced by:* `100x design_dissect check <dir>`

3. **Every slop verdict and rule citation must name real `slop_check.py` rule IDs and evidence.**
   `slop_verdict.verdict` is one of `not-slop`, `mixed`, or `ai-slop` with non-empty `evidence`;
   every cited `slop-*` / `dom-*` rule is checked dynamically against `100x design_slop_check --list`.
   *Enforced by:* `100x design_dissect check <dir>`

4. **Every `capability_matrix` row cites real installed skills and closes every `partial` or `no` with a gap.**
   Each entry names valid `skills/*/SKILL.md` names in `skill_refs` and valid `slop_check.py` or
   `<skill>#rule-<n>` IDs in `blocked_by_rules`; any `partial` or `no` capability without a
   matching `skill_gaps` entry fails.
   *Enforced by:* `100x design_dissect check <dir>`

5. **Every `skill_gaps` entry names an exact `target_file` and a concrete `change`.**
   `target_file` must live under `skills/`, `scripts/`, or `tests/` (with a real skill directory
   when under `skills/`); vague advice ("consider", "improve", "enhance") is rejected.
   *Enforced by:* `100x design_dissect check <dir>`

6. **Every `template_candidates` entry enforces the Mode C originality guard.**
   Extract the transferable mechanic/architecture only; every candidate must specify
   `originality_guard` with one `borrowed_system`, non-empty `rejected_clone_elements`, and an
   ownable `signature_move`.
   *Enforced by:* `100x design_dissect check <dir>`

7. **Reports and collection indexes are tool-rendered and deterministic.**
   Always generate `report.md` via `100x design_dissect report` (which runs `check` first and
   emits a `## Contents` table) and update `INDEX.md` via `100x design_dissect index`.
   *Enforced by:* `bash "$(100x root)/tests/test_design_dissect.sh"`

8. **Capture both desktop (`1280×800` or `1440×900`) and mobile (`390×844`) viewports on live URLs before ruling on overflow or fold discipline.**
   *Enforced by:* convention

## Verify

```bash
100x design_dissect probe | head -n 5                 # ~0.1s, prints JS telemetry snippet
100x design_dissect check <dir>                       # ~0.1s, validates dossier against skills & slop_check.py
100x design_dissect report <dir>                      # ~0.1s, renders deterministic report.md
100x design_dissect index                             # ~0.1s, updates <records_root>/design-dissections/INDEX.md
bash "$(100x root)/tests/test_design_dissect.sh"      # ~3s, regression suite for design_dissect.py
```

## Failure modes

This skill rejects:

- **Invented skills or rule IDs:** citing `"motion-magic"` in `skill_refs` or
  `"slop-neon-glow"` in `blocked_by_rules` → rejected by `check` (rules 3 and 4).
- **Unactionable gap backlog:** marking a mechanic `can_build: "no"` with no `skill_gaps` row,
  or writing `"Consider improving motion guidelines"` without an exact `target_file` and concrete
  addition → rejected by `check` (rules 4 and 5).
- **Screenshot fabrication:** claiming `prefers-reduced-motion: pass` or `motion_map.grade: "verified"`
  from a static PNG without probing a live DOM → rejected by `check` (rule 2).
- **Brand cloning disguised as a template:** a `template_candidates` entry missing
  `originality_guard` or omitting `rejected_clone_elements` and `signature_move` → rejected by
  `check` (rule 6).
- **Vibe-only verdict:** setting `slop_verdict.verdict` to `"clean"` or leaving `evidence` empty
  → rejected by `check` (rule 3).

## Scale

`solo | small-team (2-10) | org (10+)` — pays off immediately whenever you study a standout
site to sharpen design skills, calibrate `slop_check.py`, or seed a new reusable template.

## Sources

- `SOURCE: original` — four-stage dissection pipeline, skill capability/gap cross-check,
  browser telemetry probe, and `scripts/design_dissect.py` (verified by `tests/test_design_dissect.sh`).
- `skills/design-craft/SKILL.md` — 24 deterministic `slop_check.py` rules, OKLCH themes, and
  Mode C originality rules (`borrow <= 1 major system per source; define one ownable signature move`).
- `skills/ux-audit/SKILL.md` — evidence-backed JSON dossier → mechanical `check` → deterministic
  Markdown report pattern.
- `skills/ui-baseline/SKILL.md`, `skills/accessibility/SKILL.md`, `skills/web-vitals/SKILL.md` —
  engineering floor checks (320px/390px reflow, touch targets, `prefers-reduced-motion`,
  `:focus-visible`, landmarks, unnamed buttons, LCP/transfer budgets).
- `research/38-findings-anti-slop-design-corpus.md` — live dual-viewport (`1440×900` + `390×844`)
  measurement methodology for Framer templates and flagship sites.
