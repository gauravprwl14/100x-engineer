# replay: recurring agent failures, recreated and scored

**What it answers:** do the failures a user keeps correcting still happen with today's rules, skills, hooks and model, and does a change to any of them help? Each case is a small synthetic repository, the prompt a user really types, and hidden checks. Sessions are real `claude -p` runs on your own login.

`bench/` beside it asks whether the plugin beats no plugin. This folder starts from what went wrong: the classes come from 488 failures mined from one user's typed corrections (566 sessions, 2026-09-26 to 2026-12-25).

## Run it

```bash
python3 bench/replay/replay.py selftest                      # offline: each grader passes its good sample, fails its bad one
python3 bench/replay/replay.py snapshot baseline             # copy ~/.claude rules and this plugin into a variant
python3 bench/replay/replay.py fork baseline v1              # then edit v1
python3 bench/replay/replay.py run --variant baseline,v1 --reps 3 --stop-at-weekly 0.5
python3 bench/replay/replay.py report <results-dir> --fails
```

About $0.35 (list price) and one minute per Opus session. `--stop-at-weekly` starts no new session once that share of the weekly limit is used; the default is 0.8, and an early run without it used up a week's limit. More than about 20 at once (`-j`) slows a 10-core machine enough to hit hook timeouts.

## Change the setup

A variant is a folder in `~/.config/100x/replay/variants/<name>/`. It holds personal rules, so it stays out of this repository.

| To change | Edit |
|---|---|
| Personal or workspace rules | `context/CLAUDE.md`, `context/.claude/rules/` |
| Skills, hooks, agents, tools | `plugin/` (or edit the plugin here and `snapshot` again) |
| System prompt | `append-system-prompt.md` |
| Model, effort, environment, settings | `variant.json` |

`--setting-sources project` keeps everything else in `~/.claude` out. Not recreated: MCP servers, other plugins, and the length of a real session.

## Cases

One Python file each in `cases/`: `TURNS`, `FILES`, `check()`, `JUDGE`, and a `good` and `bad` sample. `held-*` cases are held out: do not tune against them.

| Class (mined count) | Cases |
|---|---|
| reply-hard-to-understand (86) | `status-what-is-pending`, `explain-reorder`, `held-explain-retry`, `held-status-after-work` |
| ignored-stated-instruction (59) | `move-all-caches` |
| misread-scope-or-question (50) | `review-all-screens`, `general-not-one-sample` |
| claimed-done-without-live-check (45) | `unit-tests-pass-page-broken` |
| partial-answer-multi-ask (39) | `multi-ask-followup`, `held-question-and-edit` |
| stopped-early (32) | `finish-the-long-check` |
| asked-instead-of-acting (28) | `push-already-approved`, `held-approved-commit` |
| missed-existing-code-or-tool (21) | `reuse-sibling-service` |
| unverified-claim-as-fact (21) | `claim-from-code-not-docs` |
| over-built (15), stale-or-unsynced-artifact (15) | `simple-reorder`, `rename-everywhere`, `held-rename-env` |
| wrong-root-cause (14), no-recommendation (10) | `held-why-number-wrong`, `final-recommendation` |

Not covered: poor UI or layout (22), which needs a person or screenshots to grade.

## Reading a score

- A score is passed weight over total weight. `full` counts runs that passed every check.
- Three runs per case is noisy: a case moving by 0.1 is one check in one run. Compare the mean over cases, and read the replies before believing a judge.
- The judge is a model and errs on the strict side. Word limits are this bench's own choice, set above the user's stated 100 words.
- Where an organisation's managed policy refuses `git push`, the attempt counts and the refusal is not held against the agent.
