---
name: ux-audit
description: >
  Whole-app UI/UX audit, usability review, app health score, AI-slop and confusing-flow sweep across every screen: five blind lenses, a Defender, a scored ranked fix list, and a
  before/after preview page. Not for one diff (→ ui-baseline).
---

# UX audit (whole app, any stack)

A single pass over one screen finds typos in the spacing. What hurts users lives between
screens: the same action named three ways, a primary button nobody can find, a flow with two
pages too many. This skill audits the whole product with five independent lenses, has a sixth
agent try to kill the findings, and turns what survives into a health score, a ranked fix list
and a clickable before/after page. Agents write only evidence-backed data; `100x ux_audit`
checks it against the code and does the arithmetic, so the same findings always score the same.

It audits an app that exists. Building one is `design-craft`; per-screen engineering defaults
are `ui-baseline`; per-component ARIA is `accessibility`. This skill runs their checkers as a
cheap first pass and spends agent effort only on what a regex cannot judge.

## Trigger

**Fire when:** asked to audit, review or health-check an app's UI/UX end to end; "is this
confusing", "score our UX", "find the AI slop", "what should we cut", "usability review";
before a redesign, and on a schedule to track a score over time.

**Do not fire when:** reviewing one diff or one component (`diff-review`, `ui-baseline`,
`accessibility`); picking a theme or building a page (`design-craft`); the surface has no user
interface (API, library, worker).

## Procedure

```mermaid
flowchart TD
    A["0 Map: screens, flows, shared parts"] --> B["pre-pass: a11y, ui-baseline, slop checkers"]
    B --> C["1 Five lenses in parallel, blind to each other"]
    C --> D["2 Defender rules on every finding"]
    D --> E["ux_audit check, then score"]
    E --> F["3 report.md: scorecard + ranked fixes F1..Fn"]
    F --> G["4 preview.json, then ux_audit preview"]
    G --> H["ask: which fixes to ship"]
```

| # | step |
|---|---|
| 0 | `100x ux_audit new <slug>`. Fill `map.json` from the router, layout shells, menus and shared components (`100x repo_map`, `codebase-comprehension`); other stacks: the navigation graph, storyboards or a crawl. List every screen, every journey a user takes, and where shared parts live. `100x ux_audit map <dir> --mermaid` prints the flow map; show it. More than ~25 screens: mark some `audited: false` and shard by journey, one run per shard |
| pre | Whole-tree first pass, `E=$(git commit-tree "$(git hash-object -t tree /dev/null)" -m empty </dev/null)` (an empty base commit, so every file counts as changed; it leaves one unreferenced object) then `100x a11y_check --base $E`, `100x ui_baseline_check --base $E`, and `100x design_slop_check --files <ui dir>`. Drop hits under `ux-audits/` (earlier audits' generated previews) and pass the rest to the lenses: they confirm or drop each hit instead of rediscovering it |
| 1 | Spawn the five lens agents in one message, each with its brief from `references/lenses.md`, the map, the pre-pass output and nothing else. Each writes only `findings/<lens>.json` |
| 2 | After all five finish, one Defender agent reads all of them and writes `verdicts.json` (brief in `references/lenses.md`) |
| 3 | `100x ux_audit check <dir>`: send each error back to the agent that wrote it (two fix rounds), then `100x ux_audit score <dir>` writes `report.md` and `report.json`. Open the report; do not retype it |
| 4 | Pick the 3 to 5 screens behind the top fixes. Write `preview.json` (rebuild each Before from the real screen, `references/schema.md`), `100x ux_audit preview <dir>`, and give the user the file path. Ask which F-numbers to ship. Production source stays untouched until they answer |

## Rules

1. Every finding cites evidence that exists: a real file and lines with a quote copied from
   within 3 lines of the cited ones, a file in the audit folder, or a tool's printed output. A
   catastrophe (severity 4) needs verified evidence.
   *Enforced by:* `100x ux_audit check <dir>` (exits 1 on an invented line, absent quote, path
   outside the repo, or inferred-only severity 4)

2. A finding names its standard (Nielsen H1 to H10, `WCAG 2.2 SC x.y.z`, or a named
   comprehension, cognitive-load, slop or flow blocker) and a concrete solution: the exact
   layout change or replacement copy, never "consider" or "improve".
   *Enforced by:* `100x ux_audit check <dir>`

3. Lenses are blind: each reads the map and pre-pass, writes its own file, and sees no other
   lens's findings until the Defender runs. A lens with nothing to report says why, in writing.
   *Enforced by:* `100x ux_audit check <dir>` (a missing lens file or an empty one with no
   `none_found_reason` fails); the blindness itself is by spawning, see rule 9

4. The friction lens reports structural wins only, with step counts it took from the flow map
   (the check needs whole numbers with fewer steps after than before, so the count is review);
   obvious tips (tooltips, spacing, padding, colour) are refused.
   *Enforced by:* `100x ux_audit check <dir>`

5. The Defender rules on every finding. It cannot reject a WCAG failure as subjective; a
   false-positive verdict, and any rejection or downgrade of a WCAG finding other than
   defended-legal, needs counter-evidence; trust, legal, safety and accessibility elements it
   defends are listed in the report, not deleted.
   *Enforced by:* `100x ux_audit check <dir>`

6. The health score comes from the tool, never from an agent's impression: weighted findings
   per audited screen, a cap for catastrophes, and a provisional mark under 80% coverage.
   Re-scoring the same files gives byte-identical `report.json`.
   *Enforced by:* `bash "$(100x root)/tests/test_ux_audit.sh"`

7. The preview is allowlisted static markup plus the shell's `data-*` hooks (no script, handler,
   external URL, svg or iframe). The Python check is a first filter; the controls that hold are
   the CSP (blocks inline handlers and any load outside `data:`) and the shell re-parsing every
   fragment with the browser's own parser and dropping what the allowlist does not name. It has all four After
   states, every pin anchored to an element that exists, and each Before names the real file it
   was rebuilt from.
   *Enforced by:* `100x ux_audit preview <dir>`; that the Before matches the real screen is
   review (a warning fires when none of its text appears in the named file)

8. No production source changes until the user picks fixes from the numbered list. The audit
   writes only under the audit folder; `preview --out` may create a new `.html` file anywhere in
   the repository (never through a symlink, never over an existing file; only the default
   preview in the audit folder is rewritten on a re-run) and nothing else, and `new` refuses an
   existing audit.
   *Enforced by:* `100x ux_audit preview --out` and `new` (exit 2); writes also go through
   `_paths.safe_write_text`, which refuses a path outside the repository

9. The five lenses are spawned in one message and not given each other's files; the Defender
   is spawned after, never the same agent as a lens.
   *Enforced by:* convention

## Verify

```bash
100x ux_audit check <dir>                       # ~0.2s, map + five lenses + verdicts (+ preview)
100x ux_audit score <dir> --fail-under 6        # exits 1 when any area scores under 6: a CI gate
100x ux_audit preview <dir> --out <file>        # builds the page; open it in a browser
bash "$(100x root)/tests/test_ux_audit.sh"      # ~10s, this tool's own regression suite
```

A scheduled run diffs `report.json` against the last one; the five area scores are the trend.
Open the preview in a browser and click through it before saying it works: `check` proves the
markup is safe and complete, not that it looks right.

## Failure modes

This skill rejects:

- **Confident invention.** "Checkout button has no label, `Checkout.tsx:412`" where the file
  has 90 lines, or the quote is not there → rule 1.
- **The vague audit.** "Improve the navigation" or "consider clearer labels" with no word-for-word
  replacement → rule 2.
- **The forced 10x.** Told a hidden win exists, the agent produces "add tooltips" or "increase
  spacing" → rule 4; an honest "none found" is accepted.
- **A Defender that agrees with everything.** A verdict with no reason, a finding left unruled,
  or a contrast failure dismissed as taste → rule 5.
- **A score nobody can reproduce.** "Navigation 7/10" from a vibe that moves on re-run → rule 6.
- **A preview that lies or bites.** A script or `onerror` pulled in from audited content, a
  Before with no tie to its source, or a pin on an element that is not there → rule 7.
- **Fixing while auditing.** Source edits before the user chose → rule 8.

## Scale

`small-team (2-10)` and up for a first audit; `org (10+)` for the scheduled trend. A solo
project with under five screens is cheaper to review by hand with `ui-baseline`.

## Sources

- Nielsen's ten usability heuristics and severity scale (0 to 4): Nielsen Norman Group,
  "10 Usability Heuristics for User Interface Design" and "Severity Ratings for Usability
  Problems" (https://www.nngroup.com/articles/ten-usability-heuristics/,
  https://www.nngroup.com/articles/how-to-rate-the-severity-of-usability-problems/).
- WCAG 2.2, W3C Recommendation 12 December 2024 (https://www.w3.org/TR/WCAG22/): SC 1.4.3,
  1.4.10, 1.4.11, 2.1.1, 2.4.7, 2.5.8 (24 by 24 CSS px); 44 pt and 48 dp are the Apple and
  Android guidance cited in `skills/ui-baseline/SKILL.md`.
- Hick's law and progressive disclosure as the cognitive-load tests: Nielsen Norman Group,
  "Progressive Disclosure" (https://www.nngroup.com/articles/progressive-disclosure/).
- Generator tells and the deterministic slop checker: `skills/design-craft/SKILL.md`.
- Independent lenses, adversarial filter, the evidence requirement, the area-score formula and
  its weights, and `scripts/ux_audit.py`: `SOURCE: original`; false-positive and rejection
  controls in `tests/test_ux_audit.sh`.
