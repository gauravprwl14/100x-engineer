# ADR-0027: ui-guardrail reuses design-craft, ui-baseline and ux-audit instead of copying a pasted guardrail skill

```json meta
{
  "id": "ADR-0027",
  "title": "ui-guardrail reuses design-craft, ui-baseline and ux-audit instead of copying a pasted guardrail skill",
  "status": "accepted",
  "date": "2026-12-27",
  "decided_by": "claude",
  "tags": ["ux-audit"],
  "affects": ["skills/ui-guardrail/**"],
  "commit": "cfb2d65",
  "assumptions": [
    {
      "id": "A1",
      "claim": "design-craft already owns the design contract, banned defaults and the viewport sweep; ui-baseline owns the four states.",
      "verify": "grep -q 'DESIGN.md' skills/design-craft/SKILL.md && grep -q 'loading, empty, error' skills/ui-baseline/SKILL.md",
      "revisit_when": "either skill drops those rules",
      "confidence": "high"
    }
  ],
  "options": [
    {
      "name": "Save the pasted ui-ux-guardrail skill as written",
      "fit": "fail",
      "chosen": false,
      "why_not": "About two thirds of it restates rules design-craft, ui-baseline and accessibility already enforce with commands, so the two copies would drift."
    },
    {
      "name": "Skip it; ux-audit after the fact is enough",
      "fit": "fail",
      "chosen": false,
      "why_not": "An audit finds slop only after it is written; component amnesia and self-review bias happen at build time and nothing here covers them."
    },
    {
      "name": "A thin skill that orders the existing checks and adds only reuse, one primary action, plain copy and a cold review",
      "fit": "pass",
      "chosen": true,
      "why": "Adds the four missing steps without a second copy of any rule."
    }
  ],
  "supersedes": null,
  "revisit_by": null
}
```

## Context

A pasted proposal (written by another model, not verified) argued that auditing treats symptoms and that four root causes, statistical averaging, component amnesia, visual blindness and sunk-cost bias, need a build-time guardrail. The causes are plausible and three map to rules this repo already has evidence for; the fourth (self-review bias) is a stated mechanism, not measured here.

## Options considered

### Save the pasted skill as written
Rejected: duplicates enforced rules and would drift.

### Skip it
Rejected: leaves reuse and cold review unowned.

### A thin ordering skill
Chosen.

## Decision

Add `skills/ui-guardrail/` with eight rules, five of them enforced by existing commands. The deciding factor is that reuse beats a second copy.

## Consequences

Easy: one place says what to do before and after writing UI. Hard: component reuse (rule 2) and plain-language copy (rule 5) are review-only, and the cold review costs an agent per new screen.

## Gaps accepted

| gap | consequence if hit | accepted? | follow-up |
|-----|--------------------|-----------|-----------|
| Whether the skill reduces slop in real builds is not measured | The skill may add steps without effect | accepted, first measurement via a later `ux-audit` score on the same app | compare scores before and after adoption |
| MCP servers (component source, browser) are described, not wired | Rule 2 and rule 6 degrade to a repo scan and a "not checked in a browser" note | accepted, MCP settings are the owner's call | user connects them |
