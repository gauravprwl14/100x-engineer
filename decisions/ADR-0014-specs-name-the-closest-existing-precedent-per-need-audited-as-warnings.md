# ADR-0014: Specs name the closest existing precedent per need, audited as warnings

```json meta
{
  "id": "ADR-0014",
  "title": "Specs name the closest existing precedent per need, audited as warnings",
  "status": "proposed",
  "date": "2026-12-18",
  "decided_by": "claude",
  "tags": [
    "planning"
  ],
  "affects": [
    "scripts/plan_feature.py",
    "skills/feature-planning/references/design-brief.md"
  ],
  "commit": "e425d7f",
  "assumptions": [
    {
      "id": "A1",
      "claim": "New specs carry a §3b Precedent table and the audit warns on a missing or malformed one without changing the exit code",
      "verify": "grep -q '## 3b. Precedent' scripts/plan_feature.py && grep -q 'def audit_precedent' scripts/plan_feature.py",
      "revisit_when": "warnings are promoted to errors in a later release",
      "confidence": "high"
    },
    {
      "id": "A2",
      "claim": "The design brief reference stays generic, with no project or product names",
      "verify": "! grep -qiE 'tunag|hontai|stmn' skills/feature-planning/references/design-brief.md",
      "revisit_when": "the reference is edited",
      "confidence": "high"
    }
  ],
  "options": [
    {
      "name": "A design-brief paragraph in the skills only",
      "fit": "fail",
      "chosen": false,
      "why_not": "Reuse and constraint rules were already written and proposals still invented new folders, tables and API calls."
    },
    {
      "name": "§3b as a required section, missing = error",
      "fit": "pass",
      "chosen": false,
      "why_not": "This release adds checks as warnings only; an error would also fail every existing spec on upgrade."
    },
    {
      "name": "§3b Precedent in the scaffold, audited as warnings, plus a design-brief reference",
      "fit": "pass",
      "chosen": true,
      "why": "Puts the search for existing work in the spec where the audit already runs before orchestration, without breaking existing specs."
    }
  ],
  "supersedes": null,
  "revisit_by": null
}
```

## Context

Proposals were rejected after review because they built something new beside something that already existed, or ignored constraints and design patterns the project had already written down. A spec-review skill existed, but it ran after the proposal, not before it.

## Decision

The spec scaffold gains `## 3b. Precedent`: for each need, the closest existing path (or `none: <search>`), whether to reuse, extend or build new, and why not reuse. `plan_feature audit` warns on a missing table, unfilled rows, a path that does not exist, an unknown decision, or `new` beside a real path with no reason. `skills/feature-planning/references/design-brief.md` is the step before any spec, proposal or mock.

## Consequences

Existing specs, including this repo's two examples, get one new warning and keep passing. A1 checks by grep, not by running a test: the §3b cases live in `tests/test_planning_tools.sh`, which runs `decide.py verify` on every record, so a test-based check here would recurse. The example `screen-patterns` spec is hash-stamped into a finished plan, so it is not edited.

## Gaps accepted

| gap | consequence if hit | accepted? | follow-up |
|-----|--------------------|-----------|-----------|
| The audit checks that a path exists, not that it is the closest one | a weak precedent can pass | accepted | architect review |
| Warnings do not stop orchestration | a spec without §3b still runs | accepted | revisit at the next release |
