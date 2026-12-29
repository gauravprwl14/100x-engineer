---
name: artifact-craft
description: >
  Make a page or artifact, explain something visually, show options, write a plan page: answer
  first, copyable accessible HTML parts, checked before publishing. Not for a PR walkthrough
  (→ explain), app UI (→ design-craft), study guides (→ learn:guide).
---

# Artifact craft

A page someone will read is judged by whether they get the answer and can act on it. This
skill gives the order of a page, parts to copy, and a check for the defects a program can see.

## Trigger

**Fire when:** the user asks to make a page or artifact, explain something visually, show
options side by side, or put a plan, report or decision on a page.

**Do not fire when:** the request is a step-by-step walkthrough of a PR, system or concept
(→ `explain`); the page is product UI, a landing page or a theme (→ `design-craft`); the output
is a study guide or cheat sheet from a document (→ `learn:guide`); it is one diagram
(→ `diagramming`); or a chat reply is enough.

## Order of a page

| # | part | job | kit.html |
|---|---|---|---|
| 1 | answer block | the verdict in one or two plain sentences | `.answer` |
| 2 | key-number tiles | the few numbers that support it, with units | `.tiles` |
| 3 | sticky section nav | jump around a long page | `nav` |
| 4 | option switcher | one option at a time, one marked Recommended, all compared in a table | `[data-switch=option]` |
| 5 | stepper over one named case | follow one real example end to end | `[data-stepper]` |
| 6 | before/after toggle | what changes | `[data-switch=view]` |
| 7 | predict-then-reveal | the reader commits to a guess first | `details` |
| 8 | term tooltip | define a word where it first appears | `.term` |

Copy the parts you need from [assets/kit.html](assets/kit.html) with their CSS and script.
Take only the parts that carry content; most pages need three or four. For conceptual
diagrams, infographics, or comparison visuals on the page, pick a spatial metaphor (60/40
geometry-to-text, direct inline chart labels instead of legends, zero decorative boxes)
from `skills/design-craft/references/visuals.md`.

## Rules

1. Put the answer in a short paragraph before the first section.
   *Enforced by:* `100x artifact_check <page>.html` (`lead`)

2. Keep each paragraph and list item to 90 words or fewer; give a page over about 1500 words
   in-page navigation.
   *Enforced by:* `100x artifact_check <page>.html` (`long-paragraph`, `nav`)

3. Replace all sample and template text, including the kit's refund example.
   *Enforced by:* `100x artifact_check <page>.html` (`template-text`); the refund example is review

4. Define a term before using it. A project lists its terms under `artifact_glossary` in
   `.100x.json`; lists in parent folders are added together.
   *Enforced by:* `100x artifact_check <page>.html` (`undefined-term`)

5. Every conclusion is visible without clicking: a control never holds the only copy of a
   fact a reader needs. Predict-then-reveal hides its answer on purpose.
   *Enforced by:* review — open the page with JavaScript off

6. Keep the kit's accessibility: real buttons and links, visible focus, `aria-pressed` on
   toggles, motion only under `prefers-reduced-motion: no-preference`, both colour themes,
   no sideways page scroll at 360px.
   *Enforced by:* review — keyboard pass, dark mode, 360px window

7. Mark exactly one option Recommended, with its reason, and give every option's downside.
   *Enforced by:* review

## Verify

```bash
100x artifact_check <page>.html                      # warnings to read; exits 0 (~0.1s)
bash "$(100x root)/tests/test_artifact_check.sh"     # the checker and the kit (~3s)
```

`artifact_check` warns and never blocks, so read its output. With the plugin installed, a
`PreToolUse` hook adds the same warnings when an MCP tool named `publish_version`,
`publish_files` or `edit_version` is called; for an edit it sees only the new text. It does
not run for other publishing tools.

## Failure modes

This skill rejects:

- **The build-up.** Background, method and history first, verdict at the bottom → rule 1.
- **The wall.** A 150-word paragraph under a heading → rule 2.
- **The unfilled template.** "Heading / A line of text / Button" published as it was → rule 3.
- **Jargon first.** "The DLQ is growing" before anyone said what a DLQ is → rule 4.
- **The page that is blank until clicked**, or tabs that hide the only copy of a risk → rule 5.

**Honest limitations:** the checker reads structure, not meaning. A page with no warnings can
still be unclear, wrong or ugly, and markup built by script is not seen.

## Scale

`solo` and up; it pays off whenever someone other than the author reads the page.

## Sources

- Page order, the eight parts, the 90-word and 1500-word limits: SOURCE: original.
- Spatial-metaphor visual grammar and inline-labeled chart guidance: `skills/design-craft/references/visuals.md` (`research/42-findings-universal-anti-slop-bench.md`).
- Toggle buttons with `aria-pressed`: https://www.w3.org/WAI/ARIA/apg/patterns/button/
- Dismissible hover and focus content (tooltip closes on Escape): WCAG 2.2 success criterion
  1.4.13, https://www.w3.org/TR/WCAG22/#content-on-hover-or-focus
- `PreToolUse` matchers and MCP tool names: https://code.claude.com/docs/en/hooks.md
