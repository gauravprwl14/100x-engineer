---
name: ui-guardrail
description: >
  Frontend UI task guardrail, before and after writing a page, screen, form, modal or flow: read the design contract, reuse existing components, name one primary action, force four states, check a real browser, then a fresh-context cold review.
---

# UI guardrail (stop slop upstream)

`ux-audit` finds UI/UX slop after it ships. This skill is the other half: the steps an agent
takes while building so less of it is written. Agents produce slop for four reasons, and each
step below answers one:

| root cause | what answers it |
|---|---|
| Statistical averaging: no design context, so the agent writes the average tutorial | rule 1: read the design contract first |
| Component amnesia: it invents a new Button because it never saw yours | rule 2: inventory before creating |
| Visual blindness: it never sees the rendered page | rule 6: a live browser pass |
| Sunk-cost bias: the author reviews its own choices | rule 7: a cold reviewer with no build context |

It adds no checklist the repo already has. Tokens, banned defaults and motion are
`design-craft`; states, reflow and touch targets are `ui-baseline`; ARIA, focus and contrast are
`accessibility`. This skill orders them and adds what none owns: component reuse, the single
primary action, plain-language labels, and the cold review.

## Trigger

**Fire when:** creating or changing a page, screen, form, modal, dashboard or user flow in a
web or mobile UI, including when a request says "build", "add a screen" or "make it look
better".

**Do not fire when:** the change has no visible UI; auditing an app that already exists
(`ux-audit`); choosing a theme or palette from scratch (`design-craft`, which rule 1 calls).

## Steps

| # | step |
|---|---|
| 1 | Pre-flight: run `100x ux_pattern resolve "<task>"` (loads archetype, cardinality rules, refs & `DESIGN.md` taste log) + `100x design_theme resolve`; list existing components & global pickers; write the two-line job (rule 3) |
| 2 | Build with existing components and tokens; every data view gets default, loading, empty and error |
| 3 | Run the three diff checkers (Verify) and fix what they flag |
| 4 | Open the screen in a real browser at 1440 and 375 px, Tab through it, force each state |
| 5 | Spawn the cold reviewer; fix blocker and major findings; then report done |

## Rules

1. Read the design contract and UX archetype before writing UI. Run
   `100x ux_pattern resolve "<task>"` to load the matching app archetype (agentic vs.
   traditional), cardinality/latency rules (e.g. chips vs. searchable combobox, desktop
   instant-apply vs. mobile staged Apply) and any `T1..T<n>` rules in `DESIGN.md`. Run
   `100x design_theme resolve --surface <surface>` for tokens; invent no hex value or size
   outside it. For a distinct brand, `100x design_theme deal` and write a `DESIGN.md`.
   *Enforced by:* `100x ux_pattern list` and `100x design_slop_check --only slop-token-drift-hex-sprawl` (advisory: it
   reports hex sprawl and exits 0)

2. Inventory components before creating one: query a connected component source (shadcn,
   Storybook or Figma MCP) if there is one, otherwise list the repo's component folders
   (`100x repo_map`). A new primitive needs a stated reason; reuse Buttons, Inputs, Modals,
   Tables and Badges that exist.
   *Enforced by:* review

3. State the job in two lines before writing markup: who uses this screen and its one primary
   action, and the worst mistake they could make here.
   *Enforced by:* convention

4. Hard floor, never shipped broken: one visually dominant primary action per view (the rest
   ghost, outline or in a "..." menu); default, loading, empty and error states; WCAG 2.2 AA
   contrast, visible focus and targets of 24x24 CSS px on the web (44x44 touch).
   *Enforced by:* `100x a11y_check` and `100x ui_baseline_check --only fetch-no-states` (the
   second is advisory); the one dominant primary action is review

5. Truthful plain-language copy, progressive disclosure and safe redesign previews: name
   each button for what the backend actually does ("Create invoice", "Stop waiting" on sync
   endpoints that keep running — never "Cancel" if work does not stop, never "API key
   required" when subscription auth is automatic); past five controls or 15 tags, fold into
   a drawer, popover or searchable combobox + applied-chips strip; ship any redesign of an
   existing screen behind a switchable side-by-side preview until sign-off.
   *Enforced by:* review (`100x ux_pattern show --modules progressive-disclosure,async-and-destructive`; `ux-audit` checks copy afterwards)

6. Look at the page before saying it works: render at 1440 and 375 px, confirm no horizontal
   scroll or clipped text, Tab through every control, check that a modal traps focus and closes
   on Escape, and force the loading, empty and error states. A browser MCP (Playwright, Chrome
   DevTools) does this; with none connected, say "not checked in a browser".
   *Enforced by:* `100x design_slop_check --url http://127.0.0.1:<port>` (overflow and contrast,
   checked at 390 px) when Chrome and a dev server run; 1440 px, keyboard and states are review

7. The builder never reviews itself. Spawn a fresh agent with no build context, give it the
   rendered screen and the code, and ask two things: what is this screen for and what would a
   first-time user do first (answer from the screen alone, before reading the code), then what
   could be removed or hidden without losing the job. Fix every finding that blocks the job or
   confuses a first-time user before reporting done; list the rest.
   *Enforced by:* convention

8. No banned defaults: purple or indigo gradients, glow halos, eyebrow kickers over every
   heading, cards inside cards, helper text that repeats its label, fabricated metrics.
   *Enforced by:* `100x design_slop_check --base origin/main` (covers the gradient, glow, eyebrow,
   nested-card and metric tells; repeated helper text is review)

## Verify

```bash
100x ux_pattern resolve "<task>"                # ~0.1s, archetype, cardinality rules & DESIGN.md taste log
100x design_slop_check --base origin/main       # ~0.3s, tokens and banned defaults in the diff
100x ui_baseline_check --base origin/main       # ~0.2s, fixed widths, zoom, missing states
100x a11y_check --base origin/main              # ~0.3s, names, labels, focus, contrast tells
```

These read source; none can see the rendered page. Rule 6 and rule 7 are the part that does.

## Failure modes

This skill rejects:

- **A new `Button2`.** A settings screen that styles its own button because the agent never
  listed `components/ui/` → rule 2.
- **Five blue buttons.** Save, Export, Archive, Share and Delete all filled, none a "..." menu
  entry → rule 4.
- **The blank flash.** A list that renders nothing while loading and nothing when empty → rule 4.
- **"Submit" on a payment form.** The user cannot tell what it will do or cost → rule 5.
- **Done without looking.** A modal that opens off-screen at 375 px, found by the user → rule 6.
- **The author's own review.** "I made it clearer" with the same confusing layout → rule 7.

## Scale

`solo` and up; it costs one reviewer agent per UI task, so skip rule 7 for a one-line copy or
colour fix and keep it for new screens and flows.

## Setup (once per project)

1. `DESIGN.md` in the repo root: colour tokens (primary, background, surface, border, text,
   danger), font family and weights, spacing scale, radius. Optional: with none, rule 1 falls
   back to the default for the surface. `100x design_theme deal` proposes three; or ask the
   agent to extract it from `tailwind.config` or the CSS variables.
2. Mention `ui-guardrail` in the project's `CLAUDE.md` or `AGENTS.md` so it fires on frontend work.
3. Connect a component source MCP and a browser MCP. This skill does not edit MCP settings;
   that is the owner's call.

## Sources

- Tiered quality gates and pre-flight discovery:
  `Nutlope/hallmark@04977e1:skills/hallmark/references/gates.md`.
- Banned defaults, tokens and viewport checks: `skills/design-craft/SKILL.md`; states and
  targets: `skills/ui-baseline/SKILL.md`; contrast and focus: `skills/accessibility/SKILL.md`.
- Cold reviewer questions: the stranger and minimalist tests in `skills/ux-audit/references/lenses.md`, shortened for one screen.
- Hick's law and progressive disclosure: Nielsen Norman Group,
  "Progressive Disclosure" (https://www.nngroup.com/articles/progressive-disclosure/).
- The four root causes, the step order and the reuse-first inventory rule: `SOURCE: original`.
- UX pattern registry, cardinality thresholds, truthful copy and switchable preview gate: `research/43-findings-product-manager-skill-eval.md`.
