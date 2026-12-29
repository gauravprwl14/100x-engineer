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
| Statistical averaging: no design context, so the agent writes the average tutorial | rule 1: read the design contract and its taste log; rule 3: a checked brief with references |
| Component amnesia: it invents a new Button because it never saw yours | rule 2: inventory before creating |
| Visual blindness: it never sees the rendered page | rule 6: a live browser pass |
| Sunk-cost bias: the author reviews its own choices | rule 7: a cold reviewer with no build context |
| Amnesia across sessions: the owner's last "no" is forgotten | rule 9: every rejection becomes a taste-log rule |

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
| 1 | Pre-flight: run `100x ux_pattern resolve "<task>"` (archetype, cardinality rules, refs & `DESIGN.md` taste log via `design_taste`) + `100x design_taste components <ui dir>`; write and check the brief (rule 3) |
| 2 | Build with existing components and tokens; every data view gets default, loading, empty and error |
| 3 | Run the three diff checkers (Verify) and fix what they flag |
| 4 | Open the screen in a real browser at 1440 and 375 px, Tab through it, force each state |
| 5 | Spawn the cold reviewer; fix blocker and major findings; report done with the why-this-change table (rule 7) |
| 6 | When the owner rejects a design, name the cause and log it (rule 9) |

## Rules

1. Read the design contract and UX archetype before writing UI. Run
   `100x ux_pattern resolve "<task>"` to load the matching app archetype (agentic vs.
   traditional), cardinality/latency rules (e.g. chips vs. searchable combobox, desktop
   instant-apply vs. mobile staged Apply) and reference apps; run `100x design_theme resolve
   --surface <surface>` for tokens (or `100x design_theme deal` for a distinct brand).
   `DESIGN.md`'s "Taste log" rules (`100x design_taste log show`) outrank defaults.
   *Enforced by:* `100x design_slop_check --only slop-token-drift-hex-sprawl` (advisory: it
   reports hex sprawl and exits 0); archetype choice is review

2. Inventory components before creating one: query a connected component source (shadcn,
   Storybook or Figma MCP) if there is one, otherwise list the repo's component folders
   (`100x repo_map`), then run `100x design_taste components <ui dir>`. A new primitive needs a
   stated reason; reuse Buttons, Inputs, Modals, Tables and Badges that exist, or the shared
   class (`btn-primary`) when the project styles by class.
   *Enforced by:* `100x design_taste components <ui dir> --strict --base origin/main` (exits 1
   when the change adds a second Button, a raw `<button>` beside a shared one, or one styled one
   by one; without `--base` it judges the whole folder)

3. Write a brief before markup (`100x design_taste brief new <file>`): who uses the screen, how
   often (first-time, occasional or daily), the one job, the worst mistake, the data at empty,
   typical and largest, a success signal, and three products or patterns that solve the same
   problem with what you take from each. Borrow how they solve it, never their look.
   *Enforced by:* `100x design_taste brief check <file>` (exits 1 on a missing or placeholder
   field, an unknown frequency, a missing data case, fewer than three references, or a
   reference that copies a look)

4. Hard floor, never shipped broken: one visually dominant primary action per view (the rest
   ghost, outline or in a "..." menu); default, loading, empty and error states; WCAG 2.2 AA
   contrast, visible focus and targets of 24x24 CSS px on the web (44x44 touch).
   *Enforced by:* `100x a11y_check` and `100x ui_baseline_check --only fetch-no-states` (the
   second is advisory); the one dominant primary action is review

5. Truthful plain-language copy, progressive disclosure and safe redesign previews: name
   each button for what the backend actually does ("Create invoice", "Stop waiting" on sync
   endpoints that keep running — never "Cancel" if work does not stop, never "API key
   required" when subscription auth is automatic); past five controls or 15 tags, fold into
   a drawer, popover or searchable combobox + applied-chips strip; for a daily user (the
   brief's frequency) keep density, shortcuts and bulk actions, never a wizard; ship any
   redesign of an existing screen behind a switchable side-by-side preview until sign-off.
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
   confuses a first-time user before reporting done; list the rest. The done report carries one
   row per visible change: change, the standard it serves (Nielsen H1 to H10, a WCAG criterion,
   a brief field or a taste-log id), and what got worse; a change with no standard is labelled
   styling.
   *Enforced by:* convention

8. No banned defaults: purple or indigo gradients, glow halos, eyebrow kickers over every
   heading, cards inside cards, helper text that repeats its label, fabricated metrics.
   *Enforced by:* `100x design_slop_check --base origin/main` (covers the gradient, glow, eyebrow,
   nested-card and metric tells; repeated helper text is review)

9. When the owner rejects a design, ask one question that names the cause (layout, density,
   colour, type, copy, flow, or a mismatch with the existing app) unless they already said it,
   then write it as a general rule: `100x design_taste log add --rule "<do or don't>" --why
   "<their words>"`. Before a new UI task in a project with past sessions, run `100x
   design_taste log mine --mention <project name> --loose --since <date of the newest logged
   rule>` and read what it lists (it says how many it cut; raise `--limit` for the rest): owners give
   feedback from parent folders and other repos, and most of it is a standard ("show me a mock
   first"), not a complaint. Log the ones that recur.
   *Enforced by:* `100x design_taste log check` (exits 1 on an empty field, a repeated id or a
   near-duplicate rule); asking and logging is convention

## Verify

```bash
100x ux_pattern resolve "<task>"                # ~0.1s, archetype, cardinality rules & DESIGN.md taste log
100x design_slop_check --base origin/main       # ~0.3s, tokens and banned defaults in the diff
100x ui_baseline_check --base origin/main       # ~0.2s, fixed widths, zoom, missing states
100x a11y_check --base origin/main              # ~0.3s, names, labels, focus, contrast tells
100x design_taste brief check <brief.md>        # ~0.1s, the brief is filled, with references
100x design_taste components <ui dir> --strict --base origin/main  # ~0.3s, no new second Button or one-off button
100x design_taste log check                     # ~0.1s, the taste log is well formed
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
- **The adjective brief.** "Modern, clean, not cluttered" and no user, job or largest data case;
  the tag picker then works for 8 tags and drowns at 300 → rule 3.
- **The wizard for a daily task.** Five steps for something an operator does 40 times a day → rule 5.
- **The forgotten no.** The owner said "filters must stay visible" last week; this week's list
  scrolls them away again → rule 9.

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
- Wizards for infrequent, novice tasks rather than frequent ones: Nielsen Norman Group,
  "Wizards: Definition and Design Recommendations" (https://www.nngroup.com/articles/wizards/).
- The four root causes, the step order and the reuse-first inventory rule: `SOURCE: original`.
- The brief fields, the taste log, rejection mining and `scripts/design_taste.py`:
  `SOURCE: original`; detection and false-positive cases in `tests/test_design_taste.sh`.
- UX pattern registry, cardinality thresholds, truthful copy and switchable preview gate:
  `research/43-findings-product-manager-skill-eval.md`.
