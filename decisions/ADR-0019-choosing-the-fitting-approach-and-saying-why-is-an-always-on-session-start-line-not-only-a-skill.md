# ADR-0019: Choosing the fitting approach and saying why is an always-on session-start line, not only a skill

```json meta
{
  "id": "ADR-0019",
  "title": "Choosing the fitting approach and saying why is an always-on session-start line, not only a skill",
  "status": "accepted",
  "date": "2026-12-18",
  "decided_by": "gaurav",
  "tags": [
    "recommendations"
  ],
  "affects": [
    "hooks/session_start.py"
  ],
  "commit": "ef33c4e",
  "assumptions": [
    {
      "id": "A1",
      "claim": "The session-start context carries the choose-and-say-why line",
      "verify": "printf '{}' | python3 hooks/session_start.py | grep -q 'the main alternative you rejected'",
      "revisit_when": "the session-start context is rewritten or trimmed",
      "confidence": "high"
    },
    {
      "id": "A2",
      "claim": "The context stays within the 10-line budget its test enforces",
      "verify": "bash tests/test_hooks_stop_session.sh",
      "revisit_when": "another always-on line is proposed",
      "confidence": "high"
    },
    {
      "id": "A3",
      "claim": "On plain build requests agents do not load plugin skills, so only always-on text reaches them",
      "verify": "test -f bench/README.md && grep -q 'No plugin skill was loaded' bench/README.md",
      "revisit_when": "a bench run's plugin arm shows Skill calls on cases 16-18",
      "confidence": "medium"
    }
  ],
  "options": [
    {
      "name": "Rewrite the approach-selection skill (reuse table, smallest option first)",
      "fit": "fail",
      "chosen": false,
      "why_not": "the skill already says reuse what exists and prefer the boring option, and no plugin session in two runs of cases 16-18 loaded any skill, so new skill text would not reach the agent"
    },
    {
      "name": "One always-on line in the session-start context",
      "fit": "pass",
      "chosen": true,
      "why": "the only plugin text every session sees; one line, generic, and measured: 0.95 to 1.00 on cases 16-18, 6 wins 0 losses (p = 0.031)"
    },
    {
      "name": "A Stop hook that blocks a final message without a chose/rejected line",
      "fit": "pass",
      "chosen": false,
      "why_not": "another blocking turn on every build task, with more cost and false blocks on tasks that have one obvious approach; kept as the next step if the line stops working"
    }
  ],
  "supersedes": null,
  "revisit_by": null
}
```

## Context

The user's goal: sessions should pick the solution that fits the project and say why, without being
asked. Bench cases 16-18 measure exactly that. Two paid runs tied between the plugin and no plugin
(0.99 / 1.00, then 0.95 / 0.95): every agent built the fitting approach, but almost none said what it
rejected and why. In both runs no plugin session loaded a single skill; the session-start context
was the only plugin text that reached the agent.

## Options considered

### Option A — rewrite `approach-selection`
It already holds the rule (reuse what exists, the boring reversible option). It does not fire on a
plain "add login" request, so changing its text changes nothing the agent sees.

### Option B — one session-start line
Paid for in every session (about 60 tokens). Tells the agent to use what the project already has,
the smallest option that fits, and to name the choice, the main rejected alternative and the deciding
project fact in its final message.

### Option C — a Stop hook that enforces the line
Stronger, but adds a blocking turn and cost to every build task and would fire on tasks with one
obvious approach.

## Decision

Option B. Run on 2026-12-18 (18 sessions, $7.68): plugin 1.00, no plugin 0.95. All 9 plugin final
messages named the choice, the rejected alternative and the project fact; 0 of the 6 no-plugin
messages in cases 16 and 18 did. Behaviour checks passed in every session of both arms.

## Consequences

Final messages on build tasks get one more line. The judge rubric of cases 16-18 asks for the same
three things the line asks for, so the bench measures compliance with the line more than judgement;
the behaviour checks (which approach was built) did not change, because both arms already built the
fitting approach. Plugin sessions still cost more ($0.39-0.67 against $0.26-0.44), mostly from the
other hooks, not this line.

## Gaps accepted

| gap | consequence if hit | accepted? | follow-up |
|-----|--------------------|-----------|-----------|
| The bench judge checks the same words the line asks for | a better score can be compliance, not a better choice | accepted | add a case where the fitting approach is not the obvious one |
| Three runs per case; only cases 16 and 18 could move | p = 0.031 rests on 6 sessions | accepted | rerun with `--runs 5` before quoting the number widely |
| On a task with one obvious approach the agent may still write a reason line | slightly longer final messages | accepted, not planned | — |
| Agents still do not load the router or skills on plain requests | other skill rules also never reach them | not accepted | separate follow-up: why the router is skipped |
