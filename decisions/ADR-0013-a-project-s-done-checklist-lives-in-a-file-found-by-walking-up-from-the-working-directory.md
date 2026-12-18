# ADR-0013: A project's done checklist lives in a file found by walking up from the working directory

```json meta
{
  "id": "ADR-0013",
  "title": "A project's done checklist lives in a file found by walking up from the working directory",
  "status": "superseded",
  "date": "2026-12-18",
  "decided_by": "claude",
  "tags": [
    "orchestrate"
  ],
  "affects": [
    "scripts/done.py",
    "skills/orchestrate/SKILL.md"
  ],
  "commit": "e425d7f",
  "assumptions": [
    {
      "id": "A1",
      "claim": "Walk-up lookup finds a checklist two directories above the working directory, and an explicit file or env var wins over it",
      "verify": "out=$(bash tests/test_done.sh 2>&1); printf '%s' \"$out\" | grep -qF 'ok   walk-up: file two directories above is used' && printf '%s' \"$out\" | grep -qF 'ok   reports: | from-env | pass |' && printf '%s' \"$out\" | grep -qF 'ok   reports: | from-flag | pass |'",
      "revisit_when": "the lookup order changes",
      "confidence": "high"
    },
    {
      "id": "A2",
      "claim": "A walked-up checklist owned by another user, or writable by its group or anyone, is refused, judged on the opened file so a symlink cannot be swapped between check and read; a stranger's file in a shared parent cannot run commands",
      "verify": "out=$(bash tests/test_done.sh 2>&1); printf '%s' \"$out\" | grep -qF 'ok   walk-up: a group-writable checklist is refused' && printf '%s' \"$out\" | grep -qF 'ok   walk-up: a symlink to a world-writable checklist is refused' && grep -q 'st.st_uid != os.getuid()' scripts/done.py",
      "revisit_when": "done.py runs on a platform without POSIX ownership",
      "confidence": "high"
    },
    {
      "id": "A3",
      "claim": "A checklist command whose text shows a known commit, push, tag or publish command is refused before anything runs; a script that ships from inside is not seen",
      "verify": "out=$(bash tests/test_done.sh 2>&1); printf '%s' \"$out\" | grep -qF 'ok   refused checklist ran none of its commands' && printf '%s' \"$out\" | grep -qF 'ok   refused: npm version patch'",
      "revisit_when": "agent_report's command refusal list changes",
      "confidence": "high"
    }
  ],
  "options": [
    {
      "name": "A done_checklist key in .100x.json",
      "fit": "fail",
      "chosen": false,
      "why_not": ".100x.json sits at the git root and is committed, so a user working in a shared team repo cannot add one without changing the team's setup."
    },
    {
      "name": "A checklist written in CLAUDE.md prose",
      "fit": "pass",
      "chosen": false,
      "why_not": "Text is read, not run; the same finish-line items were already written down and still skipped."
    },
    {
      "name": ".100x-done.json found by walking up from the working directory, run by `100x done check`",
      "fit": "pass",
      "chosen": true,
      "why": "Works from a workspace folder above a shared repo, the same way Claude Code finds CLAUDE.md in parent folders, and gives a table the orchestrator can loop on."
    }
  ],
  "supersedes": null,
  "revisit_by": null
}
```

## Context

**Superseded 2026-12-18 by ADR-0016:** the user decided a nearer checklist never replaces a farther one; every layer merges. The walk-up location, ownership check and ship screen carry over.

An orchestrating session had no finish line: it stopped when agents said "done", and the user then checked by hand whether the branch was pushed, the PR body current and screenshots attached. Project config (`.100x.json`) lives at the git root and is committed, which a user cannot do in a repo the whole team shares.

## Decision

`100x done check` reads `.100x-done.json`, from `--file`, `HUNDREDX_DONE_FILE`, or the nearest one walking up from the working directory; with none it uses `clean` and `pushed`. The orchestrate skill loops on it, at most 3 rounds, and never takes an outward action the user has not authorised to make an item pass.

## Consequences

A checklist can apply to every repo under a workspace folder. Project commands run only with `--yes`. Checks that need GitHub are project commands, because the plugin's scripts never call `gh` (ADR-0002).

## Gaps accepted

| gap | consequence if hit | accepted? | follow-up |
|-----|--------------------|-----------|-----------|
| `pushed` compares with the local copy of the upstream and never fetches | a stale remote-tracking ref can read as pushed | accepted | none |
| After a squash merge and remote branch deletion, `pushed` is `unknown`, not pass | the user confirms the merge by hand | accepted | none |
| The command screen reads the command text | a script or package script that ships from inside runs | accepted | orchestrate shows the commands before `--yes` |
| A walked-up file applies to every repo below it | a checklist meant for one repo runs in its siblings | accepted | use `--file` for one repo |
