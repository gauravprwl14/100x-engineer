# Findings: one week of real agent sessions, and what to build next

Window: 2026-12-15 to 2026-12-22 (UTC). Data: 75 Claude Code sessions (403 typed prompts, 8,055 tool calls) and 6 Antigravity conversations. Only the user's own prompts, tool names, counts and token usage were read. Tool results were never read.

| # | Finding | Evidence | Status in 100x |
|---|---|---|---|
| F1 | "I don't understand" is the largest correction class | about 9 of 36 flagged pushbacks; pushback replies run 83 words against 10 for an accept | style rules exist, no decision-brief completeness check |
| F2 | Asked-for pieces get dropped, mostly "also ..." tails on follow-ups | about 6 of 36; the checklist hook starts at 400 characters and 3 asks | partial |
| F3 | Boundaries get restated ("don't push", "don't touch production", "keep it generic") | about 6 of 36 | rules are written down, nothing enforces them per session |
| F4 | Recommendations are challenged on trade-offs | pushback rate 29% (19 of 65 decided replies); 55 of 120 replies unclear | approach-selection skill and bench cases exist, no recommendation contract |
| F5 | A few very long sessions carry the load | 6 of 75 sessions hold 207 of 403 prompts, stay open 20 to 124 hours, compact 3 to 7 times | work brief and fork guard exist; adoption unmeasured |
| F6 | Checks go stale before commits | 41 of 255 commits (16%) followed an edit with no fresh check | gate blocks only where a policy file exists |
| F7 | First drafts of reports are wrong often enough that the second pass pays | up to 211 of 373 re-check lines (57%) reported a change; the match is by prefix, so treat it as an upper bound | hook exists; checks run late, not in-turn |
| F8 | Skills are rarely chosen by the model | 30 skill calls in 75 sessions; the router skill once; the user typed `/100x:pr-review` (7) and `/100x:autopilot` (9) by hand | trigger evals test descriptions, not field use |
| F9 | The user is the router from chat and links into the agent | about 10 sessions open with "read this link and explain"; 61 prompts (15%) are over 2,000 characters | `pr_snapshot` only |

Highest-value next step: a weekly retro tool that turns this analysis into a repeatable trend report, so every other change is measured and not argued.

## Method and what it did not exercise

- Files: every top-level session under `~/.claude/projects` and `~/.cc-1/projects` modified in the last 8 days.
- A session opened earlier counts in full, so some activity predates 15 December.
- Corrections are a keyword match on short follow-up prompts (36 flagged), then grouped by hand. The counts here come from throwaway scripts over the session transcripts, not a command in the repo; `100x retro report` (next PR) recomputes the comparable ones on any machine.
- Some flags are approvals with an extra ask, so the grouped counts are approximate.
- "Verified" means a test, lint, typecheck, build or `100x verified` command ran in Bash. Docs and analysis sessions have none, so read F6 as an indicator.
- Hours are wall-clock between first and last message, not active time.
- Subagent transcripts were not scanned, so skill use inside subagents is uncounted (F8).
- Re-check lines are classed "changed" when they do not start with "no changes"; one sample read "changed nothing", so the 57% is an upper bound.
- Antigravity replies were not decoded. Nothing proposed below was tried live.

## F1 Explanations that do not land

Repeated asks: "explain with an example, 2 happy and a few negative scenarios", "show the flow with the missing step", "help me understand with visuals". Each came after a decision was put to the user with ids and shorthand they had not seen defined.

Fix: a decision-brief standard. Plain cause first, one happy and one negative scenario per option, a diagram that names every step the text names, every id defined on first use. Add a check that fails a brief missing any of these.

## F2 Dropped asks

The existing hook adds a checklist note only for long prompts with three or more asks. Several of the drops seen here were two- and three-ask follow-ups where the last ask began with "also".

Fix: count follow-ups with fewer asks when they contain "also", and check the final message against the list of asks before the turn ends.

## F3 Boundaries restated

Examples in one week: do not push or commit in a shared repo, do not touch production, edit the workspace file and not the plugin, keep the plugin free of project specifics.

Fix: treat a typed prohibition as a session-scoped rule. Record it, enforce it in a pre-tool hook, and show it in the work brief after a compaction.

## F4 Recommendations challenged

Pushbacks name a rejected runner-up ("why not both?"), a number that did not reconcile, or an existing convention the proposal ignored. The user's own stated goal is to pick the best option by default, without making them think hard.

Fix: a recommendation contract. Each recommendation carries evidence pulled from the real system (callers, load, existing conventions), the runner-up and why it loses with a number, and what would flip the choice. Measure it with the existing pushback rate on a fixed set of cases.

## F5 Long sessions

Six sessions hold half of all prompts. Cache reads were 3.2 billion tokens against 16.7 million output tokens, about 190 to 1, which is the cost of carrying old context. There were 47 compactions, 29 of them manual.

Fix: first test whether corrections rise after a compaction. If they do, nudge a checkpoint and a fresh start from the work brief at the second compaction.

## F6 Stale checks

Every committing session ran a check at least once; 18 of 41 sessions that edited files via Edit or Write never did, mostly docs work. The plugin's own start-up text says commit and PR checks only warn when a repo has no verification policy.

Fix: infer a starter policy from the repo's own entry points (`package.json` scripts, `Makefile`, `pyproject.toml`) so the gate has teeth on first use. `scripts/verified.py` has no inference step (grep for `infer` and `propose` finds none).

## F7 The second pass pays, so move it earlier

Sample corrections it made: a count of 10 corrected to 9, a stale claim about the current branch, a test run described but not run, a screen-reader claim that was backwards. These are checkable facts.

Fix: run the claim checker on numbers, paths and counts before the report is written, and keep the model-based second pass for what the checker cannot reach. 162 of 373 passes found nothing, which is cost.

## F8 Skills in the field

The model rarely picks a skill unprompted. The user typed `/100x:pr-review` 7 times and `/100x:autopilot` 9 times by hand.

Fix: measure skill use per prompt type first. Then add one deterministic route for the unambiguous trigger, a pull request URL.

## F9 Manual intake

About 10 of 75 sessions open with a pasted link and "read this and explain", and 61 of 403 prompts (15%) run past 2,000 characters, usually a pasted thread or a copied review. The agent cannot see the page behind the link, so the user acts as the router between chat, tickets and the agent.

Fix: a generic `intake <url>` with pluggable resolvers (GitHub built in, chat and docs through whatever connector a project configures) that writes the resolved thread, linked items and open questions into the work record.

## Podcast ideas against this week

| Idea from the podcast | This week | Gap |
|---|---|---|
| Agent runs the app like a user | about 490 browser-driving tool calls, ad hoc | no standard run-and-observe recipe that leaves evidence in the PR |
| Encode review into the codebase | 41 stale-check commits | repeat review findings do not become lint rules |
| Trust ladder | autopilot logs overrides | no read-only first tier |
| Outer loop | user pastes links by hand | F9 |
| Intent is the bottleneck | 29% pushback, long pushback replies | F1 and F4 |
| Hold back what fails dogfooding | not observed | none to report |

## Antigravity

Six conversations, 20 to 22 December, each one or two steps: a smoke test, a social-reply writer and a video-refurbishing prompt with a strict JSON schema. They look like headless calls from a local content tool, not coding sessions, so they show no coding-workflow lessons.

The older folder `~/.gemini/antigravity` is empty; the live store is `~/.gemini/antigravity-cli`.

The store keeps no outcome or feedback per call, so output quality cannot be measured from it.

## Backlog

| Rank | Build | Effort | Why first |
|---|---|---|---|
| 1 | Weekly retro report: corrections, pushback rate, re-check change rate, stale-check commits, compactions, long-session share | S | turns everything below into a number that moves |
| 2 | Recommendation contract plus a fixed eval set | M | the user's stated goal |
| 3 | Decision-brief standard and checker (a different tool from `scripts/brief_check.py`, which checks briefs for missing premises) | S | largest correction class |
| 4 | Ask ledger that includes follow-ups, checked at stop | S | cheap, recurring |
| 5 | Starter verification policy inferred from the repo | M | gives the gate teeth |
| 6 | Session-scoped boundaries | M | ends repeated restating |
| 7 | In-turn claim pre-check | S | catches F7 earlier |
| 8 | Intake resolver | M | removes manual routing |
| 9 | Field skill-use metrics, then a PR-URL route | S | measure before routing |
| 10 | Instruction-load probe harness (about ten throwaway sessions on one day probed this manually) | S | check `audit_agent_config` first |

## Open questions

1. Which of the nine should the retro report track first?
2. Is a read-only first tier for autopilot wanted, or is it already trusted?
3. Should the retro report write to the work record's private home under `~/.config/100x/`, with nothing in the repo?
