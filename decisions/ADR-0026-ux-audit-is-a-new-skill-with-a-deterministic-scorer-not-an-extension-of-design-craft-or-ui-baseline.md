# ADR-0026: ux-audit is a new skill with a deterministic scorer, not an extension of design-craft or ui-baseline

```json meta
{
  "id": "ADR-0026",
  "title": "ux-audit is a new skill with a deterministic scorer, not an extension of design-craft or ui-baseline",
  "status": "accepted",
  "date": "2026-12-27",
  "decided_by": "claude",
  "tags": ["ux-audit"],
  "affects": ["skills/ux-audit/**", "scripts/ux_audit.py", "scripts/data/ux_preview_shell.html"],
  "commit": "368b972",
  "assumptions": [
    {
      "id": "A1",
      "claim": "No existing skill audits a whole built app across screens; design-craft builds, ui-baseline and accessibility act per screen or diff.",
      "verify": "! grep -rliE 'nielsen|health score|whole-app' skills/design-craft/SKILL.md skills/ui-baseline/SKILL.md skills/accessibility/SKILL.md",
      "revisit_when": "one of those skills gains a cross-screen audit procedure",
      "confidence": "high"
    },
    {
      "id": "A2",
      "claim": "The tool needs only the Python standard library; the preview needs no CDN.",
      "verify": "! grep -nE '^(import|from) (requests|yaml|jinja2|bs4)' scripts/ux_audit.py",
      "revisit_when": "a fragment format richer than allowlisted HTML is wanted",
      "confidence": "high"
    }
  ],
  "options": [
    {
      "name": "Extend design-craft with an audit mode",
      "fit": "fail",
      "chosen": false,
      "why_not": "design-craft is a builder-side router with a diff-scoped checker; an audit needs a map, five agents, verdicts and a score, which would push it past the 250-line skill cap and mix two jobs."
    },
    {
      "name": "Paste the 6-thread prompt as a slash command",
      "fit": "fail",
      "chosen": false,
      "why_not": "Prompt text is not falsifiable: nothing stops an invented line number, a vague fix or a score that changes on re-run, and it hard-codes one app."
    },
    {
      "name": "New skill plus a stdlib checker, scorer and preview builder",
      "fit": "pass",
      "chosen": true,
      "why": "Agents stay free to judge, while evidence, scoring and the preview's safety are checked by code that the repo's tests can fail."
    }
  ],
  "supersedes": null,
  "revisit_by": null
}
```

## Context

The request was a 6-thread UI/UX audit prompt for one application, to be made reusable across any app inside the 100x plugin. The plugin already has `design-craft` (builds, slop checker), `ui-baseline` and `accessibility` (per screen or diff), but nothing that audits a built product across screens, resolves disagreement between reviewers, or yields a comparable health score.

## Options considered

### Extend design-craft with an audit mode
Rejected: different job (building versus auditing) and it would breach the skill size cap.

### Paste the 6-thread prompt as a slash command
Rejected: unfalsifiable output and single-app wording; the prompt's own risks (confident invention, forced "10x" wins, an unreproducible 0-10 score, a Defender that sees no evidence) have no check.

### New skill plus a stdlib checker, scorer and preview builder
Chosen. Agents write data per lens; `ux_audit` rejects unevidenced or vague findings, refuses a WCAG failure rejected as subjective, scores with a fixed formula (S1 0.25, S2 1, S3 3, S4 8 points per audited screen, half-score at 2 points per screen, area cap 4.0 on a catastrophe) and builds the preview from allowlisted markup under a CSP.

## Decision

Add `skills/ux-audit/` and `scripts/ux_audit.py`, reusing the existing a11y, ui-baseline and slop checkers as a first pass. The deciding factor is that the failure modes of an LLM audit are checkable by a program.

## Consequences

Easy: the same findings always score the same, so a scheduled run gives a trend; any stack works because the map is data. Hard: the score weights and the 80% coverage mark are `SOURCE: original` and may need tuning from real audits; the lens briefs still depend on agents following them (blindness is by spawning, not enforced).

## Gaps accepted

| gap | consequence if hit | accepted? | follow-up |
|-----|--------------------|-----------|-----------|
| The skill was exercised only on a fixture, not by real lens agents on a real app | Brief wording may need tuning on first use | accepted, first real run is the test | run it on one app and record the result |
| Computed contrast and focus order need a rendered page; a source-only audit grades them `inferred` | Some WCAG failures are missed | accepted, not planned | render evidence kind exists for screenshots |
| `<root>/ux-audits/` has no generated INDEX.md or `index` subcommand, so scheduled runs pile up unlisted | Folders are found by listing the directory; slugs carry the date | accepted | add an `index` subcommand when a second audit of one app exists |
| `verified` tool evidence must cite a saved output file, but the tool itself is not re-run | A faked output file passes `check` | accepted, a reviewer opens the file | re-run cited commands in `check` if abuse is seen |
| No dedicated `ux-auditor` agent file; lenses run as general-purpose agents with a brief | AP-ROLE-MISSING counts accumulate | accepted | propose an agent if the role is missing in 3 runs |
