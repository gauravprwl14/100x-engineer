---
name: explain
description: >
  Visual walkthrough of a PR, system or concept: one map of how the parts group and connect, then
  step by step what can go wrong, each fix replayed before/after, evidence per claim. Not for docs
  (→ learn:guide), one diagram (→ diagramming), PR comments (→ pr-review), notes (→ codebase-comprehension).
argument-hint: "<pr-url | owner/repo#n | path[:symbol] | \"concept\"> [--heavy] [--out <dir>]"
---

# Explain

A diff says what changed, not what happens when two requests race or what the fix changes on
that timeline. This skill turns a PR, a file or a concept into a step-through mental model that
answers six questions, each claim pinned to a line or a measured absence:

| # | question | where the page answers it |
|---|---|---|
| Q1 | where does it live | the system map (groups, parts, labelled links, a numbered journey), then the role map |
| Q2 | what happens, step by step | one flow, one card per step, state after each step |
| Q3 | what can go wrong | edge, failure, race and load scenarios, hazards flagged by the reducer |
| Q4 | what fixes it | each fix is its own scenario branched from the issue: before vs after |
| Q5 | which trade-off, and why | the decision card: options, fit, the deciding factor, when to revisit |
| Q6 | how sure are we | an evidence tag on every step and every number |

The agent writes **only** `scenario.json`; a tested engine (`100x flow`) checks it against the code
and renders it, so a page cannot claim a line that is not there. Shape: `references/schema.md`;
actions: `references/actions.md`; gathering facts: `references/research-recipe.md`.

```mermaid
flowchart LR
  I[1 intake<br/>target, tier, focus] --> R[2 research<br/>recipe]
  R --> W[3 write<br/>scenario.json]
  W --> C{4 flow check<br/>exit 0?}
  C -- findings --> W
  C -- 0 --> B[5 flow build<br/>--tier]
  B --> O[6 open + report]
```

## Trigger

**Fire when:** the user asks to explain, walk through or step through a PR, a change, a file, a
symbol, a system or a concept visually; "how does X fit together", "what happens when…", "what can go
wrong and what fixes it", "before and after the fix", "compare plan A vs plan B"; or `/explain`. On
demand only: no pipeline runs it; `comprehension-mapper` uses it for a walkthrough.

**Do not fire when:** the output is long reading from a doc or talk (`learn:guide`); one diagram
(`diagramming`); comments to post on GitHub (`pr-review`); a durable architecture note
(`codebase-comprehension`); your own diff before pushing (`diff-review`); or one function with no
branch and no shared state.

## Project rules

The skill holds no knowledge of any project. Before research read the target's `CLAUDE.md` /
`AGENTS.md` (repo root, nested files on the touched paths; for a PR, the head snapshot) for folders
to ignore, a glossary, language, tier and output dir (`references/project-rules.md`). The report
says which came from the project; on a conflict the project's file wins.

## Steps

1. **Intake.** Resolve the target:
   - **PR** (URL or `#n`): `100x pr_review find "$CR" <pr-url>`; a hit gives the run folder (`PINS.md`
     SHAs, `review.json` findings). No hit: `100x pr_snapshot --repo <clone> --url <pr-url> --pr <n>
     --dest <scratch>/snap`, and say review threads are unavailable. Never call `gh` (rule 10).
   - **path[:symbol]**: the file at `git rev-parse HEAD`, the symbol via `100x repo_map --symbol`.
   - **"concept"**: a plan or idea with no code yet; evidence is ADRs, specs and measured numbers.

   Tier is `light` unless `--heavy` or the project says otherwise. Ask **at most two** questions,
   only when the request does not answer them: the focus and, for heavy, which options to compare;
   otherwise pick and say what you picked. **Hard rule:** author `evolution` (`v1 -> v2 -> v3`)
   **only** when the user explicitly asks for iterative progression (never default; pass
   `100x flow new <slug> --evolution` only then). What leads the page: `references/system-map.md`.
2. **Research** with `references/research-recipe.md` and, for `system`, `references/system-map.md`
   (groups, parts and links come from the subject): context first (a pr-review run's `1-context.md`),
   nodes from changed symbols and one hop, absences by `git grep`, scenarios (happy, focus, riskiest),
   fixes, outline, diagrams, visual mental-model aids (`visual_aids`), optional `lenses`, decision.
   Chunk system groups and active step nodes to ~5 items (working-memory soft `NOTE`s above 5).
3. **Write** `scenario.json` (`100x flow new <slug>` writes a starter without `evolution`):
   `context`, `terms` and `outline` first, `tldr` last. Prose numbers go through `{{name}}`; every
   step, outline line, visual aid, lens and evolution stage cites `ev` or `tag: inferred`; `reference`
   lists the code behind it (recipe §12). Set `"layout": "readable"` on every new page
   (`references/readable.md`): dual-entry (**New here (Full map)** default vs **Have context (Delta)**),
   stepped visual focus, inline callouts (`step.callouts`, `sys-part.callout`), and 1–2 micro-prediction
   `checks` in `light` tier.
4. **Check.** `100x flow check <dir>/scenario.json --tier <tier> --repo <clone>` until exit 0
   (`--repo`, default `.`, is needed when the output dir is outside the clone, always for a PR). A
   failing anchor means the claim is wrong or the line moved: re-read it, never swap in another token.
5. **Build.** `100x flow build <dir>/scenario.json --tier <tier> --out <dir>` writes the HTML
   (self-contained except the diagram renderer) and the `.md` export (tables for a PR comment).
6. **Open and report.** Open the HTML. Report in ≤ 10 lines: target and SHA, tier, scenarios with
   their worst hazard, issues and their fix or `open`, the decision, the count of `inferred` steps,
   the paths. Leave everything uncommitted.

## Light vs heavy

| | light (default) | heavy (`--heavy`) |
|---|---|---|
| scope | map, 1 flow ≤ 8 steps, ≤ 2 scenarios, ≤ 2 `checks`, ≤ 3 `visual_aids`, ≤ 4 `lenses`, issues, fix, decision | ≤ 12 nodes, ≤ 5 scenarios × ≤ 12 steps, unrestricted `checks`, ≤ 6 `visual_aids`, ≤ 6 `lenses` |
| rendering | static step cards, stepped visual focus + inline callouts, Predict/Reveal `checks` | animation (moving messages, queue chips, worker slots, cache TTL bars, stale hatching) |
| fixes & opt-in | fix listed after its issue; opt-in `evolution` (2–3 stages) only if explicitly asked | before/after toggle per fix; opt-in `evolution` (2–4 stages) only if explicitly asked |
| extras | `.md` export | compare tab (one clock), live counters, en + ja, deep links `#<scenario>.<step>` |
| both | summary + Contents, dual-entry (`New here` / `Have context` on readable), stepped map/journey focus, collapsible `lenses` (closed by default), working-memory `NOTE`s (~5 chunks), offline HTML (diagrams fall back to source), dark mode, reduced motion, <640px |

Heavy extends light's `scenario.json`; the same file upgrades with `--tier heavy`.

## Evidence tags

| tag | meaning | what backs it |
|---|---|---|
| `verified` | read at the pinned SHA | `{"at": "path:line@sha", "anchor": "<token on that line>"}` |
| `verified-absent` | searched for and not there | `{"absent": "<what>", "git_grep": "<pattern>", "path": …, "hits": 0}` |
| `measured` | a number from a run, a log or a metric | the command or dashboard that produced it |
| `estimated` | a number reasoned from others | the inputs and the arithmetic |
| `inferred` | deduced, not read | nothing; drawn dashed, counted in the report |

## Rules

1. Write only `scenario.json`; HTML and `.md` are build output, regenerated, never edited.
   *Enforced by:* `100x flow build <dir>/scenario.json --tier <tier> --out <dir>`

2. Every `verified` evidence resolves at its SHA with its anchor within two lines of the cited line.
   *Enforced by:* `100x flow check <dir>/scenario.json`

3. Every absence ("no invalidate", "no lock", "no retry cap") is `verified-absent` with a matching `git grep` hit count.
   *Enforced by:* `100x flow check <dir>/scenario.json`

4. Every prose number is a `{{name}}` backed by tagged `numbers` (HTTP reply statuses and ids like `C3` excepted).
   *Enforced by:* `100x flow check <dir>/scenario.json`

5. Every issue scenario names a fix scenario (`fixed_by`, branched from the issue) or sets `open: true`.
   *Enforced by:* `100x flow check <dir>/scenario.json`

6. A step's `expect` matches what the reducer computes (cache hit/miss, `stale-writeback`).
   *Enforced by:* `100x flow check <dir>/scenario.json`

7. Stay inside the tier budgets (nodes, scenarios, steps, outlines, diagrams, `checks`, `visual_aids`, `lenses`, `evolution`).
   *Enforced by:* `100x flow check <dir>/scenario.json --tier <tier>`

8. A step not read at the pinned SHA is `inferred`, never `verified` (checker proves existence, not meaning).
   *Enforced by:* review

9. A fix step using `cache.set-if-fresh` cites the atomic primitive (CAS, script, version column or lock) or its absence.
   *Enforced by:* `100x flow check <dir>/scenario.json`

10. PR facts come from a pr-review run folder or `pr_snapshot`, never from `gh`.
    *Enforced by:* review (ADR-0002)

11. Ask at most two questions at intake; pick the rest and say what was picked.
    *Enforced by:* convention

12. Project-specific settings come from the target's `CLAUDE.md` / `AGENTS.md`; none live in this skill or its references.
    *Enforced by:* convention

13. Write output only to the output dir (never inside the reviewed repo for a PR) and commit nothing unless asked.
    *Enforced by:* convention

14. A PR page has `context`: a plain `purpose` and scope naming animated (`entry_points[].scenario`) vs non-animated paths.
    *Enforced by:* `100x flow check <dir>/scenario.json` (presence, shape, ids); review (wording)

15. `terms` defines unfamiliar words; step titles use plain words, and any identifier must be a term or node label.
    *Enforced by:* `100x flow check <dir>/scenario.json` (`jargon in step title`)

16. Every issue declares `origin` (`in-code`, `found-in-review`, `what-if`); a what-if's fix cites the real design.
    *Enforced by:* `100x flow check <dir>/scenario.json`

17. `outline` is entry-point pseudocode (`ev` or `inferred` per line); each step's `code` is its pseudocode slice.
    *Enforced by:* `100x flow check <dir>/scenario.json`

18. Add 1–2 `diagrams` where helpful (light ≤ 2, heavy ≤ 4: sequence, flowchart, state, er, mindmap), each with `ev` or `inferred`.
    *Enforced by:* `100x flow check <dir>/scenario.json` (shape, cites, mermaid via `check_diagrams`)

19. A PR page has `tldr` (`what`, `how`, `watch_out`): one plain sentence each, no undefined identifier.
    *Enforced by:* `100x flow check <dir>/scenario.json` (length, jargon); review (plainness)

20. A page whose parts a reader must place has `system`: subject-named groups, parts, cited links, matching journey, fitting labels.
    *Enforced by:* `100x flow check <dir>/scenario.json` (shape, cites, budgets); review (grouping)

21. Changes to map layout/routing or readable layout keep both benches passing and classic pages unchanged.
    *Enforced by:* `bash tests/test_flow.sh` (node and headless Chrome; skipped when absent)

22. Readable pages provide `says`, `why`, optional `about` cards (`open`/`parent`), one vocabulary with the map, and dual-entry (`New here` default / `Have context` delta) + stepped map/journey focus.
    *Enforced by:* `100x flow check` (`says`, `why`, `about`); `100x flow links <folder>`

23. Use `visual_aids` (`analogy`, `contrast`, `cards`), inline `step.callouts`/`sys-part.callout`, light `checks` (≤ 2), and optional `lenses` (closed by default) with `ev` or `tag: inferred`; heed working-memory `NOTE`s (~5 chunks).
    *Enforced by:* `100x flow check <dir>/scenario.json --tier <tier>` (schema, budgets, cites, working-memory notes); review (clarity)

24. **`evolution` (`v1 -> v2 -> v3`) is strictly opt-in:** author it (or pass `flow new --evolution`) ONLY when the user explicitly asks for iterative progression, never by default; every stage cites `ev` or `tag: inferred`.
    *Enforced by:* `100x flow check <dir>/scenario.json --tier <tier>` (shape, stage budget, cites); review (explicit user request)

## Verify

```bash
# content vs code: anchors, absences, numbers, fixes, budgets, diagrams, plain words (~1s)
100x flow check <dir>/scenario.json --tier light --repo <clone>
# the map and the readable layout: 300 random subjects, then classic vs readable in Chrome
node --test tests/flow/system.test.mjs && node tests/flow/bench-picture.mjs --cases tests/flow/system/bench-cases.json
# render: one HTML (offline, except diagrams, which fall back to their source) + the .md
100x flow build <dir>/scenario.json --tier light --out <dir>
# the engine: reducer, golden states, seeded bad scenarios (~5s; node/Chrome smoke SKIP if absent)
bash tests/test_flow.sh
```

## Failure modes

This skill rejects:

- **A step citing a line that moved** (`src/cache.py:42@ab12cd3` is blank): `flow check` names it.
- **"There is no lock" with nothing behind it**, or with a `git grep` that finds 3 hits: absences are counted.
- **"Retries 3 times, 200ms apart" as bare prose.** Each number needs `{{retries}}` and a tag.
- **An issue with no way out** (neither `fixed_by` nor `open: true`), or a fix shown as prose only.
- **`expect: "hit"` on a step whose key was deleted two steps earlier**: the reducer says miss.
- **A light page with >2 `checks`, 14 steps, or 4 scenarios** (over budget), or **a diagram whose source is not its `kind`**.
- **An unrequested `evolution` ladder added by default**, or **uncited `visual_aids`, `lenses` or `evolution` stages**.
- **A system map with an overflowing label**, a link between a group and its child, or an unlinked journey step.
- **A readable page still in code and `# step N`**, or naming one thing two ways: `flow check` names it.
- **A PR page a newcomer cannot place**: no purpose, a TL;DR needing the glossary, partial route coverage, undefined jargon, or a what-if read as a bug.
- **Project knowledge baked into the skill**: a folder name, glossary term or tier default written here.

**Honest limitations:** the checker proves cited lines and counted absences exist and the timeline
is consistent; not that a sentence describes its line or reads plainly (rules 8, 14, 19, 22: review).
Hazard detection covers only `stale-writeback`; other races are scenarios the reader judges.

## Scale

`solo`: replay your fix against the bug's timeline. `small-team`: a risky PR's review artifact.
`org`: the onboarding page for a flow nobody drew. `high-blast-radius`: where an outage would start.

## Sources

- The six questions, the scenario/fix/decision model, tiers, evidence tags, the data-only split,
  context, terms, origin, outline, diagrams, `tldr`, the summary and `flow check`: `SOURCE: original`
  (2026-10-22 to 2026-10-31). The engine's structure (plans as data, a pure reduce, a player): a
  user-supplied local page, `SOURCE: original`.
- The system map, layout, routing and bench (2026-11-24), readable layout (`decisions/ADR-0008-*`),
  and cognitive/visual learning extensions (dual-entry readable mode, stepped focus, callouts,
  `visual_aids`, light `checks`, working-memory `NOTE`s, `lenses`, opt-in `evolution`; 2026-12-20): `SOURCE: original`.
- `verified` / `inferred` labels, a `file:line` per `verified` claim: `reviewers/_evidence-labels.md`;
  `skills/codebase-comprehension/SKILL.md` rule 3. Diagram type and level: `skills/diagramming/`.
- `gh` only in pr-review's steps: `decisions/ADR-0002-gh-cli-for-pr-review-confined-to-skill-steps.md`.
  The pr-review run folder (`PINS.md`, `review.json`, `CR`): `skills/pr-review/SKILL.md`, `references/workflow.md` 0b, 0d, 2.
- Records root, output outside the reviewed repo: `docs/OPERATING-MODEL.md` §8; `skills/pr-review/SKILL.md` "Where output goes".
