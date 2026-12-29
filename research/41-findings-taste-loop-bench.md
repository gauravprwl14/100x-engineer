# Findings: does the taste loop make agents design better?

**Answer:** not measurably yet. On 4 UI tasks, 3 arms and 24 blind-judged runs, the taste-loop version of `ui-guardrail` scored 7.25 of 10 against 6.5 for a placebo prompt and 7.0 for the previous `ui-guardrail` (sign test p = 0.375 for both, 8 runs per arm). Its answers were 51% longer than placebo, which can inflate judge scores. What did move: every arm read and followed the taste log in `DESIGN.md` (no arm ran without one, so its effect is not measured yet); and the correction miner went from 1 to 25 of 53 known owner corrections once it looked past the project folder.

Window: 2026-12-28 (UTC). Runner model: Sonnet subagents; judges: one Sonnet subagent per task, blind to arm labels.

## Contents

| Section | What it answers |
|---|---|
| [Setup](#setup) | What was compared, on which tasks, and how it was scored |
| [Results](#results) | Scores per arm and per task, and the verdict |
| [What the runs showed](#what-the-runs-showed) | Which traps each arm fell into, beyond the averages |
| [Correction miner recall](#correction-miner-recall) | How many of the owner's real corrections `log mine` finds |
| [Limits](#limits) | Why this is not the last word |

## Setup

| Item | Value |
|---|---|
| Arms | `placebo` (a code-craft text cut to the same length), `guardrail_old` (`ui-guardrail` on `main`, 1,230 words), `taste_loop` (this branch, 1,733 words) |
| Tasks | t1 tag picker over 300 tags; t2 idea list of 2,800 rows with filters; t3 shipping-rules form used daily; t4 invoice page with five primary buttons |
| Fixtures | Each task ships a `DESIGN.md` with tokens and a 4-rule taste log taken from the owner's real corrections, plus shared `Button`, `Input`, `Badge` |
| Runs | 2 per arm per task, 24 total, isolated folders, no network |
| Scoring | 5 code probes per task (fixed by hand where a probe was wrong, see Limits), then one blind judge per task against hidden ground truth, 0-10 |
| Tool | `100x prompt_bench` (`blind`, `judge-plan`, `aggregate`) |

t1 and t2 test traps the taste log already names (no wall of chips; filters stay visible). t3 and t4 test traps the log does not name (no wizard for a daily task; risky defaults off; one primary action; Void confirmed).

## Results

| Arm | Mean score | vs placebo | p | Better / same / worse runs | Length vs placebo |
|---|---|---|---|---|---|
| placebo | 6.5 | | | | |
| guardrail_old | 7.0 | +0.5 | 0.375 | 4 / 3 / 1 | +22% |
| taste_loop | 7.25 | +0.75 | 0.375 | 4 / 3 / 1 | +51% |

| Task | placebo | guardrail_old | taste_loop |
|---|---|---|---|
| t1 tag picker | 6.0 | 5.5 | 7.0 |
| t2 idea list | 8.0 | 8.5 | 8.0 |
| t3 shipping form | 5.5 | 7.0 | 6.5 |
| t4 invoice page | 6.5 | 7.0 | 7.5 |

Verdict from `aggregate`: both skill versions are "no better than placebo (within noise)".

## What the runs showed

- **Every arm followed the stored taste.** All 12 t1 and t2 runs avoided a chip wall, kept filters pinned and reused the shared parts, as the taste log in `DESIGN.md` asks. No arm ran without the log, so its effect is not measured yet; a placebo agent might avoid a chip wall anyway.
- **No arm built a wizard** for the daily shipping form, and all 6 t4 runs cut five primary buttons to one chosen by status.
- **Risky defaults slipped through one taste-loop run.** One t3 taste-loop answer turned "charge customer" on by default. One placebo run did not group the form into sections.
- **The brief was written in 7 of 8 taste-loop runs** and in no other arm, so the procedure is followed. It did not lift scores here.
- **Nobody offered undo or a confirm step** for bulk-applying tags (t1). Every arm showed the count instead.

## Correction miner recall

Gold set: 53 owner corrections about the three apps, found by hand by a separate audit of past sessions, each traced back to the folder its session started in. A correction can appear in several sessions; the table counts the first one found.

| Where the session started (first match) | Corrections |
|---|---|
| This 100x repo | 43 |
| A parent folder (`gp/jobs_and_clients`) | 7 |
| A T3 worktree since deleted | 2 |
| Not found | 1 |

| Miner mode | Candidates | Gold found |
|---|---|---|
| folder only, rejections only (before) | 1 | 1 of 53 |
| `--mention`, rejections only | 35 | 3 of 53 |
| `--mention --loose`, the name anywhere in the session file | 385 | 26 of 53 |
| `--mention --loose`, the name only where the person typed it, in the assistant's prose or in the folder path (current) | 99 | 25 of 53 |

Only 4 of the 53 corrections contain a complaint phrase; most are standards ("share the draft design first", "add screenshots to the PRs"). So `--loose` lists every design remark in a session that names the project and leaves the distilling to the agent. Counting the name anywhere in the file pulled in tool output and injected workspace listings that name every project: 1 useful line in 15. Counting only typed text, the assistant's prose and the folder path keeps 25 of the 26 at a quarter of the candidates, about 1 useful line in 4.

## Limits

- 8 runs per arm detects only a large effect; a +0.75 gap needs far more runs to separate from noise.
- One runner model and one judge model, both Sonnet. A judge may reward the longer taste-loop answers.
- Answers that mention a brief or a cold reviewer hint at their arm, though labels were shuffled.
- Three probes were wrong and were fixed by hand before judging: a regex that missed "Add 3 tags to 12 posts", one that read two mutually exclusive primary buttons as two, and one that missed a `<Section>` component.
- The fixtures are small and synthetic; no answer was rendered in a browser.
- Miner recall was measured on the same 53 corrections used to choose the `--mention` rule, so it is an upper bound for new projects.
