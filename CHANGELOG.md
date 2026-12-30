# Changelog

All notable changes to this plugin. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow
`.claude-plugin/plugin.json`'s `version`, which is what decides when an installed copy
updates.

## [0.3.0] - Unreleased

Engineer agents now apply the coding and writing standards while they write, not only at
review. Every new check warns and never blocks, except two: the closing-report Stop hook,
which holds back a delegating turn's stop once, and the orchestrate done loop, where
`done check` exits non-zero on a failed item and the work goes back for at most 3 fix
rounds, never a push.

### Added

| what | where |
|---|---|
| PR descriptions state the intent and show how a person tries the change: an **Intent:** line in the Summary (who can do what afterwards, what is left alone), and for a visible change a `Try it as a user` walkthrough (a persona, 3 to 5 steps, one mischief step, a Result column that says what the author saw or `not run`). `prose_check` warns with `ui-without-try-it` when a UI diff has neither the section nor "No user-facing change"; that phrase (or "No UI change") also silences `ui-without-images` | `skills/pr-description` rules 12 and 13, `docs/WRITING.md`, `scripts/prose_check.py` |
| Taste loop for UI work: `design_taste` checks a design brief, keeps a taste log of the owner's rejected designs in `DESIGN.md`, mines past sessions for corrections (`--mention`, `--loose`), and inventories duplicate or raw UI primitives; `ui-guardrail` and `design-craft` call it. A 24-run blind bench found no gain over placebo yet | `scripts/design_taste.py`, `skills/ui-guardrail/`, `research/41-findings-taste-loop-bench.md`, ADR-0028 |
| Replay bench: 20 cases that recreate the failures a user corrected most often, run as real `claude -p` sessions against a copied, editable setup (rules, plugin, system prompt, model), with six cases held out and a cap on the weekly limit used | `bench/replay/` |
| Session-start reply rules: a word budget, how to answer a status or final-choice question, explanations built on one worked example, no second ask for an approved step, and a look at neighbouring folders before proposing a new tool | `hooks/session_start.py` |
| The automatic re-check no longer adds a `Re-check:` line (a typed `/100x:recheck` still does) and states the length of an answer over 120 words. In the replay bench it had been making answers longer, median 158 to 198 words. `retro`'s R2 now has few samples | `hooks/recheck_gate.py`, `skills/recheck/` |
| Pre-PR gate: where a `.100x-pre-pr.json` is found at or above a repo (a workspace sets it once, a repo overrides keys, no file means off), `gh pr create` is denied once with the review and docs work the diff's size calls for (skip, docs check, or review plus docs check; risky paths always review), and `100x pre_pr record` stores the answer per commit, so a later commit asks only for what changed since. Never runs per commit or push | `hooks/pre_pr_gate.py`, `scripts/pre_pr.py`, `tests/test_pre_pr.sh` |
| Warn-only writing checks on `gh pr comment`, `gh pr review` and comment or reply API calls, and on long chat answers (listed only when the re-check already blocks; `HUNDREDX_CHAT_CHECK=off`); reader-first rules for pages and explanations; bench cases 22-24, opt-in | `hooks/require_verification.py`, `hooks/recheck_gate.py`, `scripts/prose_check.py`, `docs/WRITING.md`, `bench/cases/22-*`…`24-*` |
| `/100x:artifact-craft` and `artifact_check`: the order of a readable page, a self-contained kit of accessible parts, and warnings for the defects a program can decide (title, h1, lead paragraph, long paragraphs, missing in-page navigation, template text, terms from `artifact_glossary` in `.100x.json` used before defined). A `PreToolUse` hook adds the warnings when an MCP artifact publish or edit tool is called; it never blocks. It cannot judge clarity | `skills/artifact-craft/`, `scripts/artifact_check.py`, `hooks/artifact_gate.py` |
| Project facts: the agent records a lasting fact when the user corrects it (`facts add`), with no approval per fact; a rule engine merges repeats, lets an opposite claim replace the old fact, refuses secrets and personal data, and retires facts unused for 90 days or whose check fails twice (cap 40 per project). A prompt hook adds at most 3 matching facts within 600 characters, and nothing when none match; the session-start context is unchanged. `facts_mine` lists a project's past corrections for a one-time catch-up and reports instructions typed in 4+ sessions on 3+ days as rule or skill candidates. The store is private, under `~/.config/100x/facts` | `scripts/facts.py`, `scripts/facts_mine.py`, `hooks/facts_hook.py`, ADR-0020 |
| `/100x:ux-audit` and `ux_audit`: a whole-app UI/UX audit for any stack. A map of screens and journeys, a whole-tree pre-pass with the existing a11y, ui-baseline and slop checkers, five blind lenses (navigation, first-time comprehension, minimalism, standards and accessibility, structural friction), and a Defender that rules on every finding. `ux_audit` checks each finding's evidence against the code (an invented line, absent quote or inferred-only catastrophe fails), refuses vague fixes, obvious tips and a WCAG failure rejected as subjective, scores five areas 0-10 deterministically with a catastrophe cap and a coverage mark, ranks fixes F1..Fn by Nielsen severity then effort, and builds a self-contained before/after preview (tabs, drawers, four states, pins) that refuses scripts and external URLs | `skills/ux-audit/`, `scripts/ux_audit.py`, `scripts/data/ux_preview_shell.html`, `tests/test_ux_audit.sh` |
| `/100x:ui-guardrail`: the build-time half of `ux-audit`. Before writing UI the agent reads the design contract, inventories existing components, and states the job in two lines; the hard floor is one primary action, four states, plain-language buttons and progressive disclosure; after writing it looks at the page in a real browser at 1440 and 375 px and hands the result to a fresh-context reviewer using the stranger and minimalist questions. With no `DESIGN.md` it builds against a verified default theme per surface (`design_theme resolve`), and a project file always wins. It adds no checklist `design-craft`, `ui-baseline` or `accessibility` already own, and runs their checkers | `skills/ui-guardrail/` |
| `/100x:autopilot`: a skill you call on purpose that makes the session an executive manager. It sizes the goal (does small work itself, one agent for medium, the orchestrate plan for large), delegates with a brief, reads agent reports as claims, lets agents ask it for a reviewer, QA or a missing expert through `follow_ups` and for decisions through `questions`, at medium and large size reviews and QA-checks every PR, including ones other threads raise, and stops only for one-way doors, questions about money, compliance, data residency or retention, ambiguous goals and approvals; SLO numbers and device targets proceed on a flagged assumption. Costs no context until called (`disable-model-invocation`) | `skills/autopilot/` |
| `autopilot`: the manager's decision log. Every decision is logged against a rule id from `scripts/data/autopilot_rules.json`; `stats` shows how often each rule fires and how often the user overrides it, and flags rules to review and missing agents to propose, so the rules improve from data | `scripts/autopilot.py`, `scripts/data/autopilot_rules.json`, `tests/test_autopilot.sh` |
| `autopilot audit`: after a run, lists each step the skill requires at the run's size as ok, skipped, excused or unknown, from the run log and, in the part of each session transcript that belongs to the run, the 100x tools its Bash calls run, its Agent, Skill and Read calls, and typed slash commands, and exits 1 while a step is skipped. `autopilot skip` records why a step was left out on purpose, `autopilot flag` records a condition (users see it, a deploy, a security surface, a vague goal) that makes a step required, and `autopilot show` lists open steps under Needs you. The steps live in one data file that a test keeps in line with the skill. Prints step ids and statuses only, never transcript text | `scripts/autopilot.py`, `scripts/data/autopilot_steps.json`, `skills/autopilot/SKILL.md`, `tests/test_autopilot_audit.sh` |
| `bug_ledger`: a six-line diagnosis ledger for `bug-fix` (symptom, reproduced, layers traced, second signal, disproof, blind spots). `lint` lists the empty lines; `gate` flags a message that states a cause ("likely", "setup issue", "not our bug") while a line is empty, unless the message states its gap. Advisory, `--strict` exits 1. `bug-fix` gains rules 8 and 9 and a diagnosis reference with two bug classes | `scripts/bug_ledger.py`, `skills/bug-fix/references/diagnosis.md`, `tests/test_bug_ledger.sh`, issue #43 |
| `brief_check`: flags a brief that closes a question ("do not relitigate", "do not reopen") without the premise it rests on, so the agent cannot re-check it, and with `--review` a reviewer brief that lists what to look for; advisory, `--strict` exits 1 | `scripts/brief_check.py`, `tests/test_brief_check.sh` |
| Session-start context tells the agent to choose the approach that fits what the project already has, the smallest that fits, and to say in its final message what it chose, the main alternative it rejected and the project fact that decided it. In the bench's 9 plugin sessions on cases 16-18, no skill was loaded, so this line is the only place the rule reaches the agent | `hooks/session_start.py` |
| Bench cases 16-18 test choosing well: login where the app already has server-side sessions, a failed-login limit where four workers share only SQLite, and a welcome email where a job queue already exists; each checks the fitting approach was picked and the final message says why; opt-in (`--case '*-choose-*'`), since two paid runs tied between arms. Bench checks now kill whatever the code under test leaves running and count only tests unittest runs | `bench/cases/16-*`…`18-*`, `bench/checks.py`, `bench/samples/` |
| `pushback`: counts, from past session transcripts, how often the user accepted or pushed back on a recommendation, by month, so a change to how recommendations are made can be compared before and after; a keyword match that writes nothing to disk | `scripts/pushback.py`, `tests/test_pushback.sh` |
| `retro`: a local scorecard over past session transcripts. `retro report` computes eleven outcome, reliability and effort metrics (first-time acceptance, correction rate, fresh-check commits, prompts per shipped session, long-session share, context carry and five more) with the change since the previous equal-length window, and compares sessions that used a subagent, skill or slash command with sessions that did not; `retro mark` records a dated change and the report judges its target metric over the two ISO weeks before and after. It reads typed prompts, tool names, counts and token usage, never tool results, prints no prompt, and keeps its state under `~/.config/100x/retro` (a report goes to `--out` when given); it never writes inside a repository | `scripts/retro.py`, `tests/test_retro.sh` |
| `decision_brief_check`: a checker for a decision brief a person can read cold. It fails a brief whose first line is not one plain sentence, whose options lack a happy and a negative example, that does not mark exactly one Recommended option with a runner-up and a cited fact for why it loses and a line saying what would flip the pick, or that uses an undefined id or acronym. The `approach-selection` skill now requires that shape and runs it. English briefs in markdown only; benchmark case 21 grades it. |
| `design-craft` anti-slop skill (progressive-disclosure surface router for landing, web-app, mobile-expo, mobile-native, motion, and component/journey/scrim `patterns`), 21 live-Framer-derived WCAG-verified OKLCH themes (`design_theme`), 22-rule deterministic static + headless Chrome CDP slop checker (`design_slop_check`), and empirical 48-site + Wave 1 20-template dual-viewport findings corpus; preloaded on `frontend-engineer` and `mobile-engineer` | `skills/design-craft/`, `scripts/design_theme.py`, `scripts/design_slop_check.py`, `research/38-findings-anti-slop-design-corpus.md`, `tests/test_design_craft.sh` |
| One writing standard for PR descriptions, commits, review comments, replies, docs, chat answers and code comments: size proportional to the change, claims next to their proof, one evidence vocabulary and one severity scheme | `docs/WRITING.md` |
| `prose_check`: 17 text rules (body budget, long paragraph, claim without evidence, filler, self-ticked box, review comment without severity or scenario, reply without a sha, and more) | `scripts/prose_check.py` |
| `pr-description` skill | `skills/pr-description/` |
| `pr_scope`: files outside a PR's declared scope, or also changed on a sibling branch of a stack | `scripts/pr_scope.py` |
| `fails_without_fix`: reverts the source change in a throwaway worktree (repo hooks off) and checks the new tests fail; `--link-deps` links gitignored `node_modules`/`.venv`/`vendor/bundle` | `scripts/fails_without_fix.py` |
| Engineer standards card read at write time | `reviewers/_engineer-standards.md` |
| Rails, Django/FastAPI, Express/Node and Go reviewers; insecure IaC defaults; Ruby, Kotlin and Swift in `language-verification` | `reviewers/`, `skills/language-verification/` |
| Output benchmark: 18 scenarios run through `claude plugin eval` against no plugin, the previous version and this one | `bench/` |
| `explain` cognitive and visual learning upgrade: `"layout": "readable"` pages gain a top-level dual-entry toggle (**New here (Full map)** default vs **Have context (Delta)** fast path), stepped visual focus on both `svg.map` and `svg.sysmap` (interactive journey stepper below the map), spatial-contiguity inline callouts (`step.callouts`, `sys-part.callout`), offline visual mental-model aids (`visual_aids`: `analogy`, `contrast`, `cards`), light-tier micro-prediction (`checks` ≤ 2 rendered interactively in light cards and readable mode), non-blocking working-memory `NOTE` hints (>5 items/group or active nodes/step), optional collapsible stress-test `lenses`, and a strictly opt-in `v1 -> v2 -> v3` `evolution` ladder (`flow new --evolution`; never generated unless explicitly asked). Additive on `schema: 1` with 100% backward compatibility | `scripts/flow.py`, `skills/explain/`, `tests/test_flow.sh` |
| `explain` skill: on-demand visual step-through of a PR, file or concept — map, flow, what can go wrong, each fix replayed as its own scenario, the decision, an evidence tag per claim; light (static step cards + `.md` export) or `--heavy` (animated, compare tab, en + ja); project settings read from the target's `CLAUDE.md`/`AGENTS.md` | `skills/explain/` |
| `flow`: checks a walkthrough's `scenario.json` against the code (anchors at the pinned SHA, `git grep` absence counts, tagged numbers, a fix or `open` per issue, tier budgets, reducer expectations) and builds it into one offline HTML page | `scripts/flow.py`, `tests/test_flow.sh` |
| `explain` pages say what the PR is for before they animate it: `context` (a purpose a newcomer follows, in and out of scope, which entry points are animated), `terms`, an `origin` on every issue (`in-code`, `found-in-review`, `what-if`), a pseudocode `outline` with each line citing its real line, per-step `code`, and a code pane beside the diagram showing pseudocode or the real lines `flow build` reads from git at the pinned commit; `flow check` flags identifiers in step titles that are not terms; research reuses a pr-review run's `1-context.md` | `skills/explain/`, `scripts/flow.py` |
| `explain` pages open with a Contents index (one row per section: what it answers, a count), every section after it collapses (evidence starts collapsed), and an optional `diagrams` list (sequence, flowchart, state, er, class; light ≤ 2, heavy ≤ 4) renders beside the outline, each cited or tagged `inferred`; `flow check` validates each source with `check_diagrams` and its `kind`; the page stays offline except diagrams, which fall back to their source | `skills/explain/`, `scripts/flow.py` |
| `explain` pages open with a summary: the purpose as one plain sentence, a TL;DR from an optional `tldr` (`what`, `how`, `watch_out`, one plain sentence each; `flow check` flags a long or jargon-filled one) and an at-a-glance strip (changes, risks, decision, confidence); `diagrams` gains `mindmap` for a concept or module overview (its parts and how they group), validated by `check_diagrams` | `skills/explain/`, `scripts/flow.py`, `scripts/check_diagrams.py` |
| `code_ref`: every function and class in a Python file, read from the parse tree (line span, signature, decorators, first docstring line, branch count, which listed symbols use it), with a sha256 per file so `code_ref check` catches a stale reference; `explain` pages take an optional `reference` (files, the symbols to show, a one-line note each) that `flow check` checks against the code and `flow build` renders as a Code reference section; a word of the subject's repo name (`100x`) is no longer a bare number; a concept page's scope lists read "In scope", not "In this PR" | `scripts/code_ref.py`, `scripts/flow.py`, `skills/explain/`, `tests/test_code_ref.sh` |
| `explain-sync` skill and `explain_sync` tool: after merges to main, `status` lists each merge since the last synced commit (`explain/.sync.json`, committed), the pages citing lines those merges rewrote (or files in their Code reference), every page's `flow check`, and changed plugin files no page cites; the skill updates only those pages with parallel agents, re-checks counts and indexes, and `pin` moves the bookmark only once every page checks clean. Part pages for the verification gate, re-check, orchestration, decision records, work record, session find, explain engine and PR review | `skills/explain-sync/`, `scripts/explain_sync.py`, `tests/test_explain_sync.sh`, `explain/` |
| `comprehension-mapper` preloads `explain`; the router's understand row names it for walkthroughs | `agents/comprehension-mapper.md`, `skills/100x/SKILL.md` |
| `pr-review` Design and Scenario lenses: conditional agents that challenge the PR's 1–3 decisions (one-way door, no alternative, recurring cost) and list inputs neither code nor tests handle; ≤ 5 items each, unproved ones become questions; `--design`, `--scenarios`; gate G15-lens | `skills/pr-review/`, `scripts/data/pr_review_{design,scenario}_fragment.json` |
| Screen-pattern checklists: 9 screen-behaviour families (settings, destructive-action, form, list-table, detail-view, auth-screens, scheduling, checkout, money-transfer), 3 per-role rows, and a generic screen-name vocabulary a project extends with its own `screen_patterns.json`; `plan_feature new --screens/--roles`, read-only `plan_feature cases`, and `testplan new` rows for open screen and role edge cases; ui-baseline, diff-review, qa-strategy, feature-planning, three agents and the pr-review Scenario lens run `cases` | `scripts/data/edge_cases_ui.json`, `scripts/data/screen_patterns.json`, `scripts/plan_feature.py`, `scripts/testplan.py`, `tests/test_screen_patterns.sh` |
| Bench cases 13-15 (build, test-plan and review a settings screen), a per-arm count of runs that called `plan_feature`, and `run.sh --old-ref` | `bench/` |
| `session-alias` skill and `session_alias` tool: name the current session from what it covered, list names, and print the resume command (with `CLAUDE_CONFIG_DIR` for a `~/.cc-1` session); reads and writes the alias file ecc's `sessions` skill used, so its names keep resolving | `skills/session-alias/`, `scripts/session_alias.py`, `tests/test_session_alias.sh` |
| `pr-review` structure pass: the PR reviewer checks approach, naming, placement and readability against the repo's closest existing analog, adds two coverage rows and `STR` items, and the Design lens also challenges a cheap-to-undo choice that has a simpler alternative; `"structure_pass": false` in `_meta/settings.json` turns it off | `skills/pr-review/references/structure-pass.md`, `decisions/ADR-0010-*` |
| `workspace` skill and `workspace` tool (`init`, `check`, `status`, `locate`): scaffolds and audits multi-repo parent directories (`AGENTS.md` + `@AGENTS.md` pointer, child-repo precedence, work-routing table, `.gitignore` isolation, `local-only` push guards, worktree health, port collisions), bridges external worktrees via `--git-common-dir` in `SessionStart`, and keeps `<workspace>/code-review/<repo>/` in git-backed workspaces | `skills/workspace/`, `scripts/workspace.py`, `hooks/session_start.py`, `scripts/pr_review.py`, `tests/test_workspace.sh` |
| `closing_report` Stop hook: a turn that delegated work (a turn that only used Explore, Plan, claude-code-guide or web-fetch agents does not count), or was woken by a finished task, and ends in 800+ characters must end with Done / Decided for you / Needs you / Next; blocks once, `HUNDREDX_CLOSING_REPORT=off` turns it off | `hooks/closing_report.py`, `docs/WRITING.md`, `tests/test_hooks_closing_report.sh` |
| `prompt_checklist` UserPromptSubmit hook: a 400+ character prompt holding 3+ requests, or a prompt of any length with 2+ requests where an "also"-style cue (also, and also, plus, one more thing, additionally) introduces a further request, gets a note to list them as a numbered checklist first (English prompts only; pasted logs are not counted, and a prompt over 20,000 characters outside code fences is skipped); `HUNDREDX_PROMPT_CHECKLIST=off` turns it off | `hooks/prompt_checklist.py`, `tests/test_hooks_prompt_checklist.sh` |
| `prose_check` `ui-without-images`: a PR body for a diff that changes UI files (web components and styles, Rails and Angular views) needs a Before / after image or "No UI change"; `--changed-files` passes the diff | `scripts/prose_check.py`, `hooks/require_verification.py` |
| `done`: a project's finish line as a checklist, layered like `CLAUDE.md` files: built-in `clean` and `pushed`, then every `.100x-done.json` from the filesystem root down to the working directory (so one can sit above a shared repo), then `HUNDREDX_DONE_FILE`, then `--file`; a nearer layer adds items, overrides an inherited id in place, or drops one with `"disabled": true`, and `--no-inherit` takes only the most specific; plus project commands run only with `--yes`, shown first, and refused when their text shows a known commit, push, tag or publish command; the orchestrate skill loops on it, at most 3 rounds | `scripts/done.py`, `skills/orchestrate/`, `docs/OPERATING-MODEL.md` §6, `tests/test_done.sh` |
| Spec §3b Precedent: for each need, the closest existing endpoint, table, service, component or screen (or the search that found none) and reuse / extend / new; `plan_feature audit` warns on a missing or malformed table; a design-brief step before any spec, proposal or mock | `scripts/plan_feature.py`, `skills/feature-planning/references/design-brief.md`, `skills/feature-planning/`, `skills/solution-architecture/` |
| `agent_report` screen evidence: a done screen change needs a screenshot, recording or live URL (`artifact`), not only a curl call; the orchestrator sends such a report back once | `scripts/agent_report.py`, `agents/frontend-engineer.md`, `agents/mobile-engineer.md`, `skills/orchestrate/` |
| `prose_check` `local-image`: a PR body image whose target is not an http(s) URL (a path on disk, or an `![Uploading …]()` placeholder) renders broken on GitHub | `scripts/prose_check.py`, `docs/WRITING.md` |
| `pr_images`: gets local screenshots into a PR body as a GitHub-hosted Before / after table with no commit, screenshots branch or third-party host. `plan` pairs `before/` and `after/` (or `<name>.before.<ext>`) shots and agent-report `artifact`s, checks each file's first bytes, GitHub's 10 MB limit and matching pixel widths, and stages them under unique names; `urls` maps the URLs GitHub's editor inserted back by alt text; `render` writes the table between markers in the body; `check` lists local image targets. It never uploads or calls `gh` | `scripts/pr_images.py`, `tests/test_pr_images.sh` |

### Changed

| what | before | now |
|---|---|---|
| per-user data | each tool chose its folder; pr-review used `~/.config/pr-review`, session aliases `~/.claude/session-aliases.json` | one home, `~/.config/100x` (`HUNDREDX_HOME` moves it), resolved by `_paths.user_path`; an old pr-review or alias folder is still used until moved; `tests/test_one_home.sh` fails a tool that builds its own path |
| `craft_check` naming | generic-noun stoplist | adds `short-names`, `abbreviations`, `boolean-predicate`, `function-verb`, `method-names`, `magic-number`; a repo allowlist in `.100x.json` `craft_allow_names`; unsupported languages are named, not passed silently |
| backend, frontend and mobile engineers | no `code-craft`/`test-design`; Verify ran task commands and `bloat_check` | preload both; a context card before the first edit; `craft_check`, `perf_check`, `appsec_check` in Verify; behaviour evidence for user-visible `done` |
| router | single-agent changes skipped review | `code-reviewer` on any 2+ file change, `security-reviewer` when routes, auth, input, tenancy, uploads or infra change |
| `code-reviewer` | naming skipped once a higher blocking finding stopped the widening | naming and readability is a separate pass |
| recheck on subagents | off unless configured | on for the three engineer agents by default |
| `agent_report` | — | optional evidence `kind` (`build`, `test`, `behaviour`); warnings for UI/API `done` without behaviour evidence, source without tests, and no context card |
| commit and PR gate | — | adds `prose_check` and `pr_scope` findings to the hook's context on `git commit` and `gh pr create/edit`; the allow or deny decision is unchanged |
| recheck's closing line | `verified <what>` | `verified <what> (<file:line or command>)` |
| `function-verb` length | counted the docstring, so a documented 6-line `overdue_invoices` was flagged | counts code lines only |
| session start | docs rule only | adds the chat rule: the first sentence is the answer, not a heading |
| bench | one strict LLM rubric each for 07 and 09; verb-first names required; ran with git blocked | single-criterion graders; verb-first only past 10 code lines; `run.sh` stops when agents would get the blocked `/usr/bin/git` shim |

## [0.2.0] - Unreleased

### BREAKING

Each of these fails quietly for a 0.1 user, so each has a step. The same steps, with
commands, are in the README under "Migrating from 0.1".

| what changed | 0.1 | 0.2 | what to do |
|---|---|---|---|
| plugin name, so the skill prefix and install id | `100x-engineer:<skill>`, `100x-engineer@100x-engineer` | `100x:<skill>`, `100x@100x-engineer` | `claude plugin uninstall 100x-engineer@100x-engineer`, then `claude plugin install 100x@100x-engineer`; rename any hand-written `enabledPlugins` key and `100x-engineer:` references |
| marketplace name, so the install id | `100x-engineer@100x-local` | `100x@100x-engineer` | `claude plugin marketplace remove 100x-local`, then `claude plugin marketplace add gauravprwl14/100x-engineer` and `claude plugin install 100x@100x-engineer`; rename any hand-written `enabledPlugins` key |
| skill | `decision-log` | `decision-records` | update references (`/100x:<skill>`, agent `skills:` lists, notes) |
| skill | `engineering-ledger` | `decision-records` | as above |
| skill | `typescript-verification` | `language-verification` | as above |
| skill | `python-verification` | `language-verification` | as above |
| skill | `go-verification` | `language-verification` | as above |
| skill | `scoped-review` | `diff-review` | as above |
| skill | `reviewing-others-code` | `diff-review` | as above |
| tool invocation | `python3 scripts/<tool>.py` | `100x <tool>` | the old form resolved only inside this repo |
| tier on `prd new` and `plan_feature new` | `--scale`, defaulted when omitted | `--tier <prototype\|small\|growth\|scale>`, required | add `--tier`; `--scale` remains an alias |
| record location | top-level `prds/`, `specs/`, `decisions/`, `rca/`, `lessons/`, `ledger/` | under the records root: `.100x.json` `{"root": "<dir>"}`, then `HUNDREDX_ROOT_DIR`, then `docs/engineering` | nothing to do to keep working (existing top-level collections are used, with a warning); set `.100x.json` to settle it |
| verification receipt | unsigned | HMAC-signed with a key in `~/.config/100x/` | re-run each check through `100x verified`; 0.1 receipts are rejected |
| commit gate with no policy file | silent | warns | add `.claude/verification-policy.json`, or `{"mode": "off"}` to silence it |
| receipt file location | `.claude/verification-receipt.json` in the worktree | the per-worktree git directory, `git rev-parse --git-path 100x/verification-receipt.json`: never a worktree change, one per linked worktree | nothing to do: the old file is ignored, with a note saying to delete it; no `.gitignore` entry is needed |

### Added

- A second plugin in the marketplace, `learn` 0.1.0 (`plugins/learn/`, install
  `claude plugin install learn@100x-engineer`): `/learn:guide` turns an RFC, design doc,
  finished postmortem, architecture note or talk transcript into a visual HTML/Markdown
  guide. Adapted from the visual-learning-guide skill with its review's fixes: a narrowed
  description and "Not for" routing, `summary` as the no-command default for short asks,
  key-point coverage computed by `plugins/learn/scripts/coverage_check.py` from
  `inventory.json` and `data-kp` tags, an escaping rule for source text, a self-contained
  shell (no web fonts) with print, focus, drawer and `aria-current` fixes, per-technique
  snippets instead of reading the 88 KB gallery, and `INDEX.md` for multi-file Markdown.
  No quality benchmark is claimed (`plugins/learn/evals/README.md`). `100x` does not load
  it, and its skill and test counts exclude it; `tests/run_all.sh` also runs
  `plugins/*/tests/` and lints `plugins/*/skills/`.
- `/100x:100x`, a router that names the intent and tier of a plain-English
  request, applies built-in defaults and asks at most five questions.
- Eleven specialist agents in `agents/`, with the contract in `docs/OPERATING-MODEL.md`.
- Skills: `100x`, `orchestrate`, `requirements-intake`, `app-security`, `data-lifecycle`,
  `qa-strategy`, `release-rollout`, `ui-baseline`.
- `bin/100x`, one entry point for every tool from any project. `100x list` shows the tools
  for your project; `100x list --all` adds the maintainer tools (`agents_lint`,
  `lint_skills`, `run_evals`, `safety_audit`, `skill_triggers`), which check this plugin
  itself.
- Tools: `baseline` (defaults by work type, tier and risk), `plan_dag` (task-graph lint),
  `agent_report` (agent report lint and replay), `testplan` (QA test plans and AC
  traceability), `appsec_check`, `ui_baseline_check`, `agents_lint`, `verify_fingerprint`.
- `AC-<n>` acceptance-criterion ids carried from PRD to spec to test. A test counts for a
  criterion only when tagged `<feature>/AC-<n>`, for example `test('tagging/AC-1 …')`.
- `100x agent_report lint <report> --graph plan.json --cwd <worktree>` checks git's changed
  files against the task's declared files; `100x agent_report replay <report> --graph
  plan.json --cwd <worktree> --yes` re-runs only the plan's declared verify commands and
  compares exit codes. Reports declare `"schema": 1`.
- Agent reports may carry `findings` (`id`, `severity` critical|major|minor|trivial,
  `confidence` definite|probable|possible, `location`, `issue`, `fix`, `blocking`), and
  each evidence entry an `expect_exit` (default 0) that `done` is judged against; a plan's
  declared verify commands still need exit 0. A blocking finding unblocks `needs-decision`
  like a blocking question, and `agent_report summary` merges findings, blocking first.
  Read-only roles (requirements-analyst, solution-architect, code-reviewer,
  security-reviewer, independent-verifier) may report on their own `task_id`.
- `100x plan_dag stamp plan.json` records the approved spec's path, its sha256 and the
  base commit. `plan_dag lint` then requires that spec to pass `plan_feature audit` with
  status `ready` and to match the stamped hash ("re-plan or re-approve"), defaults
  `--spec` to it, and fails a task that claims an AC the spec does not define.
- A feature's files live together in `<root>/specs/<feature>/`: `spec.md`, `plan.json`,
  `testplan.md` (where bare `testplan new --out` now writes) and `reports/<task>.json`.
- `.100x.json` accepts `"schema": 1`; `"root"` is optional, and any other key is refused
  with a did-you-mean.
- `SessionStart` hook naming the router and `100x list`; `Stop` hook that, in block mode,
  stops a turn ending with changes and no matching receipt.
- Policy `required_checks` as an object binding each label to its command,
  `{"test": "npm test"}`; the gate requires the receipt to have run that command.
- Skill `pr-review`: `/pr-review <pr-url>` reviews a GitHub or GitHub Enterprise PR into one
  `review.json` per PR and SHA-pinned rendered files under a review root outside the repo
  (`code-review/<repo>/` beside the clone, or `~/.config/pr-review/reviews/…`); `init`
  scaffolds that root with `CONTEXT.md` and `_meta/`; `adjust` edits the comments; `post` sends a
  draft review only after an explicit yes. Tools `pr_review`, `pr_review_gate`, `pr_snapshot`,
  `pr_suggest`. Judgement comes from `diff-review` and `stack-reviewer`.
- `gh` is an allowed dependency of the `pr-review` skill's steps only, never of `scripts/`
  (`decisions/ADR-0002-gh-cli-for-pr-review-confined-to-skill-steps.md`); `docs/SAFETY.md`
  names `post` as the plugin's one GitHub write.
- Generated-documents rule, `docs/OPERATING-MODEL.md` §9: summary first, a `## Contents`
  table on long multi-section files, one `INDEX.md` per multi-file folder. The
  `SessionStart` context points at it, and a `PostToolUse` hook (`hooks/index_check.py`,
  `Write|Edit|MultiEdit`) warns after a `.md` write that breaks it; it adds context only,
  never blocks, writes nothing and fails open.

- Skill `recheck` and a `Stop`/`SubagentStop` hook (`hooks/recheck_gate.py`): once per
  substantive turn (files edited, or an answer of 1,500+ characters) Claude re-audits its own
  answer with one shared prompt (`skills/recheck/references/recheck-prompt.md`). Modes
  `auto|manual|off` via `~/.config/100x/recheck.json` or `HUNDREDX_RECHECK`; subagents are
  opt-in (`subagents: "all"` or an agent-type list). Evidence from two blind A/B rounds is in
  `skills/recheck/references/evidence.md`; `docs/OPERATING-MODEL.md` §10.
- Skill `prompt-bench` and tool `prompt_bench` (`init`, `record`, `snapshot`, `blind`,
  `judge-plan`, `probe`, `aggregate`, `report`): evaluate a prompt or instruction against a
  placebo arm with hidden-ground-truth tasks, isolated subagent runs and blind judges; reports a
  sign-test verdict, ceiling and small-n warnings, cost, and where the prompt belongs.

### Changed

- The commit gate parses the command line instead of matching its first words, so it
  catches the phrasings of a commit, push, PR or publish that 0.1 let through; it also
  gates `gh release create`, and enforces the committed policy when the worktree copy
  differs from it. Its remaining bypass classes are listed in `docs/SAFETY.md`.
- `prd new` and `plan_feature new` require `--tier`; `plan_feature new --kind` is optional
  (default `universal`).
- `plan_feature new` seeds a spec's open questions with at most five class C asks, blocking
  first, then one-way doors; the rest are listed "Deferred to next batch". Baseline items
  gain `when_any` (ask only for the kinds, work, tier or risk named) and `door`.
- `plan_feature audit` requires `covered`/`applied` evidence to be proof: a test or file
  path, a `<feature>/AC-<n>` tag, a runnable command, an ADR id or a §8 `V<n>` row. A
  pasted seeded suggestion is an error; `review` alone passes, counted unverified. It also
  runs `prd audit` on the linked PRD: errors from the `growth` tier, warnings below, and
  `| prd | none |` unlinks it.
- `agent_report lint` diffs against `--base`, else plan.json's `"base"`, else the
  worktree's fork point, else HEAD; requires the report's `agent` to be the task's owner;
  rejects unknown top-level keys; and matches evidence to declared commands by argv, with
  `100x verified [--name X] -- <cmd>` counting as `<cmd>`. `replay` screens the exact argv
  it runs.
- The commit gate also gates `poetry publish`, `hatch publish`, `cargo publish`, `gem push`
  and any `<program> publish`.
- Commit and push are separate commands: a push or `gh pr create` after a commit in the
  same command line is denied, and a `remote.<name>.push` refspec makes a plain push's refs
  unknown, so it is denied too.
- `plan_feature audit` blocks on any malformed `AC-<n>` line and on a deleted seeded edge-case
  or decision row.
- `decide lint` treats each option's `fit` as pass/fail before weighted scoring.
- Marketplace renamed from `100x-local` to `100x-engineer`. Its plugin entry sets no
  description or version of its own, so both come from `.claude-plugin/plugin.json`, the
  one place to bump.
- The list form of `required_checks` (`["test"]`) still loads, with a note that it checks
  labels, not commands.

### Removed

- Skills `decision-log`, `engineering-ledger`, `typescript-verification`,
  `python-verification`, `go-verification`, `scoped-review` and `reviewing-others-code`,
  merged into `decision-records`, `language-verification` and `diff-review` (see BREAKING).

## [0.1.0]

First release: verification-enforced engineering skills with runnable checks, the
`PreToolUse` commit gate, and the research corpus they cite.
