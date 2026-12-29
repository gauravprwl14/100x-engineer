---
name: autopilot
description: >
  Autopilot, run this autonomously: the session becomes an executive manager that sizes the
  goal, delegates to the right agents, reviews and QA-checks their work and PRs, decides by
  logged rules, and stops only for what needs you. Only when the user asks.
disable-model-invocation: true
argument-hint: "\"<goal>\" [--allow push,pr[,merge,deploy]]"
---

# Autopilot

The user gives a goal, often in a few plain words, and wants it delivered without saying "go
ahead with your recommendation" at every step. Autopilot makes the main session the manager of
a small team: it works out what the goal needs, picks the cheapest team that can deliver it,
writes each member a brief, checks their work instead of trusting it, and decides everything
that is safe to decide. It stops for the user only when a rule says the call is theirs.

It is a manager, not a solo worker: it delegates work that benefits from focus or parallelism,
and does small work itself when an agent would cost more than it saves. The manager is always
the main session: it alone holds the conversation that questions must reach, and the agent
spawn depth may be one (OPERATING-MODEL §1).

Every decision goes into a log against a rule id from `scripts/data/autopilot_rules.json`
(`100x autopilot rules` prints them). `100x autopilot stats` shows which rules fire and which
ones the user later overrides, so the rules improve from data instead of from memory.

## Trigger

**Fire when:** the user types `/100x:autopilot <goal>`, or says "autopilot", "run this
autonomously", "take it end to end and only come back for what needs me".

**Never when:** the user did not ask. This skill loads nothing into a session until invoked.

## Procedure

```mermaid
flowchart TD
    G["goal + --allow"] --> S["100x autopilot start"]
    S --> Z{"size: AP-TIER-S/M/L"}
    Z -- S --> DO["do it yourself"]
    Z -- M/L --> I["intake: restate the goal;<br/>requirements-analyst at L if vague"]
    I --> Q{"questions"}
    Q -- "AP-ASK-C, AP-DEC-1W, AP-ASK-AMBIG" --> ASK["one batch to the user;<br/>keep building what does not depend on it"]
    Q -- "AP-ASK-DEFAULT, AP-ASK-ASSUME, AP-DEC-2W" --> LOG["take the default, log it"]
    LOG --> D["delegate: one brief per agent"]
    ASK --> D
    D --> R["reports: lint, re-run checks,<br/>questions and follow_ups"]
    R -- "need:*" --> D
    R --> V["verify: AP-REVIEW, AP-QA (M/L), AP-DONE"]
    DO --> V
    V -- "blocking, round < 2" --> D
    V --> P["PR if allowed, then review the PR"]
    P --> C["100x autopilot audit, then the<br/>closing report from 100x autopilot show"]
```

1. **Start the run.** `100x autopilot start "<goal>" [--allow push,pr]` prints a run id; keep
   it and pass `--run <id>` to every `log`, `override` and `finish`, so parallel worktrees and
   other threads never write into this run. By default only `push` and `pr` can be
   pre-approved; a solo repo may commit `.100x-autopilot.json` (read from `HEAD` only;
   untracked or modified copies are refused) to opt in to `merge` and `deploy` and set
   `review_mode`, `auto_fix_minor`, `max_review_rounds`, `delta_rereview_after_round`,
   `deploy_cmd` and `health_url`. Omitting `--allow` adopts the committed policy's `allow`
   list; `send`, `delete` and `agent-config` are never pre-approved (AP-SHIP). The active run
   persists across turns and `/compact` via `SessionStart` until `100x autopilot finish`.
2. **Read the project before deciding.** Its `AGENTS.md`/`CLAUDE.md`, the closest existing
   analog of what is asked, `100x decide trace <path>` and `100x learn relevant <path>` for
   the paths in play. A project fact beats a default (OPERATING-MODEL §4 basis order). When
   the change reaches users through a deploy, run `100x autopilot flag --run <id> deploy` and
   read the `release-rollout` skill before planning how it ships.
3. **Size it, then pick the team.** Log the size as an AP-TIER-* decision; that decision is
   the run's size. The tier row decides who is staffed, and AP-BUDGET caps it:

   | size | team | reviewers |
   |---|---|---|
   | AP-TIER-S | you | none; you re-run the checks and show live evidence |
   | AP-TIER-M | one engineer agent | code-reviewer; qa-engineer if users see it (3 agents at most) |
   | AP-TIER-L | `orchestrate` skill: plan (`100x plan_feature new`, then `audit`; `100x plan_dag lint`), contract first, parallel worktrees | solution-architect on the plan; code-reviewer, plus security-reviewer and qa-engineer when AP-REVIEW and AP-QA say so; orchestrate's limits |

   At S and M, restate the goal yourself in one line with its done criteria. A vague goal at L
   goes to requirements-analyst first: restated goal, done criteria, at most five questions.
   Record each condition the table turns on, so the audit knows which steps apply:
   `100x autopilot flag --run <id> <name>` with `users-see`, `security-surface` or `vague-goal`.
4. **Questions.** Classify each by the rules, log it, then act:
   AP-ASK-C (money, compliance, residency, retention) and AP-DEC-1W stop that branch;
   AP-ASK-ASSUME (SLO numbers, device targets) takes the recommendation marked ASSUMED and
   lists it under Needs you; AP-ASK-AMBIG builds only the shared part;
   AP-ASK-DEFAULT takes the default and keeps going. Blocking questions go to the user in one
   batch of at most five, each with options and a recommendation; per option, one line per
   affected role: what they see, what they will believe it means, and any state where the two
   differ (a value from a fallback that looks saved). Never stall the whole run on
   one question when other work does not depend on it, and never guess a C item.
5. **Delegate with a brief** (under 40 lines): the goal and done criteria, owned files,
   decisions already made with their rule ids, the verify commands, the budget, and the report
   contract (OPERATING-MODEL §3). Pass each decision as its choice and the premise it rests on
   ("so nothing changes on deploy", "no caller needs X"): the choice is settled, the premise is
   re-checked against the base branch, and a false one goes in `questions` with its evidence; an
   approval settles a choice, never a fact. Tell the agent: a decision it needs goes in `questions`
   (with `status: needs-decision` when it blocks), and a role it needs goes in `follow_ups` as
   `need:review`, `need:qa`, `need:security` or `need:role <what kind of expert>`.
   Run `100x brief_check <brief>` on each brief (`--review` for a reviewer's brief) and fix
   what it flags: a closed question with no premise, or a reviewer told what to find.
   Independent tasks start together; dependent ones wait.
6. **Read reports as claims.** `100x agent_report lint` on each report. At L, `100x
   agent_report replay <report> --graph plan.json --cwd <wt> --yes`; at M there is no plan, so
   re-run the brief's verify commands yourself with `100x verified -- <cmd>`. Answer each
   question by the rules, record each answer and each AP-DEC-1W decision with
   `100x decide new`, and act on every `need:` entry (AP-NEED): dispatch the role within
   the tier's budget, or log why not. No agent
   fits the work: run a general-purpose agent with a written role brief and log
   `--kind missing-role --role <name>` (AP-ROLE-MISSING).
7. **Verify, fix, re-verify.** At M and L, AP-REVIEW and AP-QA decide who reviews. The
   reviewer is never the agent that wrote the code. Fix every blocking finding, and fix minor
   findings too when the committed policy sets `auto_fix_minor: true`. After Round 1's full
   review, Round 2+ runs a **delta re-review** over only the fix commits against prior
   findings (`delta_rereview_after_round`), capped at `max_review_rounds` (default 2 in
   AP-BUDGET); report anything still open.
8. **Ship as far as allowed.** If `push` and `pr` are allowed: write the PR with
   `pr-description`, open it, and at M and L run full `100x:pr-review` (plus code-reviewer and
   security-reviewer per AP-REVIEW) before merge. A PR raised by another thread or session gets
   the same review and QA before the manager calls it done. Merge only when `merge` is allowed
   by a committed `.100x-autopilot.json` and review + checks are green; if `deploy` is also
   allowed, run the policy's `deploy_cmd` and verify `health_url` (or live evidence) after
   merge. Without a committed policy, never merge or deploy.
9. **Close.** Run `100x autopilot audit --run <id>` first. Do each `skipped` step now, or
   record why it was skipped on purpose with
   `100x autopilot skip --run <id> --step <step> --why <reason>`; each `unknown` step needs
   its flag or a skip. Build the closing report from
   `100x autopilot show --run <id>`, which lists open steps under Needs you: Done (with proof),
   Decided for you (each logged decision with its undo), Needs you (blocking first, at most
   three), Next. Then run `100x autopilot finish --run <id> [--note "..."]` to close the run so
   future turns and `/compact` stop injecting it. When the user reverses a decision, record it
   with `100x autopilot override --run <id> D<n> --to "<their choice>"`.

## Rules

1. Every decision, ask, stop, dispatch and missing role is logged against a rule id.
   *Enforced by:* `100x autopilot log` refuses an unknown rule id
2. Without a committed `HEAD:.100x-autopilot.json`, only `push` and `pr` may be pre-approved;
   a committed policy may add `merge` and `deploy`, while `send`, `delete` and `agent-config`
   are never pre-approved. The permission system and commit gate block unauthorised actions.
   *Enforced by:* `100x autopilot start` validates `--allow` against `HEAD:.100x-autopilot.json` and refuses uncommitted or modified policy files
3. A one-way door is a question, never a decision.
   *Enforced by:* `100x agent_report lint` rejects a decision with `door: one-way`
4. Done means every check re-run by the manager, not reported by an agent: replay at L,
   `100x verified -- <cmd>` at M and S.
   *Enforced by:* `100x agent_report replay <report> --graph plan.json --cwd <wt> --yes`
5. Size before staffing: S-tier work uses no agents; no agent is started for a check the
   manager can run in a few tool calls.
   *Enforced by:* convention
6. The reviewer of a change is never its writer.
   *Enforced by:* convention
7. Budget per tier (AP-BUDGET): S no agents; M at most 3 agents and 2 fix rounds; L
   orchestrate's limits. Reviewers read the diff, not the repo.
   *Enforced by:* convention
8. Done needs an audit with no skipped step: every step the size requires ran, or was
   skipped with a recorded reason (AP-DONE).
   *Enforced by:* `100x autopilot audit --run <id>` exits 1 while a step is skipped
9. An active autopilot run persists across turns and `/compact` until explicitly closed.
   *Enforced by:* `hooks/session_start.py` injects active runs from `100x autopilot active` until `100x autopilot finish --run <id>`

## Evolving the rules

`100x autopilot stats` lists, per rule, how often it fired and how often the user overrode it,
and flags `review: AP-…` (overridden in 30% or more of at least 5 fires) and `propose agent:
<role>` (a role missing in 3 or more runs). A flagged rule is changed by a PR to
`scripts/data/autopilot_rules.json` that cites those numbers; a proposed agent is a new file in
`agents/`, which the user approves like any agent config change.

## Verify

```bash
100x autopilot rules
100x autopilot active
100x autopilot show --last
100x autopilot stats
100x autopilot audit --run <id>
100x autopilot finish --run <id>
bash tests/test_autopilot.sh
bash tests/test_autopilot_audit.sh
```

## Failure modes

- **Manager does the work itself on M/L goals.** The context fills with file dumps and the
  run slows; delegate per the size table and keep only conclusions.
- **Agent swarm on an S goal.** Agents, reviewers included, for a one-file change burn tokens
  and time for no quality gain; AP-TIER-S has no agents.
- **Stalling on a default-able question.** Asking about a name or a test layout halts the run;
  AP-ASK-DEFAULT takes the default and logs the undo.
- **Defaulting a C item or a one-way door.** Money, compliance, schema or a public API chosen
  silently is the costly mistake; those stop and ask. Only SLO numbers and device targets
  proceed as ASSUMED (AP-ASK-ASSUME), and the closing report puts each one in front of you.
- **Trusting a "done".** A report is a claim until replay and live evidence agree.
- **Unlogged decisions.** A choice not in the log cannot be undone from the closing report or
  counted by `stats`, so the rules never improve.
- **Skipping a required step quietly.** A step left out (no `decide trace`, no report lint)
  surfaces only when a fresh reviewer catches what it would have caught; the audit lists it
  under Needs you instead.

## Scale

Any tier. S-tier goals finish in the main session with no agents; the full team is for
goals with two or more layers or independent tasks.

## Sources

- Decision and question policy, report contract, orchestration: `docs/OPERATING-MODEL.md`
  §3–§6; two-way / one-way doors from Amazon's 2015 shareholder letter, as cited there.
- Manager pattern, size table, rule log and override statistics: `SOURCE: original`.
- Required steps per size, their evidence, and the brief check: `SOURCE: original`.
- Repo-scoped `.100x-autopilot.json` policy trust boundary (committed `HEAD` only, mirroring
  `hooks/receipts.py`) and cross-compaction active run persistence: `SOURCE: original`.
