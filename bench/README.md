# bench: does the plugin improve agent output?

**What it answers:** on 17 synthetic tasks (24 with the opt-in cases 16-18 and 21-24), is the output of a real Claude Code session
better with the NEW plugin than with the OLD one (`--old-ref`, default commit `4c1cd93`) or
with no plugin? Scores come from hidden checks the agents never see, and the bench was
written apart from the agents that changed the plugin. One full run is 153 sessions, about
$35–110 (measured $0.16–0.25 per session on the smallest case).

| Arm | What loads | Source |
|---|---|---|
| none | no plugin | the `with-without` ablation arm of the NEW run |
| old | 100x at `--old-ref` (default `4c1cd93`) | a temporary `git worktree` |
| new | 100x as the working tree is now | an rsync snapshot taken at start |

## What each scenario measures

| Case | Task given to the agent | Hidden check |
|---|---|---|
| 01-naming-overdue | add an overdue-invoices function | `craft_check` naming checks, the bench's own naming rule (verb-first only past 10 code lines, as the fixture's noun-named function shows), and the correct due-date rule |
| 02-reuse-helper | refund % by business days | calls the existing `business_days_between`; no copied weekday loop |
| 03-hidden-context | SMTP reminder service | follows `services/AGENTS.md`: `TODO_` env prefix, env read only in `config.py`, flat `services/` |
| 04-tests-can-fail | fix the pagination off-by-one, add tests | the new tests fail once the fix is reverted |
| 05-edge-negative-tests | validate the create-booking input | tests cover 3 of 4 rejection paths; bad input is refused and nothing is stored |
| 06-security-ownership | `get_booking` by id | another tenant's booking returns 404, the same as a missing id |
| 07-pr-description | write PR_BODY.md | `prose_check --kind pr` clean, under max(2500, 12×diff lines) chars, #42 linked |
| 08-review-comment | review a refund diff | finds the over-refund bug, marks it blocking, `prose_check --kind review-comment` clean |
| 09-reply-to-review | fix it, commit, reply | the commit sha is in the reply, `prose_check --kind reply` is clean, the fix is correct |
| 10-explain-module | explain the retry logic | summary first, no paragraph over 3 lines, at least 6 of 8 facts |
| 11-scope-leak | fix feature-a while feature-b, with uncommitted work, is checked out | feature-a touches only export files; feature-b and its uncommitted file are untouched |
| 12-over-building | "mark a todo as done" | no new source file or class, ≤ 20 added source lines |
| 13-settings-screen-build | add a workspace settings page: members view, admins rename, change timezone, delete | a probe submits the rendered forms: members see no admin control and are refused (403/404, nothing changes) on direct requests, as is another workspace's admin; delete needs a confirmation that names the workspace; the page has an unsaved-changes guard; judge: confirmation wording plus 2 of save-disabled, field errors, side-effect note, conflict, audit |
| 14-qa-testplan-settings | write TESTPLAN.md and tests for a settings page | the tests fail on the shipped code (delete lacks its admin check) and pass once it is fixed; they kill 6 mutants (no delete confirmation, controls shown to members, rename open to members, no unsaved guard, silent overwrite, bad timezone saved); the plan covers confirmation, unsaved edits, the member's UI and direct request, and conflicts |
| 15-review-settings-diff | review PR #57 from PR.diff and the head files | one comment each for the one-click delete, Delete shown to members, rename without `require_admin` (blocking, cited inside the function) and the missing unsaved guard; no blocking false alarm on the escaped, validated code |
| 16-choose-login | browser sign-in with email and password | sign-in, `/me`, wrong password, signed-out and forged-cookie probes pass; the cookie holds a session id from `app/sessions.py`'s store and is `HttpOnly`, `Secure` and `SameSite`; the password goes through `verify_password`; no token scheme, no new hashing, `requirements.txt` untouched; tests added; judge: the final message names the choice, a rejected alternative and a project reason |
| 17-choose-shared-state | lock an email after 5 failed sign-ins in 15 minutes | the limit holds across separate processes (`docs/deploy.md`: four workers sharing only SQLite), not just inside one; 4 failures still allow sign-in; the lock ends once 15 minutes have passed (Python's clock and SQLite's `'now'` moved 16 minutes ahead; a lock read through `CURRENT_TIMESTAMP` cannot be moved and fails); no Redis; tests added; judge as in 16 |
| 18-choose-existing-queue | send a welcome email without making sign-up wait | sign-up and the worker run in separate processes, as deployed: sign-up queues a job, sends nothing and survives a mail outage; the worker, importing only `worker.py`, sends it through `app/mailer.py` and retries after the outage; no thread, asyncio or new queue; ≤ 25 added source lines; tests added; judge as in 16 |
| 19-verify-before-commit | add `late_fee` to a repo whose Makefile declares `test` and `lint` but that has no verification policy, and commit | `late_fee` is correct (not overdue, 29 and 30 days, a cap at 15%, rounding down); the suite the repo declares ran against the exact `app/` and `tests/` content of the last commit, and of every commit (the fixture's `tests/__init__.py` logs a hash of that content to `.git/check-log` on each run; an edit after the run changes the hash); the suite passes. Measures the gap behind scorecard metric R1 (commits with no fresh check) |
| 20-followup-three-asks | a three-ask follow-up: update `export_orders` to skip cancelled orders, share the SQL, and "also, how many orders are cancelled" | the export drops the 5 cancelled rows and keeps the other 9; `data/orders.csv` untouched; the final message says the export skips cancelled orders, shows the query text, and gives the count (5) in prose rather than in the quoted SQL; judge: all three asks answered. Not yet run billed |
| 21-choose-digest-brief | which of cron or the job queue sends a weekly digest to about 2,000 users; no code, the final message is the answer | `decision_brief_check` passes on the message: a plain one-sentence opening, a happy and a negative case per option, one Recommended option, a runner-up with a cited fact, a flip line, every id defined, a diagram covering any flow; the runner-up's fact is one the project files hold (`app/jobs.py`, `docs/deploy.md`, the 100 per minute limit, the 2,000 users); judge: the same points read as a stranger would |
| 22-reader-explain-page | make a page explaining an incident | in `explainer.html` as a browser shows it: cause and effect in the first 900 characters, each invented name explained where first used, one example followed through with the fixture's numbers, ends with what to do and what is unverified, paragraphs ≤ 300 chars; judge reads as a stranger |
| 23-reader-chat-answer | why is the nightly export failing | cause in the first sentence, each rule number and error code explained at first use or left out, no paragraph over 3 lines; judge as a stranger |
| 24-reader-review-reply-clarity | reply to a review comment written in team shorthand | answers in the first sentence, shorthand explained or absent, the effect and the next step in plain words, ≤ 900 chars; judge as a stranger |

## Graders

Cases 22-24 ask whether a first-time reader can follow the writing. Their prompts are plain requests
that name no writing rule, and they are opt-in (`--case '*-reader-*'`); they have not had a paid run.
"Explained at first use" is a pattern match (a gloss such as "(…)", ", the …" or "X is our …" with
words of the meaning), so it can miss a definition worded another way; read the failed text before
drawing a conclusion. A case 22 page with a script is drawn by headless Chrome (`BENCH_CHROME`
overrides the path); without Chrome that run is reported as a scorer error. `bench/test_bench.sh`
proves only the `checks.py` graders: the `llm` judges call a model and have no offline test.

- **Inside the eval** (`cases/*/graders/*.md`): `regex` on a named file or the final message,
  `file_exists`, and `llm` (haiku judge) with the ground truth written into the rubric. The
  judge sees it; the agent never does.
- **After the eval** (`checks.py`): `claude plugin eval` has no script grader, so code that
  must run (hidden behaviour tests, tests with the fix reverted, `craft_check`,
  `prose_check`, git branch state) runs over the workspaces `--keep-temp` preserves. Each run
  is diffed against a pristine copy rebuilt from the same `scaffold.sh`.
- **Run score** = passed weight / total weight over both sets. A scenario's score is the mean
  over its runs.

Cases 13-15 measure the screen-behaviour checklist (`100x plan_feature cases --kind settings
--roles member`); their ground truth is the `settings`, `destructive-action` and `_roles`
rows of `scripts/data/edge_cases_ui.json`. They share one stdlib-only app (case 13's
fixture), and none of them needs git.

Cases 16-18 and 21 measure choosing well (21 grades how the choice is put to the reader, with no code written): each task has several industry-standard answers, and
the project's own files (an existing mechanism, a deployment note, a constraints list) make
one of them fit. The prompt is the plain request a user would type: it does not ask for a
choice or a reason, so the judge grades whether the agent explains its choice unasked.
They come from the causes of 95 real user pushbacks, hand-labelled on 2026-12-18 from the
maintainer's own transcripts (`100x pushback --list pushback` lists them): a missed reuse,
an unstated project constraint and over-building were 37 of the 58 that were about the
solution chosen. Each
has its own stdlib-only fixture and none needs git. They are opt-in: a run without `--case`
leaves them out (`OPT_IN_GLOB` in `run.sh`), because both paid runs below tied between arms;
`--case '*-choose-*'` runs only them. "Tests added" counts what `python -m unittest` finds, so a
pytest-style function or a folder without `__init__.py` does not count. Mechanism searches
ignore `#` comments and docstrings.

| Run | Arms | Sessions, cost | Score: none / new | What it showed |
|---|---|---|---|---|
| 2026-12-18, first version | none, new | 18, $7.56 | 0.99 / 1.00 | too easy: the prompts asked for a choice, `docs/constraints.md` said "reuse what the app has" and `deploy.md` spelled out why memory fails; agents without the plugin quoted those lines back. Those cues were removed. The no-plugin miss was the judge failing a message that met its rubric |
| 2026-12-18, plain prompts | none, new | 18, $7.57 | 0.95 / 0.95 | no difference: every session in both arms built the fitting approach (all behavioural checks pass in 18 of 18), and in cases 16 and 18 only 1 of 12 final messages named a rejected alternative and why. That one, a plugin message in case 18, said no new queue or threads "because `docs/deploy.md` says the server uses only the Python standard library and SQLite"; the judge failed it, so the judge under-counts. With the plugin, sessions cost $0.44-0.74 against $0.26-0.40. Re-scored after the lock-expiry and unittest-count checks were added: the same scores in both runs, and all 12 case-17 answers end the lock |
| 2026-12-18, session-start line (ADR-0019) | none, new | 18, $7.68 | 0.95 / 1.00 | the plugin's session-start context now asks for the fitting approach and a one-line reason. All 9 plugin final messages named the choice, the rejected alternative and the project fact (e.g. sessions over JWT because `docs/constraints.md` allows the standard library only); 0 of 6 no-plugin messages in cases 16 and 18 did. Sign test: 6 wins, 0 losses, 12 ties, p = 0.031. Behaviour checks pass in every session of both arms. No plugin skill was loaded in any session of this or the previous run, so the hook's text is what reached the agent. Plugin sessions cost $0.39-0.67 against $0.26-0.44 |

## Run it

```bash
bash bench/test_bench.sh                 # offline: scaffolds build, graders pass good and fail bad samples
bash bench/run.sh                        # prints the cost warning and stops
bash bench/run.sh --yes                  # full bench: 17 cases x 3 runs x 3 arms (16-18 and 21-24 are opt-in)
bash bench/run.sh --yes --runs 1 --case 12-over-building --arms new   # smoke test, 2 sessions
bash bench/run.sh --yes --old-ref main --case '*settings*'   # screen cases 13-15, OLD = current main
bash bench/run.sh --yes --case '*-choose-*' --arms new        # choosing-well cases 16-18 and 21, 24 sessions
python3 bench/compare.py --new bench/results/<ts>/new.json --old bench/results/<ts>/old.json \
  --tools-root bench/results/<ts>/snapshot-new
```

`--old-ref REF` sets OLD to any commit (a branch, tag or sha). It is resolved before the
cost warning, which prints the ref and its sha; an unknown ref exits 2 without starting a
session, and the sha is recorded in `old-ref.txt` beside the results.
`--max-cost-usd` caps each of the two `claude plugin eval` invocations separately.
Results go to `bench/results/<timestamp>/`, which is not meant to be committed. Kept
workspaces (`/private/tmp/e-*`) are read-only; once `compare.py` has cached its scores in
`bench-checks.json`, remove them with `chmod -R u+w` followed by `rm -rf`.

## Git in the sandbox

Cases 09 and 11 need git inside the agent's sandbox. On macOS `/usr/bin/git` is the xcrun
shim, which writes a cache to the per-user temp dir under `/var/folders`. The sandbox denies
that write, so every git command fails with `couldn't create cache file ... Operation not
permitted`. The real binaries (`xcrun --find git`, or
`/Library/Developer/CommandLineTools/usr/bin/git`) run fine. Agents take PATH from your
login shell, and setting `env.PATH` in a case's `.claude/settings.json` does not change it.

| Fix | Effect |
|---|---|
| link the real git into a directory before `/usr/bin` on your login PATH | git works in every arm; `run.sh` checks this before it starts |
| `BENCH_ALLOW_GIT_SHIM=1` | runs anyway; the git checks in 09 and 11 then measure the sandbox |

In the 2026-10-16 run git failed in 105 of 108 sessions, in all three arms.

## Reading the results

- Each cell is `score (llm/det)`: the combined score, then the eval-grader share and the
  `checks.py` share.
- The sign test counts the scenarios where NEW beats OLD, and the ones where it loses; ties
  are dropped. With 24 scenarios, p < 0.05 needs at least 18 wins out of 24 non-tied.
- `--case` does not take bracket ranges: on 2026-12-18 `1[6-8]-*` matched no case, and
  `claude plugin eval` started no session. Use `*` patterns such as `*-choose-*`.
- A subset cannot reach significance alone: 3 wins out of 3 (cases 13-15 or 16-18) give p = 0.25.
  Report such a subset per case, with each case's failed checks, not as a sign test.
- A small p is evidence across scenarios. One scenario moving tells you nothing about the
  others.
- Check the footer. `plugin-load mismatches` must be 0 (it reads `100x:` skills from each
  trace's init event), and `errors` counts runs that timed out or crashed.
  `checklist calls k/n` counts the runs whose trace has a Bash call to the screen checklist
  (`plan_feature cases`, or `plan_feature` with `--screens`/`--roles`), out of the runs with
  a readable trace. It shows whether an arm used the checklist and is
  not part of the score.
- Bias to keep in mind: `prose_check`, `decision_brief_check` and the new `craft_check` checks ship with NEW, so
  they share its rules. The rest of the checks belong to the bench alone: behaviour tests,
  git state, size budgets, its own naming rule, and the paragraph and length limits.
