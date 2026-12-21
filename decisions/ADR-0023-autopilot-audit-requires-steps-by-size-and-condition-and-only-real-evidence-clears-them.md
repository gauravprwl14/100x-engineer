# ADR-0023: autopilot audit requires steps by size and condition, and only real evidence clears them

```json meta
{
  "id": "ADR-0023",
  "title": "autopilot audit requires steps by size and condition, and only real evidence clears them",
  "status": "accepted",
  "date": "2026-12-22",
  "decided_by": "gaurav",
  "tags": [
    "autopilot"
  ],
  "affects": [
    "scripts/autopilot.py",
    "scripts/data/autopilot_steps.json",
    "skills/autopilot/SKILL.md"
  ],
  "commit": "27538e3",
  "assumptions": [
    {
      "id": "A1",
      "claim": "The steps file and the skill's tier table, sizes and conditions agree",
      "verify": "bash tests/test_autopilot_audit.sh",
      "revisit_when": "the skill's tier table or steps 2, 3 or 6 change",
      "confidence": "high"
    },
    {
      "id": "A2",
      "claim": "Every required step is the manager's, so the main session transcript holds its evidence",
      "verify": "grep -q 'agents-dispatched' scripts/data/autopilot_steps.json",
      "revisit_when": "a required step moves into a subagent",
      "confidence": "medium"
    }
  ],
  "options": [
    {
      "name": "Trust the agent's or manager's own report that steps ran",
      "fit": "fail",
      "chosen": false,
      "why_not": "a two-session run skipped decision trace, report lint, decision records and an override, and nothing noticed until a late reviewer"
    },
    {
      "name": "A hook that blocks each tool call until its prerequisites ran",
      "fit": "fail",
      "chosen": false,
      "why_not": "steps depend on the run's size and conditions only known mid-run; blocking would stall runs on false alarms"
    },
    {
      "name": "An after-the-fact audit of the run's own window, with reasoned skips and condition flags",
      "fit": "pass",
      "chosen": true,
      "why": "reads evidence that already exists (log and transcripts), refuses done while a step is skipped, and records every deliberate skip with its reason"
    }
  ],
  "supersedes": null,
  "revisit_by": null
}
```

## Context

Autopilot's skill lists required steps per run size, and the run log records decisions, but
nothing compared the two. In one recent run every required review step was skipped without
notice. Phase 1 adds `autopilot audit`; building it forced several choices that are not cheap
to undo once runs depend on them.

## Options considered

### Option A — trust reports
Fails: the miss that motivated this was a run that reported done.

### Option B — block at tool-call time
Fails: a run's size and conditions are decided during the run, so a hook cannot know early
which steps apply.

### Option C — audit the run's own window
Chosen. Sub-decisions made while building it:

- **Window.** Evidence counts from the first transcript line naming the run id until another
  run starts. A call made before the run, or for another run, is not evidence.
- **Command position.** A tool counts only where it runs, not in a grep, commit message,
  echo or `--help`.
- **Decision records.** A record is owed after an AP-DEC-1W decision or an answered ask
  (AP-ASK-* rule or kind ask), not after an AP-DEC-2W choice, which is cheap to undo by
  definition (the user's own rule skips trivially reversible choices).
- **Security review at M.** Required at M and L when the security-surface flag is set, as
  AP-REVIEW says. A reviewer proposed L only, to fit M's three-agent budget; that trades a
  security check for budget, and engineer, code reviewer and security reviewer still fit in
  three when QA is not needed.
- **QA.** A logged AP-QA decision clears the QA step only when `users-see` is not flagged;
  declining QA on a user-visible change needs `autopilot skip --why`.
- **Unknown.** A conditional step whose condition was never flagged is `unknown`, listed under
  Needs you, and does not fail the exit code: a forgotten flag should not raise false alarms.

## Decision

Option C with the sub-decisions above. Deciding factor: it uses evidence that already exists
and turns a skipped step into a visible, reasoned item instead of a silent gap.

## Consequences

Easy: the closing report shows what a run skipped; skips carry reasons; `stats` can later count
them. Hard: evidence is pattern-matched, so a new way to run a tool needs a regex; a run spread
over subagent transcripts is not scanned.

## Gaps accepted

| gap | consequence if hit | accepted? | follow-up |
|-----|--------------------|-----------|-----------|
| Subagent transcripts are not scanned | a step done only inside a subagent shows as skipped | accepted, not planned | revisit if a required step moves into a subagent (A2) |
| Backtick substitution and `$(...)` with a quoted `)` are not parsed | such a call shows as skipped | accepted, not planned | add when a real run hits it |
| `unknown` does not fail done | a forgotten flag lets a conditional step pass silently except for the Needs you line | accepted, not planned | Phase 5 counts unknowns per run |
