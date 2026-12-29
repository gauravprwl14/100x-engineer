# ADR-0028: taste loop adds a checked brief, a taste log in DESIGN.md and a component inventory to ui-guardrail, as one stdlib tool

```json meta
{
  "id": "ADR-0028",
  "title": "taste loop adds a checked brief, a taste log in DESIGN.md and a component inventory to ui-guardrail, as one stdlib tool",
  "status": "accepted",
  "date": "2026-12-28",
  "decided_by": "claude",
  "tags": [
    "ux-audit",
    "design"
  ],
  "affects": [
    "scripts/design_taste.py",
    "skills/ui-guardrail/**",
    "skills/design-craft/scripts/theme_deal.py"
  ],
  "commit": "d373a7e",
  "assumptions": [
    {
      "id": "A1",
      "claim": "ui-guardrail already reads DESIGN.md first, so a taste log kept inside DESIGN.md is read without a new step.",
      "verify": "grep -q 'DESIGN.md' skills/ui-guardrail/SKILL.md && grep -q 'Taste log' skills/ui-guardrail/SKILL.md",
      "revisit_when": "ui-guardrail stops reading DESIGN.md, or projects keep design rules elsewhere",
      "confidence": "high"
    },
    {
      "id": "A2",
      "claim": "Session transcripts keep the person's typed prompts with a cwd, so design rejections can be mined per project.",
      "verify": "bash tests/test_design_taste.sh",
      "revisit_when": "the transcript format drops cwd or user text",
      "confidence": "medium"
    },
    {
      "id": "A3",
      "claim": "The owner's design rejections are mostly vague ('didn't like the UI', 'very bad design'), so the agent must ask for the cause before a rule can be logged.",
      "verify": null,
      "revisit_when": "mined rejections usually already name a cause (checked by hand: read the `log mine --json` items and count those that name a cause)",
      "confidence": "medium"
    }
  ],
  "options": [
    {
      "name": "Save the playbook's design prompts as a prompt library",
      "fit": "fail",
      "chosen": false,
      "why_not": "Nothing checks a pasted prompt and nothing remembers a rejection, so the same slop returns next session."
    },
    {
      "name": "A separate MCP server that inventories components and scores taste",
      "fit": "fail",
      "chosen": false,
      "why_not": "Breaks the stdlib-only rule (AGENTS.md rule 12), duplicates shadcn and Storybook MCPs, and still gives the agent no brief or memory."
    },
    {
      "name": "Three new skills (brief, taste log, component inventory)",
      "fit": "pass",
      "chosen": false,
      "why_not": "Three more skills for the model to pick, when field data shows it rarely picks skills unprompted (research 39 F8); all three belong to the build-time steps ui-guardrail already orders."
    },
    {
      "name": "One stdlib tool, design_taste, wired into ui-guardrail and design-craft",
      "fit": "pass",
      "chosen": true,
      "why": "Turns ui-guardrail rules 2 and 3 from review and convention into checks, and adds memory of rejections, without a new skill or dependency."
    }
  ],
  "supersedes": null,
  "revisit_by": null
}
```
## Context

A review of an external UX prompt playbook (27 to 28 December 2026) found that 100x already covered most of its design prompts (ux-audit, ui-guardrail) but missed the habits that give a designer taste: a written brief with references, several directions, and memory of what the owner rejected. ui-guardrail's brief (rule 3) was a convention and its component reuse (rule 2) was review only. Running a first version on the owner's three apps found a shared Button skipped in 29 files of one site and 187 buttons styled one by one in another, and mining the owner's prompts found rejections that name no cause.

## Options considered

### Option A — prompt library
Rejected: no checks, no memory.

### Option B — a taste MCP server
Rejected: new dependency; misses the brief and memory gap.

### Option C — three new skills
Rejected: routing cost; the steps belong in ui-guardrail.

### Option D — one stdlib tool wired into ui-guardrail
Chosen.

## Decision

`scripts/design_taste.py` with `brief new|check`, `log add|show|check|mine` and `components`. The taste log is a table inside DESIGN.md so the step that already reads DESIGN.md reads it. ui-guardrail rule 2 and rule 3 now name a command; rule 9 makes the agent ask for the cause of a rejection and log it.

Review of PR 54 tightened four choices. `log add` refuses when there is no DESIGN.md, because a file holding only the log makes `design_theme resolve` drop the default theme; `design_theme init --force` carries an existing Taste log into the new file. `components --strict --base <ref>` fails only on files the change touched, like the sibling checkers, and a duplicate means the same component name in two files (Button and Button2), not two members of a family (Button and IconButton). `log mine --mention` counts a session only when the person typed the name, the assistant's prose names it or it ran in a folder named after it, never tool output or injected listings.

## Consequences

Easy: a brief and a component check run in under a second, and every logged rule reaches the next UI task through DESIGN.md. Hard: the miner is keyword-based, so it shows candidates, not rules; a person or agent still writes each rule. A DESIGN.md that grows a long log needs pruning by `log check`'s near-duplicate test and by hand.

## Gaps accepted

| gap | consequence if hit | accepted? | follow-up |
|-----|--------------------|-----------|-----------|
| Three-directions comparison page | agent still offers one design by default | accepted, not in this change | reuse the ux-audit preview shell later |
| Mobile-native component inventory (SwiftUI, Compose) | the inventory sees only tsx, jsx, vue and svelte | accepted, not planned | add when a native project asks |
| The miner reads English keywords only | rejections typed in Japanese are missed | accepted | extend the keyword list when needed |
| Whether the loop improves designs | measured 2026-12-28: +0.75 of 10 over placebo, p = 0.375 over 24 runs, so not shown yet; every arm followed the taste log, but no arm ran without one, so the log's own effect is not measured | no | `research/41-findings-taste-loop-bench.md`; rerun with more runs per arm before claiming a gain |
| Feedback typed outside the project folder | `log mine --mention --loose` finds 25 of 53 known corrections in 99 candidates, about 1 useful line in 4 | no | `research/41-findings-taste-loop-bench.md` |
