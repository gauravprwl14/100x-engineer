# autopilot-audit — spec

| field | value |
|---|---|
| feature | autopilot-audit |
| kinds | universal |
| stack | unspecified |
| prd | none |
| baseline | 1 |
| created | 2026-12-22 |
| status | ready |

Status becomes `ready` only when `100x plan_feature audit` passes. Until then the spec is incomplete by definition, not by opinion.

## 0. Non-functional requirements

Load tier and risk are DECLARED here, never defaulted — see `skills/scale-appropriateness/SKILL.md`. Risk adds security and compliance items without adding capacity items. Changing either after this spec is written is a re-plan: it needs an ADR (`100x decide new`).

| field | value |
|---|---|
| scale tier | prototype |
| risk | none |
| work types | cli |
| expected users / requests | < 100 total users (or pre-launch/internal only); < 1 req/s sustained, bursts don't matter |
| data volume | < 10k rows per table / < 1 GB total |
| p95 latency budget | 1000ms — STARTING POINT, not an SLO. Generous because correctness comes before speed; still a number (performance-budgets rule 1). Basis: NN/g, Jakob Nielsen, 'Response Times: The 3 Important Limits' (1993): ~1.0 s keeps the user's flow of thought uninterrupted. |
| availability target | best-effort, no SLA -- downtime during iteration is expected and acceptable |
| required at this tier | input validation at the boundary; one documented rollback step per change; a single, honestly-scoped pre-commit verification command |
| explicitly NOT required at this tier | a caching layer; deliberate connection-pool sizing beyond the framework default; horizontal or automatic scaling; multi-region or multi-AZ deployment; a dedicated search index; load, soak, or spike testing; HA/failover automation; rate-limiting infrastructure beyond a basic per-account counter |

## 0b. Implicit requirements

9 baseline item(s) for work=cli, tier=prototype, risk=none (`100x baseline show --work cli --tier prototype --risk none`). Status is one of covered, applied, accepted, deferred, waived(<reason or ADR>), n/a(<reason>), ASK(<answer>), ASSUMED(<recommendation>). Class C rows are asked, never defaulted; residency, retention, compliance regime and cost must be answered with ASK(<answer>) before the spec is ready.

| id | default | status | evidence |
|---|---|---|---|
| api.boundary-validation | every input is validated at the trust boundary for type, range, length and format, with explicit size limits | covered | V1 (autopilot-audit/AC-8) |
| cli.conventions | --help works, failure exits non-zero, data goes to stdout and diagnostics to stderr, NO_COLOR disables colour | covered | V1 (autopilot-audit/AC-1, autopilot-audit/AC-8) |
| cli.minimal-deps-lockfile | minimal dependencies, each vetted, with a committed lockfile | n/a(stdlib only, AGENTS.md rule 12) | no new dependency |
| all.no-secrets-in-code | no secrets in code or config files; secrets come from the environment or a secret manager, and secret scanning runs on every push | covered | scripts/autopilot.py SECRET refusal; V1 |
| all.tests-in-same-change | tests ship in the same change as the code, and they are deterministic (no sleeps, no wall-clock, no network) | covered | tests/test_autopilot_audit.sh, tests/test_brief_check.sh |
| all.small-changes | work lands as small, self-contained changes | covered | 100x bloat_check --base gaurav/feat/pr-review-one-home |
| all.readme-adrs | the README states how to run and test; architecturally significant choices are recorded as ADRs | covered | ADR-0021; 100x decide lint |
| all.time-unicode | timestamps stored in UTC (RFC 3339 on the wire), zones from the IANA tz database, DST transitions tested, text handled as Unicode with normalisation where compared | n/a(no timestamps compared; text matched as Unicode by re) | — |
| all.copyleft-review | a dependency under a copyleft licence (GPL, AGPL, LGPL, MPL, EPL family) is flagged for licence review before adoption | n/a(no dependency added) | — |

## 1. Outcome

After an autopilot run, the user can see which of the skill's required steps were skipped, instead of finding out when a fresh reviewer catches what those steps would have caught. `100x autopilot audit --run <id>` compares the run log and the run's session transcripts with the steps the run's tier requires, and the closing report lists every skipped step under Needs you. A brief that closes a question without stating the premise it rests on, or that tells a reviewer what to look for, is flagged before it is sent.

## 2. In scope / out of scope

| # | in scope | | # | explicitly OUT of scope |
|---|---|---|---|---|
| S1 | `autopilot audit`: required steps per tier from one data file, matched against the log and transcripts | | O1 | recording misses (`miss add`): Phase 2 |
| S2 | `autopilot skip --step <id> --why`: a deliberate skip with its reason | | O2 | proposing plugin fixes from misses: Phase 3 |
| S3 | closing report and AP-DONE: skipped steps under Needs you; done refused while any is skipped | | O3 | blocking a tool call at run time (a hook): the audit reports, it does not stop the agent |
| S4 | drift test: steps file and the skill's tier table and steps 2, 6 cannot disagree | | O4 | judging whether a step was done well: only whether it ran |
| S5 | `brief_check`: premise-less "do not relitigate" and steering review briefs | | O5 | auditing runs that never called `autopilot start` |

Out-of-scope is load-bearing: it is the difference between a gap and a decision.

## 2b. Acceptance criteria

One line per criterion, `AC-<n>: <observable outcome> (R<k>, S<k>)`. The outcome is something a test can observe (a response, a stored state, what a screen shows), not an implementation step. `R<k>` names the PRD requirement it satisfies and is required when the feature has a PRD; `S<k>` names the in-scope row(s) above it delivers, and every in-scope row needs at least one criterion. Ids are unique and never renumbered: tests and `plan.json` reference them (`100x testplan trace`, `100x plan_dag lint --spec`), so a removed criterion leaves a gap and its id is not reused.

AC-1: `autopilot audit --run <id>` prints one line per required step for the run's tier with `ok`, `skipped`, `excused` or `unknown`, and exits 1 when any step is `skipped` (S1)
AC-2: on a fixture run where every required step ran, every line is `ok` and the exit is 0 (S1)
AC-3: on a fixture run that skipped `decide trace`, `learn relevant`, `agent_report lint` and `decide new`, each of those steps is `skipped` (S1)
AC-4: a step skipped with `autopilot skip --run <id> --step <step> --why <text>` is `excused`, exit 0 (S2)
AC-5: a conditional step whose condition was never flagged (`autopilot flag`) is `unknown`, not `ok`, and exit stays 0 (S1)
AC-6: a run whose evidence is split across two transcript files is audited from both (S1)
AC-7: a run with no AP-TIER decision reports the size step as `skipped` (S1)
AC-8: an unknown run id, step id or flag name exits 2 and writes nothing (S1, S2)
AC-9: `autopilot show --run <id>` lists skipped and unknown steps under `Needs you` (S3)
AC-10: AP-DONE's rule text says done needs an audit with no `skipped` step (S3)
AC-11: the drift test fails when a step named in the skill's tier table or steps 2 and 6 has no row in the steps file, or a row names a step the skill does not (S4)
AC-12: `brief_check` flags "do not relitigate", "re-ask" or "do not raise" with no premise in the same item, and passes the same line with a premise (S5)
AC-13: `brief_check --review` flags a reviewer brief that lists findings to look for, and passes a brief that gives only the goal, diff and decisions (S5)

## 3. Interfaces touched

| # | surface | change | backward compatible? |
|---|---|---|---|
| I1 | `100x autopilot audit`, `skip`, `flag` subcommands | new | yes: new subcommands only |
| I2 | autopilot log records (`skip`, `flag` types) | new record types | yes: `parse_records` already skips unknown types with a warning in older versions |
| I3 | `100x autopilot show` text | adds a Needs you block | yes: `--json` gains a key, none removed |
| I4 | `scripts/data/autopilot_steps.json` | new data file | yes |
| I5 | `100x brief_check` | new tool | yes |

## 3b. Precedent

For each thing the feature needs (endpoint, table, service, component, screen, job), name the closest thing that already exists (a path from the git root), or `none: <the search that found nothing>`, and whether to reuse, extend or build new.

| # | need | closest existing | decision | why not reuse |
|---|---|---|---|---|
| P1 | run log read and write | scripts/autopilot.py | extend | — |
| P2 | transcript discovery | scripts/session_find.py | reuse | — |
| P3 | rule data mirrored by the skill | scripts/data/autopilot_rules.json | extend | a step is not a rule: rules decide, steps are evidence; AP-DONE text extended, steps mirror its shape |
| P4 | advisory text lint | scripts/prose_check.py | new | briefs are not prose for readers; different findings and a strict mode |

## 4. Sequence

```mermaid
sequenceDiagram
  actor M as Manager session
  participant A as autopilot audit
  participant L as Run log
  participant T as Transcripts
  participant S as Steps file
  M->>A: audit --run id
  A->>L: read run, decisions, skips, flags
  A->>S: required steps for the tier
  A->>T: find sessions naming the run id
  A-->>M: one line per step, exit 1 if skipped
```

`100x design_drift` checks that every participant and message here has a counterpart in the implementation, and reports what drifted.

## 5. Decisions required

Each row has a recommended DEFAULT. Accept it by leaving `chosen` as `default`, or write your choice. Anything still marked `default` at audit time is recorded as an accepted default, not as an open question.

| # | decision | options | deciding factor | default (recommended) | chosen | ADR |
|---|---|---|---|---|---|---|
| D1 | how a run's transcripts are found | search for the run id; record the session id at start | runs span sessions; every log call already carries the id | search for the run id | default | — |
| D2 | where skips and flags are recorded | new subcommands; extra `log` kinds | `log` requires a rule id that a skip does not have | new subcommands | default | — |
| D3 | brief_check placement | own tool; `agent_report` subcommand | briefs are inputs, reports are outputs | own tool | default | — |

Record any decision that departs from the default, or that is architecturally load-bearing, with:

```bash
100x decide new "<decision>" --affects "<glob>" --tag universal
```

## 6. Open questions

At most 5, ordered by impact. `type` is `must-ask` (a class C item: the user's call) or `default` (proceeding on the recommendation). Every question carries a recommendation so work continues while it is unanswered. The class C rows of §0b are seeded here, blocking first, then one-way doors (docs/OPERATING-MODEL.md §5).

| # | type | question | why it matters | recommendation (proceeding with this) | answered |
|---|---|---|---|---|---|
| Q1 | default | should an `unknown` step fail AP-DONE? | strictness vs. false alarms when a flag was forgotten | no: listed under Needs you, exit 0 | yes (user: go ahead with the recommendation) |

## 7. Edge cases

10 seeded from the catalogue for kinds: universal. Every row needs a `status` of `covered` (with a test reference), `accepted`, `deferred` (with a follow-up reference), `n/a(<reason>)` or `waived(<reason or ADR>)`.

| # | source | edge case | why it gets missed | status | test / reference |
|---|---|---|---|---|---|
| E1 | universal | Concurrent duplicate request (double-click, retried POST) | happy path is single-threaded in the author's head | n/a(the audit only reads; skip and flag append one line under the existing log lock) | — |
| E2 | universal | Partial failure mid-operation | multi-step writes are written as if atomic | n/a(no multi-step write) | — |
| E3 | universal | Downstream dependency times out | local dev is always fast | n/a(no network) | — |
| E4 | universal | Downstream returns malformed or unexpected shape | the type says it cannot happen | covered | V1 |
| E5 | universal | Empty, single-item, and very large collections | examples always have 3 items | covered | V1 (autopilot-audit/AC-6) |
| E6 | universal | Unauthorized and wrong-tenant access | only the authorized path is exercised | n/a(single-user local files) | — |
| E7 | universal | Clock skew, DST boundary, timezone of the caller | the author's machine is UTC | n/a(no time arithmetic) | — |
| E8 | universal | Input at boundary sizes and with unicode/emoji/RTL | tests use ascii names | covered | V1 |
| E9 | universal | Rate limit or quota exhausted | quota is never hit in dev | n/a(no quota) | — |
| E10 | universal | Rollback path actually works | rollback is written, never run | covered | V4 |

## 8. Verification plan

`covers` lists the acceptance criteria a row proves (`—` for a row that proves none, such as types); every AC needs at least one row.

| # | check | command | gate | covers |
|---|---|---|---|---|
| V1 | autopilot audit, skip, flag, show | bash tests/test_autopilot_audit.sh | pre-commit | AC-1, AC-2, AC-3, AC-4, AC-5, AC-6, AC-7, AC-8, AC-9 |
| V2 | rule text and drift | bash tests/test_autopilot_audit.sh | pre-commit | AC-10, AC-11 |
| V3 | brief check | bash tests/test_brief_check.sh | pre-commit | AC-12, AC-13 |
| V4 | existing autopilot behaviour | bash tests/test_autopilot.sh | pre-commit | — |
| V5 | whole repo | bash tests/run_all.sh | pre-PR | — |

Bind these to the code with `100x verified` so a passing result cannot be reused after an edit.

## 9. Rollout and reversal

| aspect | plan |
|---|---|
| feature flag | none: the audit runs only when called |
| migration | none: new record types are appended; older readers skip them |
| rollback | revert the branch |
| blast radius if wrong | the closing report lists a step wrongly; no data is changed |

## 10. Security

Reads local transcripts, which hold everything a session saw. Control: the audit prints only step ids, statuses and the matched tool name, never transcript text; skip reasons go through the existing secret refusal and control-character escaping in autopilot.py.

## 11. Privacy

Transcripts may hold personal data; nothing from them is stored or printed beyond step ids. Skip reasons are stored in the user's own run log under the home folder.

## 12. Observability

N/A because this is a local CLI; `autopilot stats` is the signal, and Phase 5 adds late catches to it.

## 13. Migration

N/A because the log is append-only JSON lines and the new record types are additive.

## 14. Cost

N/A because it runs locally with the standard library.

