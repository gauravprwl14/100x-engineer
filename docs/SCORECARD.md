# Outcome scorecard: did a plugin change help?

**What it answers:** did a change to a skill, agent, hook or workflow get the user what they wanted with less repeating, fewer mistakes and less cost?

Two kinds of evidence are needed together: a field trend from real sessions (this scorecard) and a controlled A/B on fixed tasks (`bench/`, billed, opt-in). The trend shows what happened; only the A/B shows why.

| Question | Answer |
|---|---|
| Who reads it | a manager (one page, six numbers) and the maintainer (per agent and per workflow) |
| What it costs | nothing: local, stdlib only, no model judge |
| What it reads | the user's own typed prompts, tool names, counts and token usage from local session transcripts. Never tool results. Quoted prompts are redacted and truncated. |
| Where output goes | `~/.config/100x/retro/`, never a project repository |

## Metrics

Known limits of the classifiers, found in review: an ordinary instruction such as "for example ...", "... again" or "don't forget ..." can count as a correction, explanation failure or re-ask, and a commit made after a test run in an earlier command counts as freshly checked until the next file edit. A heredoc or `tee` file write is not seen as an edit. Both errors are small and steady, so they move a trend less than they move a single number; they are the reason the rule above needs two weeks and a guard.

Re-running the baseline window later gives different counts (R1 read 79.1% of 368 commits, against 89% of 300), most likely because the window's last UTC day was still open and sessions kept writing into it. Compare windows that have fully closed.

All keyword classifiers are trend indicators under one fixed word list, not a verdict on any single reply (`scripts/pushback.py` states the same limit).

Baseline of record is the first run of `100x retro report --since 2026-12-15`: 60 sessions, 322 typed prompts in the window, 263 of them follow-ups.

It counts only activity inside the window, so it differs from the earlier hand analysis in `research/39-findings-session-week-review.md`, which counted whole sessions opened before the window.

| ID | Metric | Formula | Better | Baseline |
|---|---|---|---|---|
| O1 | First-time acceptance | accept / (accept + pushback) on replies to a recommendation, from `pushback.py` | higher | 69.1% (47 of 68) |
| O2 | Correction rate | flagged correction prompts per 100 follow-up prompts | lower | 12.9 (34 of 263) |
| O3 | Explanation failures | follow-ups asking for an explanation, example or diagram per 100 follow-ups | lower | 8.7 (23 of 263) |
| O4 | Re-asks | follow-ups re-asking something already requested ("did you", "is it done", "I asked", "also I asked") per 100 follow-ups | lower | 9.9 (26 of 263) |
| R1 | Fresh-check commits | commits with a test, lint, typecheck, build or `100x verified` run since the last edit, over all commits | higher | 89% (267 of 300) |
| R2 | Second-pass change rate | re-check lines reporting a change over all re-check lines | lower, once checks run in-turn | 57.9% (238 of 411) |
| R3 | Tool error rate | tool errors over tool calls | lower | 2.7% (248 of 9,316) |
| E1 | Prompts per shipped session | typed prompts in sessions with at least one commit | lower | 17.3 (173 prompts, 10 sessions) |
| E2 | Long-session share | share of prompts in sessions open over 24 hours | lower | 47.2% (152 of 322) |
| E3 | Context carry | cache-read tokens over output tokens | lower | 213 |
| E4 | Compactions per 100 prompts | compactions over typed prompts times 100 | lower | 15.8 (51 of 322) |

Headline page for management: O1, O2, R1, E1, E2, E3 with the change since the previous week.

## Per agent, subagent and workflow

| Unit | How it is identified | What is reported |
|---|---|---|
| Subagent type | `Agent` tool calls and their `subagent_type`; `Agent` calls in the parent transcript, and subagent transcripts where present for the per-subagent table only | runs, tool errors per run, tokens per run, wall time, and the user's next typed reply to the run's result classed accept, pushback or unclear |
| Skill | `Skill` tool calls | calls per 100 prompts, and O1, O2, R1 for sessions that used it against sessions that did not |
| Workflow (slash command such as `/100x:autopilot`) | `<command-name>` in the prompt | the same cohort comparison plus E1 |
| Change event | a dated entry the maintainer adds with `100x retro mark "<change>" --target O1` | the target metric for the two ISO weeks before and after |

A cohort with fewer than 10 sessions is printed as indicative only. The attribution of a next reply to a subagent run is by adjacency and says so in the output.

## Did it work

A change worked when all three hold. `retro report` computes conditions 1 and 2; condition 3 is checked by running `bench/` and reading its comparison, and the report says "bench: not evaluated here".
1. Its target metric improved by at least 20% relative, in two consecutive weeks after the mark.
2. No guard metric (R1, E3, E1) worsened by more than 10% relative in the same weeks.
3. Where bench cases exist for the change, the new arm scored higher than the old arm over at least 3 runs per case.

Fewer than two weeks of data after a mark prints "too early". When the target improved but a guard metric has too little data to compare, the verdict is "inconclusive", never "worked". A change with only field evidence is reported as "associated with", never "caused".

## Planned changes and their measures

| Change | Target | Guard | Bench cases |
|---|---|---|---|
| Decision brief and recommendation contract | O1 up, O3 down | E1, E3 | decision brief written unprompted, with scenarios and a diagram |
| Follow-up ask ledger | O4 down | E1 | a three-ask follow-up whose last ask starts with "also" |
| Starter verification policy | R1 up | E1, E4 | edit, commit in a repo with no policy file |
| Retro report | none; it is the instrument | none | none |

## Not covered

- Whether the final product was right for its users. These are signals from one person's sessions, not a user study.
- Another person's sessions. Different users need their own baseline, so the baseline lives in `~/.config/100x/retro/`, not in this file.
- Antigravity. Its store keeps no per-call outcome, so no metric above can be computed from it.
