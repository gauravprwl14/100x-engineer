[← INDEX](INDEX.md)

# The readable layout

**In short:** set `"layout": "readable"` and the page explains itself in sentences first: a journey
whose every step says what happens and why, an outline in plain words with the code one click away,
the walkthrough as an article before it is an animation, and one map with one vocabulary. A page
with no `layout` key builds exactly as it always did, so the layout is put back by deleting one line.

## What changes

| | classic (no `layout`) | `"layout": "readable"` |
|---|---|---|
| journey | a title per step | the title, then `why`: what happens and why it matters, in plain words |
| outline | pseudocode with `# step 2, 3, 4` | one sentence per line (`says`), the code behind **Show the code**, a link named by the step's title |
| walkthrough | the animation, one step at a time, playing on load | **Read it** (every step as an article, evidence and code included) or **Watch it animate**; opens on Read, never autoplays |
| terms | a chip list; meanings after a click | the meanings open, under the map |
| map | as wide as its columns; may scroll sideways | redrawn with fewer columns until its text stays at least 9px at the page's width |
| sections | the same set for every subject | for a concept or plan, **Decision**, **Numbers** and **Reference** start closed; **Stress-test lenses** starts closed on every page |
| entry depth | one view | **Dual-Entry mode** in the hero: **New here (Full map)** (default at load) vs **Have context (Delta)** (compact `.delta-strip` + folds onboarding sections, opens delta sections) |
| visual focus | active boxes highlighted | **stepped visual focus**: active nodes/edges spotlighted and unchanged ones dimmed on `svg.map`, plus an interactive journey stepper below `svg.sysmap` |
| inline notes | caption text only | **inline callouts**: `step.callouts` pinned directly to nodes on `svg.map` and step cards; `sys-part.callout` shown in part cards and focused journey steps |
| micro-checks | heavy player only | **`checks`** (light ≤ 2, heavy unrestricted) render inline interactive **Predict / Reveal** cards in both light step cards and readable article steps |
| parts | a box with a one-line subtitle | a card per part or group you describe (`about`): click the box on the map, or open the list under the journey; a card can link to a page of its own |
| names | scenario nodes and the map may name one thing two ways | `flow check` rejects a node the map does not name the same way |

## Dual-Entry mode, stepped focus, callouts and micro-checks

- **Dual-Entry mode** (`"layout": "readable"` only; never rendered on classic pages): a segmented bar inside `header.hero` toggles between two reading depths:
  - **New here (Full map)** (`data-entry="full"`, default on load): preserves the full onboarding view and all existing readable/bench contracts; restores default section open/closed states (respecting concept/plan closed sections and keeping `evidence` and `lenses` closed).
  - **Have context (Delta)** (`data-entry="delta"`): reveals a compact delta strip inside `header.hero` (verdict/how/watch_out, worst issue + fix jump, chosen decision + deciding factor), folds onboarding sections (`system`, `before`, `outline`, `diagrams`, `numbers`, `evidence`, `reference`), and opens delta-focused sections (`walk`/`steps`, `visuals`, `issues`, `evolution`, `lenses`, `decision`) when present.
- **Stepped map focus**:
  - On `svg.map`, stepping highlights the step's active nodes and arrow edges and dims unchanged nodes/edges so changes stand out without scanning the whole diagram.
  - On `svg.sysmap` (when `system.journey` exists), an interactive journey stepper (`All steps`, `Prev`, `Step N / M`, `Next`) sits below the map. At load `All steps` is active (nothing dimmed); focusing step `n` spotlights that step's links, tags, endpoint parts and ancestor groups, dims unrelated parts, and displays step `n`'s title, `why` and endpoint `callout` notes directly below the stepper.
- **Inline callouts** (spatial contiguity):
  - `step.callouts` (1–3 `{node, text}`, `text` ≤ 100 chars): drawn as pills anchored to each target node on `svg.map` and as inline badges inside light step cards, heavy captions and readable steps (and inline in `explain.md`).
  - `sys-part.callout` (≤ 80 chars): shown in SVG `<title>`, inside the part's `about` card, in the focused journey step's callout strip and in `explain.md`, leaving map box sizes untouched.
- **Light & readable micro-prediction (`checks`)**:
  - `checks` works in `light` tier (≤ 2 checks; recommend 1 high-value prediction) as well as `heavy` (unrestricted).
  - In light step cards and readable article steps, `checks` renders an inline **Predict / Reveal** card before the outcome/changes (`explain.md` emits `> **Predict (step N):** <q> — *Answer:* <a>` on readable pages only, keeping classic `explain.md` untouched).

## Write it

1. **`why` on every journey step** (≤ 200 characters): what happens, then why a newcomer cares. Say
   it as you would to a colleague: "The service looks in the cache first: a fast store of copies, so
   most reads cost almost nothing." An analogy is welcome; an identifier is not (`getNote`, `a.b`).
2. **`says` on every outline line** (≤ 140 characters): the line as a sentence, not a restatement
   of the code ("Keep that copy in the cache for a while, so the next reader is quick").
3. **Name things once.** A scenario node's `label` is the map's name for it. Put the longer
   explanation in the part's `sub`, not in a second name.
4. **Numbers go through `{{name}}`** here as everywhere; `flow check` rejects a bare digit in
   `says` and `why`, and an identifier that is not a defined term.
5. **Add inline callouts and a micro-prediction where they sharpen recall.** Attach 1–3 short
   `step.callouts` to the nodes that matter at a surprising step, add a `sys-part.callout` for a
   part's one key gotcha, and add 1 (at most 2 in `light`) `checks` prediction at the pivotal step.
6. Keep what already worked: evidence on every claim (it sits behind the chips and **Show the
   code**), the terms table, the tier budgets.

## Go deeper: part cards and pages behind them

A map box can carry an `about` card; a card can open another explain page that is that part's own
story. Do this when a reader asks "how does *that* part work": write the part once on the overview,
then explain it in full on its own page, instead of growing one page without end.

```jsonc
// overview page, on the group or part
"about": { "does": "A program that reads video sites and finds the real file behind the player.",
           "takes": "One link", "gives": "The files on offer, then one finished file",
           "why": "Every site shows its video differently; this holds that knowledge.",
           "ev": ["y_loop"],                       // or "tag": "inferred"
           "open": { "page": "inside-the-extractor", "title": "Inside the extractor" } }

// inside-the-extractor/scenario.json, the deeper page
"parent": { "page": "omniget", "part": "engine", "title": "How OmniGet works" }
```

- A page is a folder holding `scenario.json`; `open.page` and `parent.page` are folder names, and
  the pages sit side by side (`explain/omniget/`, `explain/inside-the-extractor/`).
- The deeper page is a normal page with its own map and journey, usually one of the overview's
  parts drawn as the whole picture. Its first line links back to the card it came from.
- `100x flow links <folder>` checks that every card opens a page that exists and that each deeper
  page points back at the card that opens it. Run it after building a set of pages.
- Budget: light 8 cards, heavy 16. Write a card for the parts a reader will ask about, not all of them.
- `does` and `why` ≤ 160 characters, `takes` and `gives` ≤ 100; each card cites `ev` or is tagged
  `inferred`; prose rules (no bare numbers, no undefined identifiers) apply.

## Put it back

| if | do |
|---|---|
| one page reads worse | delete its `"layout"` line, rebuild: the classic page returns, byte for byte |
| the whole layout reads worse | `git revert -m 1 <merge commit>` of the PR that added it; commit `d2962a3` is the last build before it (tagged `explain-before-readable` on the machine that made it) |
| unsure which is better | build both and compare: `node tests/flow/bench-picture.mjs --cases tests/flow/system/bench-cases.json` |

## Proof, and what it does not prove

`bash tests/test_flow.sh` builds the same subject classic and readable and reads both in headless
Chrome: words of explanation readable with no click, words of code showing, bare step numbers,
whether the map scrolls sideways, the smallest text, and one sentence per journey step. A readable
page must explain at least twice as much without a click and must not scroll its map. A second
check builds every page already on a machine with the old and the new engine and compares
`explain.md` bytes and the rendered page; a page without `layout` must not differ.

It does **not** prove that a person understands faster. Those are measurable proxies. Give the
readable and classic pages to someone who has not seen the subject and ask three questions about
how it works; the page they answer faster and better is the better page.
