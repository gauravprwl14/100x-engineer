# ADR-0015: A done screen change needs a screenshot, recording or live URL, as a warning the orchestrator acts on

```json meta
{
  "id": "ADR-0015",
  "title": "A done screen change needs a screenshot, recording or live URL, as a warning the orchestrator acts on",
  "status": "proposed",
  "date": "2026-12-18",
  "decided_by": "claude",
  "tags": [
    "orchestrate"
  ],
  "affects": [
    "scripts/agent_report.py",
    "skills/orchestrate/SKILL.md"
  ],
  "commit": "e425d7f",
  "assumptions": [
    {
      "id": "A1",
      "claim": "A done screen change without an image, video or URL artifact warns, and an API-only change does not",
      "verify": "grep -q 'def _shows_screen' scripts/agent_report.py && grep -q 'API_ONLY_PATH' scripts/agent_report.py",
      "revisit_when": "the screen path pattern changes",
      "confidence": "high"
    },
    {
      "id": "A2",
      "claim": "The orchestrator sends a report with that warning back to its owner once before merge",
      "verify": "grep -q 'screen evidence sends the task back' skills/orchestrate/SKILL.md",
      "revisit_when": "orchestrate step 6 is rewritten",
      "confidence": "high"
    }
  ],
  "options": [
    {
      "name": "Keep the existing behaviour-evidence warning",
      "fit": "fail",
      "chosen": false,
      "why_not": "A curl call satisfies it, so a screen change could pass with nobody having opened the screen."
    },
    {
      "name": "Make missing screen evidence a lint error",
      "fit": "pass",
      "chosen": false,
      "why_not": "This release adds checks as warnings only, and some environments cannot run the app; an error would push agents to report blocked rather than partial."
    },
    {
      "name": "A separate warning, acted on by the orchestrator once",
      "fit": "pass",
      "chosen": true,
      "why": "Names the exact gap, keeps the exit code, and still makes the orchestrator ask for the screenshot before merge."
    }
  ],
  "supersedes": null,
  "revisit_by": null
}
```

## Context

A delegated front-end reviewer reported that it ran no browser, so none of its layout findings were tested. `agent_report lint` already warned when UI or API work had no behaviour evidence, but any behaviour entry, a curl call included, satisfied it.

## Decision

A done change to a screen (`.tsx`, `.jsx`, `.vue`, `.svelte`, or a `screens`, `views`, `components`, `pages` or `ui` folder, excluding `api`, `controllers` and `routes`) warns unless some evidence carries an image, video or URL `artifact`, or names an image file in its command or output. The orchestrate skill sends such a report back once, and a second miss goes to the closing report's Needs you.

## Consequences

Frontend and mobile engineers attach screenshots or live URLs. Non-screen files that happen to be `.tsx` may warn; the warning never changes the exit code.

## Gaps accepted

| gap | consequence if hit | accepted? | follow-up |
|-----|--------------------|-----------|-----------|
| The check sees that an artifact is named, not that it shows the right screen | a wrong screenshot passes | accepted | reviewer judgement |
| Read-only reviewers' layout findings are not checked | "ran no browser" reviews still pass lint | accepted | QA work in wave 3 |
