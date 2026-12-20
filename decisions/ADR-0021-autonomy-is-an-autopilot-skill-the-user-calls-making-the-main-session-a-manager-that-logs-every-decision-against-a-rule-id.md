# ADR-0021: autonomy is an autopilot skill the user calls, making the main session a manager that logs every decision against a rule id

```json meta
{
  "id": "ADR-0021",
  "title": "autonomy is an autopilot skill the user calls, making the main session a manager that logs every decision against a rule id",
  "status": "accepted",
  "date": "2026-12-20",
  "decided_by": "user+claude",
  "tags": [
    "autopilot"
  ],
  "affects": [
    "skills/autopilot/**",
    "scripts/autopilot.py",
    "scripts/data/autopilot_rules.json"
  ],
  "commit": "ccc30b0",
  "assumptions": [
    {
      "id": "A1",
      "claim": "The skill costs no context until the user calls it, because it is marked disable-model-invocation",
      "verify": "grep -q '^disable-model-invocation: true' skills/autopilot/SKILL.md",
      "revisit_when": "Claude Code starts listing disable-model-invocation skills in the model's context",
      "confidence": "medium"
    },
    {
      "id": "A2",
      "claim": "Merge and deploy can never be pre-approved through --allow",
      "verify": "bash tests/test_autopilot.sh",
      "revisit_when": "the user's organisation allows agents to merge or deploy",
      "confidence": "high"
    },
    {
      "id": "A3",
      "claim": "The manager must be the main session: only it holds the user conversation that questions must reach, and the agent spawn depth may be one (OPERATING-MODEL \u00a71)",
      "verify": "grep -q 'only the main session holds the user' docs/OPERATING-MODEL.md",
      "revisit_when": "agents can reach the user directly, or OPERATING-MODEL \u00a71 moves orchestration out of the main session",
      "confidence": "medium"
    }
  ],
  "options": [
    {
      "name": "Always-on global rule: proceed with your own recommendation",
      "fit": "fail",
      "chosen": false,
      "why_not": "loads into every session, has no manager, reviewer or decision log, and the safety check blocked it as weakening oversight; the user declined it"
    },
    {
      "name": "Manager in its own T3 thread starting child threads",
      "fit": "pass",
      "chosen": false,
      "why_not": "works only in T3 Code, and 100x must work in any front end; kept as a possible later backend for long runs"
    },
    {
      "name": "/100x:autopilot skill: the main session is the manager, decisions logged against rule ids",
      "fit": "pass",
      "chosen": true,
      "why": "zero context until called, reuses the existing agents, report contract and orchestrate gates, and the rule log makes each decision explainable and improvable"
    }
  ],
  "supersedes": null,
  "revisit_by": "2027-03-31"
}
```

## Context

The user typed "go ahead with your recommendation" in 43 sessions since 2026-10-01 (100x facts_mine repeats). They want autonomy on request: a manager that delegates to the right agents, reviews and QA-checks the work and PRs, decides what is safe to decide, stops only for what needs them, and does it without spending many tokens or much time. They also want the manager's decisions to be explainable, so its rules can be improved.

## Options considered

### Always-on global rule
Rejected: every session pays for it, there is no reviewer or log, and the safety check blocked it.

### Manager T3 thread
Rejected for now: tied to one front end; a candidate backend for long runs.

### /100x:autopilot skill (chosen)
Zero context until called; reuses agents, report lint and replay, orchestrate and the closing report.

## Decision

A user-invoked skill, `/100x:autopilot`, makes the main session the manager. It sizes the goal first (S: do it yourself, M: one agent, L: the orchestrate plan), logs every decision with `100x autopilot log` against a rule id in `scripts/data/autopilot_rules.json`, and lets agents ask it for a reviewer, QA or a missing expert through the report's `follow_ups` and for decisions through `questions`. The deciding factor: no context cost until called, while reusing gates that already exist.

## Consequences

Easy: autonomy is opt-in per run; every decision in the closing report has an undo; `100x autopilot stats` shows which rules the user overrides, so rules change from data. Hard: a long L-tier run lives in one session's context and relies on compaction; the size rule is a judgement the log can only count afterwards, not enforce; overrides are only counted when someone records them.

## Gaps accepted

| gap | consequence if hit | accepted? | follow-up |
|-----|--------------------|-----------|-----------|
| Overrides are counted only when someone runs `autopilot override` | stats under-report how often a rule is wrong | accepted | the closing report tells the user how to record one |
| Size tier is chosen by judgement, not measured | an L goal run as S, or the reverse | accepted | `stats` shows tier choices the user overrode |
| No T3 multi-thread backend | very long runs depend on compaction | accepted, not planned | revisit with the manager-thread option |
