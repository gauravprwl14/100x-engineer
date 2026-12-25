# AGENTS.md

Instructions for AI agents working in this repository. `CLAUDE.md` is a pointer to
this file: `research/21-findings-agent-instruction-corpus.md` found that 23 of 28
`CLAUDE.md` files in production repos are pointers to a canonical `AGENTS.md`, and
two documents drift while one does not.

This file summarises but does not replace `research/01-skill-contract.md` (the
contract every skill must meet) and `research/00-signal-rubric.md` (how evidence is
admitted). Those are authoritative; if this file disagrees with them, they win.

## What this repo is

A Claude Code plugin. `skills/` holds SKILL.md files; `agents/` the specialist
subagents; `scripts/` and `hooks/` the tools those skills invoke; `tests/` their
regression suites; `research/` the evidence every claim is sourced from.

Current size: **53 skills**, **11 agents**, **67 tools** (`100x list --all`), **76 test suites**
(`tests/test_*.sh`). `tests/test_docs_claims.sh` fails when these drift.

## Prove-it command

```bash
bash tests/run_all.sh
```

Every `tests/test_*.sh` suite, the seeded-defect evals, the skill-contract lint and the
term-index freshness check. It must pass before any commit. Run the narrowest check
first and broaden only if needed:

```bash
python3 scripts/lint_skills.py            # ~0.1s, after editing any SKILL.md
bash tests/test_verification_gate.sh      # ~5s, after touching hooks/ or verified.py
bash tests/test_docs_claims.sh            # after editing a count in README.md or here
bash tests/run_all.sh                     # before committing
```

## The pipeline

Work goes through it in order; skipping a stage is how gaps reach review. `<root>` is the
records root (`scripts/_paths.py`); this repo commits `.100x.json` `{"root": "."}`, so here
it is the repo top level. In a user's project it defaults to `docs/engineering`.

| stage | command | gate |
|---|---|---|
| intake | `baseline show --work <types> --tier <t>` | C items asked, never defaulted |
| plan | `plan_feature new <name> --tier <t> --work <types> [--kind <kinds>]` | `--tier` is required; `--kind` defaults to `universal`; §6 seeds at most five asks and defers the rest |
| audit the plan | `plan_feature audit <name>` (the path, from the git root, under `<root>`, or the bare name) | blocks implementation, including any `AC-<n>` rule, a deleted seeded edge-case or decision row, `covered`/`applied` evidence that cites no proof, and (from `growth`) a linked PRD that fails `prd audit`; warns on baseline items newer than the spec's `\| baseline \| <n> \|` pin |
| record choices | `decide new` then `decide lint` | blocks one option, an option with no `fit`, a chosen option that fails fit |
| orchestrate | `plan_dag stamp plan.json`, `plan_dag lint plan.json` (plan.json beside the spec in `<root>/specs/<feature>/`), then per task `agent_report lint <report> --graph plan.json --cwd <wt>` + `agent_report replay <report> --graph plan.json --cwd <wt> --yes` | blocks a spec that is not audited and `ready` or changed since the stamp, an uncovered or undefined AC, overlapping files, an unknown plan field, a verify command that needs a shell or ships something; a file git shows changed outside the task's `files`; `done` without every declared verify command at exit 0; a report not from the task's owner; a declared command whose exit code does not replay |
| implement | — | — |
| test plan | `testplan new <spec> --out` (writes `testplan.md` beside the spec), `testplan trace <spec> --tests <dirs>` | every AC has a live test tagged `<feature>/AC-<n>`; bare `AC-<n>` and skipped tests do not count |
| bloat check | `bloat_check.py --base origin/main` | blocks |
| design drift | `design_drift.py <root>/specs/<n>/spec.md <dir>` | blocks |
| assumptions | `decide.py verify && decide.py drift` | blocks |
| scoped review | `review_scope.py --base origin/main` | questions must be answered |
| pre-PR | the `gh pr create` hook, `pre_pr.py status` | with a `.100x-pre-pr.json` in the repo or a folder above it: the diff's size decides skip, docs check, or review plus docs check; blocks until `pre_pr.py record` |
| commit | the `PreToolUse` gate requires a fresh, signed receipt | blocks |
| index | `check_index.py` + `check_index.py --gen-collections` + `--gen-terms` | blocks |

## Rules

1. **Every claim in a skill needs a citation** — `owner/repo@ref:path`, or the label
   `SOURCE: original`. Unsourced assertions are the failure mode this repo exists to
   avoid. `[review]`

2. **Every numbered rule needs an `Enforced by:` tag.** At most three `convention`
   rules per skill. `[lint: lint_skills.py]`

3. **Never edit a findings document to agree with a skill.** Findings are evidence;
   skills are derived from them. If they conflict, the skill is wrong. `[review]`

4. **Retract false findings in place, never silently delete them.** See the corrected
   Anomalies section in `research/21-findings-agent-instruction-corpus.md` for the
   expected form. `[review]`

5. **Absence is a finding.** If a practice is missing from the corpus, record the
   number. Never fill a gap with invention presented as observation. `[review]`

6. **Every new tool ships a regression suite** asserting both detection and the
   absence of false positives on clean input. A checker that never rejects anything
   is the thing this repo is against. `[lint: tests/run_all.sh]`

7. **Never change a rubric threshold without adding a revision entry** to
   `research/00-signal-rubric.md` naming the repos that motivated it. `[review]`

8. **Keep diffs scoped.** No drive-by refactors, reformatting, or unrelated
   dependency updates. Do not edit files the task does not require.
   `[lint: bloat_check.py --only file-creation-ratio]`

9. **Prefer editing an existing file over creating a new one.** A new file needs a
   reason statable in one sentence. `[lint: bloat_check.py]`

10. **Do not create documentation that was not asked for.** No summaries of your own
    work. `[lint: bloat_check.py --only new-docs]`

11. **Comments explain why, never what.** Delete narration.
    `[lint: bloat_check.py --only commented-code]`

12. **Never add a dependency.** This plugin deliberately uses only the Python
    standard library and git, so it runs anywhere with no install step. If you
    believe a dependency is required, stop and ask. The one admitted exception is `gh`,
    called only from the `pr-review` skill's steps, never from `scripts/`
    (`decisions/ADR-0002-gh-cli-for-pr-review-confined-to-skill-steps.md`). `[review]`

13. **Never suppress a check to make it pass** — no `# type: ignore`, no
    `|| true`, no `continue-on-error` on a gate. Fix the root cause. The repo ships
    `scripts/audit_ci_gates.py` specifically to find this pattern in other people's
    projects; do not commit it here. `[lint: audit_ci_gates.py]`

14. **No AI attribution and no process narration in commits or code.** Do not
    mention discarded alternatives, intermediate edits, tool usage, or this
    conversation in commit messages, PR bodies, or comments. `[review]`

15. **Every traversable document carries its own index.** Any markdown file over 150
    lines with 4+ sections, in `research/`, `docs/`, `reviewers/`, or a record
    collection under the records root (`<root>/specs/`, `prds/`, `rca/`, `reviews/`),
    opens with a `## Contents` table: one row per section, saying
    what that section **answers** — not restating its heading — plus its approximate
    size. A reader must be able to decide what to open without reading the file.
    `[lint: check_index.py]`

16. **Every collection carries a catalogue.** A directory of records has an `INDEX.md`
    listing them. These are generated, never hand-written:
    `check_index.py --gen-collections` for `research/`, `reviewers/`, `skills/`;
    each record tool's `index` (`plan_feature`, `prd`, `decide`, `rca`, `learn`) for its
    collection under `<root>/`, and `ledger.py index` / `ledger.py map` across them in
    `<root>/ledger/`.
    Hundreds of specs with no listing file is the failure this prevents.
    `[lint: check_index.py]`

17. **Do not index what is trivial.** A file under 150 lines, a fixed-structure file
    (`SKILL.md`, or a `spec.md`/`prd.md` that `plan_feature new`/`prd new` generated,
    recognised by the header table it still carries), or a generated index does not get
    a Contents table; `check_index.py` does not ask for one. An index on a
    short file is ceremony, and ceremony is what gets the whole convention abandoned.
    `[review]`

18. **Numeric budgets:** SKILL.md ≤ 250 lines. Findings documents ≤ 1000 lines. A
    single commit should not exceed ~10 files without a stated reason.
    `[lint: lint_skills.py]`

19. **One home for per-user data.** Logs, records, keys and settings a tool keeps for the
    user live in one home folder (`$HUNDREDX_HOME`, else `~/.config/100x`), the way Claude
    Code keeps everything under `~/.claude`. Get a path from `_paths.user_path("<name>")`;
    never build one from `Path.home()`, a `"~/..."` literal or a `.config` tuple. A tool that
    used another place passes it as `legacy=`, so data saved there stays reachable until
    the user moves it. Project records are different: they live in the repo, under the
    records root. `[lint: tests/test_one_home.sh]`

Rule tags follow `PostHog/posthog`'s scheme — `[lint: id]` for mechanically enforced,
`[review]` for human judgement — which that repo arrived at independently and which
is the same idea as the skill contract's `Enforced by:` tags.

## Nested overrides

There are none today. If a subdirectory ever gains its own `AGENTS.md`, it wins
locally and you should read the closest applicable file before working in that tree.

## Re-running the research

```bash
python3 scripts/01_harvest_candidates.py   # GitHub search -> candidates (search API, throttled)
python3 scripts/02_enrich_gql.py           # GraphQL enrichment, checkpointed, resumable
python3 scripts/03_score.py                # gates + D1-D7 scoring + cluster allocation
python3 scripts/04_corpus_doc.py           # render research/10-repo-corpus.md
```

Use the GraphQL path, not REST. A REST run of this work exhausted the 5,000/hour
quota in 13 minutes and produced nothing, because it wrote results only at the end.
`02_enrich_gql.py` costs ~343 GraphQL points for 1,124 repos and checkpoints every
batch. Do not trust `/rate_limit` — it reported `used: 0` while the quota drained;
read the `x-ratelimit-remaining` response header instead.
