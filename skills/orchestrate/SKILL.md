---
name: orchestrate
description: >
  Split work across engineers or agents: turn an approved plan into a parallel task graph, run
  backend, frontend, mobile and QA agents in worktrees, lint and replay each report before
  merging. Main session only.
---

# Orchestrate

Parallel agents fail in three predictable ways: two of them edit the same shared file,
a consumer starts before the contract it builds on exists, and a subagent's "done,
tests pass" is merged on its word. Every one of those is visible before or after the
agent runs, so this skill puts a mechanical check at each point. The full model is
`${CLAUDE_PLUGIN_ROOT}/docs/OPERATING-MODEL.md`; this is the main session's procedure.

## Trigger

**Fire when:** a spec or plan is approved and the work needs ≥2 specialists, or has
≥2 tasks with no dependency between them; or a running orchestration needs to decide
what continues after an agent reports.

**Do not fire when:** one agent can do the whole job (dispatch it directly); the spec
is not approved yet (run `feature-planning` / requirements intake first); you are a
subagent — orchestration lives in the main session (OPERATING-MODEL §1).

## Procedure

```mermaid
flowchart TD
    S[approved spec with AC ids] --> P[draft plan.json]
    P --> ST[plan_dag stamp]
    ST --> L{plan_dag lint}
    L -- errors --> P
    L -- clean --> W[plan_dag waves]
    W --> D[per task: worktree + dispatch prompt]
    D --> R[collect final messages]
    R --> X[agent_report extract, lint --graph --cwd, replay --graph --yes]
    X -- rejected --> D
    X -- valid --> M[merge wave, integration verify]
    M --> N{plan_dag next}
    N -- ready tasks --> D
    N -- all done --> V[review: solution-architect, code-reviewer, security-reviewer]
    V --> DC{done check --yes}
    DC -- fail, round < 3 --> D
    DC -- all pass, needs you, or 3 rounds --> C[closing report]
    X -. questions .-> Q[agent_report summary -> one user message]
```

1. **Draft `plan.json`** in the §6 shape (`"schema": 1`, `"feature"` = the spec
   directory name) at `<root>/specs/<feature>/plan.json`, beside the spec, or ask the
   solution-architect agent to. Put every shared type, API
   schema and DB schema in a `"contract": true` task, and list it in each consumer's
   `"consumes"` and `"depends_on"`. Write each `verify` command so it runs without a
   shell (`sh -c '…'` when it needs `&&`, `|` or `$VAR`), and never a commit, push, tag
   or publish.
2. **Stamp, then lint:** `100x plan_dag stamp plan.json` records the approved spec's
   path, its sha256 and `"base"` (HEAD); it refuses a spec that fails `plan_feature audit`
   or is not `ready`. Then `100x plan_dag lint plan.json` (`--spec` defaults to the stamped
   spec; a path, the git root, the records root or the bare feature name all resolve, §8).
   Lint re-audits the spec and fails when its hash changed since the stamp: re-plan or
   re-approve, then stamp again. It counts only ACs the spec *defines*
   (`AC-<n>: <outcome> (R<k>, S<k>)` in §2b), a spec that defines none fails, and a task
   claiming an undefined AC is an error. An unknown field, an unknown `tier`, a `{a,b}`
   glob or a verify command that needs a shell is an error too. Nothing starts on a red plan.
3. **Waves:** `100x plan_dag waves plan.json`. Every task in a wave runs at once.
4. **Per task, one worktree:**
   `git worktree add ../wt-<task-id> -b wt/<feature>-<task-id>`. Lint diffs against
   plan.json's `"base"`, else the worktree's fork point, so committed work is seen; pass
   `--base <start>` only when the task started from another commit.
5. **Dispatch** each task to its `owner` agent with the template below, all tasks of a
   wave in one message so they run concurrently.
6. **Collect and check** each final message:
   `100x agent_report extract msg.md -o <root>/specs/<feature>/reports/T1.json`, then
   `100x agent_report lint T1.json --graph plan.json --cwd ../wt-T1`
   (git's real changed files, not the report's list; the agent must be T1's owner), then
   `100x agent_report replay T1.json --graph plan.json --cwd ../wt-T1 --yes`. Replay runs
   only T1's declared `verify` commands, as argv; a `sh -c` script is printed before it
   runs. Run it once without `--yes` to read the list first.
   A lint `warning:` for missing behaviour or screen evidence sends the task back to its
   owner once, before merge; a second miss goes in the closing report's Needs you.
7. **Merge** the wave's branches, then run the project's full verify commands on the
   merged result (`100x verified` records the receipt). When shipping layer PRs, merge clean
   layer PRs sequentially in dependency order; never duplicate layer PRs into a divergent mega-PR.
8. **Continue:** `100x plan_dag next plan.json --done T0,T1 --blocked T2` lists what
   can start. A `needs-decision` task is `--blocked`; only its dependents wait.
9. **Questions:** `100x agent_report summary *.json` merges every open question into
   one batch of at most five, blocking first. Send that as a single user message.
10. **Review** the merged diff with solution-architect, code-reviewer and
    security-reviewer (Round 1 full review; Round 2+ delta re-review of the fix commits
    against prior findings only). Each reports under its own `task_id` (`R-T1`) with its
    `findings`; `agent_report lint R-T1.json` checks it without `--graph`, and
    `agent_report summary` merges findings, blocking first. Blocking findings return to step 5.
11. **Done loop:** first `100x done check` without `--yes`: it names every layer it
    merged (built-in `clean` + `pushed`, then each `.100x-done.json` from the root down to
    the checkout, a nearer one adding to or overriding the farther), the layer each item
    came from, and lists each `cmd` as `not run`. Show the user those paths and commands.
    Run `--yes` only when the user wrote every layer; one that came with a cloned or
    third-party repo needs their OK first, as does any new or changed command. Each failing
    item is a fix task for its owning agent (step 5), then check again, at most 3 rounds.
    An item that needs an action the user has not authorised (push, opening a PR, merge)
    is never done by the loop: it goes to the closing report's "Needs you". Screen evidence
    reaches the PR body through `100x pr_images plan --report` (`pr-description`, Screenshots),
    whose upload is such an action. Stop only on that, a class C question, or round 3. The
    final table goes in the closing report's "Done" (`docs/WRITING.md`, "Closing report").

### Dispatch prompt template

```text
You are the {owner} agent on task {task_id} of feature "{feature}".
Follow ${CLAUDE_PLUGIN_ROOT}/docs/OPERATING-MODEL.md (§2 protocol, §3 report, §4 decisions).

Goal: {title} — {one-paragraph goal from the spec}
Worktree: {worktree_path} (work and run commands only here)
Owned files (edit nothing else): {files}
Consumes (read-only contracts, already merged): {consumes or "none"}
Acceptance criteria: {acceptance ids, each with its text from the spec}
Verify commands (run each; record cmd exactly as written here + exit code + output tail): {verify}

Stop with status needs-decision on any class C question or blocking plan issue; one-way
doors (schema, public API, new dependency, data deletion, auth boundary) are questions,
never decisions. Do not commit outside your worktree or push.
End your final message with the §3 report ("schema": 1) as the LAST fenced json block.
```

## Rules

1. No task starts until the plan is stamped against an audited, `ready` spec and lints
   clean against it.
   *Enforced by:* `100x plan_dag stamp plan.json`, then `100x plan_dag lint plan.json`

2. Tasks with no dependency path between them own disjoint files; a shared file goes in
   a contract task both depend on.
   *Enforced by:* `100x plan_dag lint plan.json`

3. A consumer depends on the contract it consumes and never edits the contract's files.
   *Enforced by:* `100x plan_dag lint plan.json`

4. A report is accepted only if it lints, including git's changed files against the
   task's owned files and every declared verify command at exit 0 for `done`.
   *Enforced by:* `100x agent_report lint T1.json --graph plan.json --cwd ../wt-T1`

5. The task's declared verify commands must replay with the claimed exit codes before
   its branch merges.
   *Enforced by:* `100x agent_report replay T1.json --graph plan.json --cwd ../wt-T1 --yes`

6. Run every task of a wave concurrently; serialise only along `depends_on` edges.
   *Enforced by:* `100x plan_dag waves plan.json` (review: dispatch matches the waves)

7. A blocked task pauses its dependents only, and the user gets one batched message.
   *Enforced by:* `100x plan_dag next` and `100x agent_report summary`

8. Each running task gets its own git worktree; only the main session merges. Merge clean
   layer PRs sequentially in dependency order; never duplicate them into a divergent mega-PR.
   *Enforced by:* review

9. The work ends on the done checklist, not on agents' word: every layer's commands are
   shown before the first `--yes`, at most 3 fix rounds (Round 2+ delta re-review only), and a
   push, PR or merge the user has not authorised goes to "Needs you", never the loop. `done`
   refuses a known commit, push, tag or publish command in any layer, not every way a script
   can ship.
   *Enforced by:* `100x done check` (review: commands shown first, table in the closing report)

## Verify

```bash
# the plan (stamp and lint each re-run the spec audit, ~0.1s)
100x plan_dag stamp plan.json
100x plan_dag lint plan.json
100x plan_dag waves plan.json

# each report, from its own worktree (lint ~0.1s; replay = the task's own verify time)
100x agent_report extract msg-T1.md -o T1.json
100x agent_report lint T1.json --graph plan.json --cwd ../wt-T1
100x agent_report replay T1.json --graph plan.json --cwd ../wt-T1 --yes

# what continues, and the one question batch
100x plan_dag next plan.json --done T0 --blocked T1
100x agent_report summary T1.json T2.json

# the finish line: read the checklist's commands first, then run them each fix round
100x done check
100x done check --yes

# worked example shipped with the plugin, stamped against the spec beside it
100x plan_dag lint "$(100x root)/examples/orchestration/plan.json"
```

## Failure modes

This skill rejects:

- **Two parallel tasks editing a shared types file.** T1 owns
  `backend/src/tagging/*.module.ts`, T2 adds `backend/src/tagging/tagging.module.ts`:
  `plan_dag lint` reports "T1 and T2 can run in parallel but both own files".
- **Starting before the contract lands.** T2 consumes T0 but lists no dependency, so it
  would build against a DTO that does not exist yet: "consumes T0 but does not depend
  on it".
- **A consumer quietly editing the contract.** "consumer owns contract T0's files".
- **An acceptance criterion nobody owns.** "AC-4 in spec.md is covered by no task".
- **A task claiming a criterion the spec never wrote.** "AC-12 is claimed by T2 but
  spec.md does not define it".
- **A plan cut from a spec edited afterwards.** "spec … changed since the plan was
  stamped … re-plan or re-approve".
- **A spec with no defined criteria.** "--spec spec.md defines no acceptance criteria".
- **Trusting a report without replay.** An agent claims `exit_code: 0` for a test that
  fails: `agent_report replay` prints "MISMATCH … claimed exit 0, actual 1" and the
  real output tail.
- **Evidence the plan never asked for.** A report proves `done` with `echo ok`: replay
  lists it "not replayed (undeclared)" and exits 3, and lint fails `done` because the
  declared `verify` command is not in the evidence with exit 0.
- **Work the report describes but git does not show**, or a file git shows changed
  outside the task's `files`: `lint --graph --cwd` errors on each, whatever `changes`
  says.
- **Done without proof, or done with an open blocker**, a one-way decision taken alone,
  a class C assumption, or a change outside the task's files: each is a numbered
  `agent_report lint` error.
- **Serialising work that could run in parallel.** Dispatching T1, waiting, then T2,
  when `waves` puts both in wave 2, doubles wall time for nothing.
- **Drip-feeding questions.** Five agents each interrupting the user; `summary` merges
  and deduplicates them into one batch of at most five.

**Honest limitations:**
- File-overlap detection is conservative: `*foo*` and `*bar*` in one directory are
  reported as colliding. It can over-report, never under-report; split the globs.
- `replay` checks exit codes, not that a command is meaningful: a plan that declares
  `true` as a verify command replays fine. The plan's `verify` list is what makes
  evidence worth replaying, so review it before dispatch.
- Without `--base`, a plan `"base"` or a linked worktree, lint diffs against `HEAD`
  (uncommitted work only), and a claimed change it cannot see asks "did the agent commit?".
- Nothing stops an orchestrator from skipping this skill; the gates bind only when run.

## Scale

`small-team (2-10)` and up, or `solo` once a feature needs ≥2 agents at once. A single
task with one agent gains nothing from a plan file — dispatch it directly.

## Sources
- Roles, report contract, decision and question policy, orchestration rules:
  `docs/OPERATING-MODEL.md` §1–§7.
- Two-way / one-way door classification: Amazon 2015 shareholder letter, as cited in
  `docs/OPERATING-MODEL.md` §4.
- Task-graph lint, report replay, question batching and the done checklist as
  implemented in `scripts/plan_dag.py`, `scripts/agent_report.py` and `scripts/done.py`:
  `SOURCE: original`.
