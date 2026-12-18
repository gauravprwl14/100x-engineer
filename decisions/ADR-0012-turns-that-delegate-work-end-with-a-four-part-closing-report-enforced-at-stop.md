# ADR-0012: Turns that delegate work end with a four-part closing report, enforced at Stop

```json meta
{
  "id": "ADR-0012",
  "title": "Turns that delegate work end with a four-part closing report, enforced at Stop",
  "status": "proposed",
  "date": "2026-12-18",
  "decided_by": "claude",
  "tags": [
    "hooks"
  ],
  "affects": [
    "hooks/closing_report.py",
    "hooks/prompt_checklist.py",
    "docs/WRITING.md"
  ],
  "commit": "8369ea0",
  "assumptions": [
    {
      "id": "A1",
      "claim": "The template the hook quotes lives once, between markers in docs/WRITING.md",
      "verify": "grep -q 'closing-report:start' docs/WRITING.md && grep -q 'closing-report:end' docs/WRITING.md",
      "revisit_when": "WRITING.md is split or the template moves",
      "confidence": "high"
    },
    {
      "id": "A2",
      "claim": "Stop hooks that block together are let through together on the next stop, so this hook and recheck_gate cost one combined rewrite, never two",
      "verify": "grep -q 'stop_hook_active' hooks/closing_report.py && grep -q 'stop_hook_active' hooks/recheck_gate.py",
      "revisit_when": "Claude Code changes how stop_hook_active is set for parallel Stop hooks",
      "confidence": "medium"
    },
    {
      "id": "A3",
      "claim": "The hook blocks only long answers in turns that delegated or were woken by a task notification",
      "verify": "bash tests/test_hooks_closing_report.sh",
      "revisit_when": "a host names its delegation tool something other than Agent, Task, Workflow or *delegate_task",
      "confidence": "high"
    }
  ],
  "options": [
    {
      "name": "A line in OPERATING-MODEL and WRITING.md only",
      "fit": "fail",
      "chosen": false,
      "why_not": "The communication and status rules already existed in writing; the same asks still recurred in 32 to 34 of 185 sessions."
    },
    {
      "name": "Add the four parts to the re-check prompt",
      "fit": "pass",
      "chosen": false,
      "why_not": "Couples a format rule to a correctness pass that users can switch off, and would ask for the report on every long answer, not only delegated turns."
    },
    {
      "name": "Separate Stop hook scoped to delegating turns, template read from WRITING.md",
      "fit": "pass",
      "chosen": true,
      "why": "Targets the turns that caused the round-trips (75 of 236 turns in one replayed session), has its own off switch, and keeps one source for the template."
    }
  ],
  "supersedes": null,
  "revisit_by": null
}
```

## Context

In one user's 1,756 prompts across 185 sessions (2026-10-21 to 12-17), "what is the status" style asks appeared in 32 sessions and "I don't understand" in 34, mostly after turns where agents did the work and the session answered in their shorthand. Rules saying "status as a table" and "explain plainly" already existed and were not followed, so text alone had failed. Long dictated prompts with several asks also lost their later asks.

## Options considered

### Option A — Documentation only
Not chosen: the equivalent rules were already written down and the asks still recurred.

### Option B — Fold it into the re-check prompt
Not chosen: re-check fires on every long answer and can be switched off for its own reasons; the report belongs only to delegating turns.

### Option C — A separate Stop hook for delegating turns
Chosen. `hooks/closing_report.py` blocks once when a turn that used Agent, Task, Workflow or a `*delegate_task` tool, or was woken by a task notification, ends in 800+ characters without Done, Decided for you, Needs you and Next. The wording lives in `docs/WRITING.md`. A companion `UserPromptSubmit` hook, `hooks/prompt_checklist.py`, asks for a numbered list of requests when a prompt is 400+ characters with 3+ asks.

## Decision

Option C. Deciding factor: it acts exactly on the turns that produced the round-trips, measured by replaying real transcripts, and it can be turned off on its own.

## Consequences

Delegating turns cost one extra rewrite pass when the report is missing, combined with the re-check pass when both fire. The four labels become a fixed vocabulary that other tools can rely on. Answers under 800 characters and turns without delegation are untouched.

## Gaps accepted

| gap | consequence if hit | accepted? | follow-up |
|-----|--------------------|-----------|-----------|
| The hook checks the four labels exist, not that the content is plain | a report can carry the labels and still use shorthand | accepted | measure "don't understand" prompts per week after install |
| The ask counter is a heuristic | run-on dictation with no punctuation is missed (about 7% of prompts trigger) | accepted, not planned | — |
| Delegated child threads in other hosts may not run plugin hooks | their reports stay unchecked | accepted | check after install |
