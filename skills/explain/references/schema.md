[← INDEX](INDEX.md)

# scenario.json, schema 1

The one file the agent writes. `100x flow check` validates it, `100x flow reduce` replays it,
`100x flow build` renders it. Actions and the reducer are `actions.md`; a worked file is
`../assets/examples/stale-writeback.json`. Every object rejects unknown keys (with a
did-you-mean); "Text" is a string or `{"en": "…", "ja"?: "…"}`.

## Contents

| section | answers | size |
|---|---|---|
| [Top level](#top-level) | which keys exist, which are required, which are heavy-only | ~25 lines |
| [Context, vocabulary, outline](#context-vocabulary-outline) | how the page answers in three lines (`tldr`), says what the PR does, defines its words and sketches the code | ~45 lines |
| [System map](#system-map) | how groups, parts, labelled links and a numbered journey are written, and what the page draws from them | ~45 lines |
| [Diagrams](#diagrams) | how a mermaid diagram, mind map included, is written, cited and checked | ~25 lines |
| [Code reference](#code-reference) | how a page lists every function in the files behind it, read from the code | ~20 lines |
| [Nodes, numbers, evidence](#nodes-numbers-evidence) | how boxes, tagged numbers and checkable evidence are written | ~45 lines |
| [Scenarios and steps](#scenarios-and-steps) | how a timeline, an issue and its origin, a fix branch, a step's `expect`, `code` and `callouts` are written | ~55 lines |
| [Visual aids, evolution, lenses](#visual-aids-evolution-lenses) | how `visual_aids`, strictly opt-in `evolution` (`v1 -> v2 -> v3`) and collapsible `lenses` are written | ~55 lines |
| [Decision, checks, compare](#decision-checks-compare) | how the trade-off card, light/heavy `checks` and heavy `compare` are written | ~20 lines |
| [Rules check enforces](#rules-check-enforces) | every finding `flow check` can raise, working-memory `NOTE`s, and the light/heavy budgets | ~70 lines |
| [Build contract](#build-contract) | `flow new --evolution`, what `flow build` reads and writes, shell tokens, escaping, snippets, ready signal, and the exact `explain.md` section order | ~50 lines |

## Top level

| key | req | type | notes |
|---|---|---|---|
| `schema` | yes | `1` | anything else exits 2 |
| `title` | yes | Text | |
| `subject` | yes | object | `kind` (`pr`\|`concept`\|`plan`, req), `lede` (Text, req), `repo`, `sha`, `base` (hex 7-40), `pr` (int). `kind: pr` requires `sha` |
| `nodes` | yes | list | ≥ 1 |
| `scenarios` | yes | list | ≥ 1 |
| `tier` | no | `light`\|`heavy` | default `light`; `--tier` overrides |
| `numbers` | no | object | name → number |
| `evidence` | no | object | id → evidence |
| `initial` | no | object | `stores` / `caches`: node id → {key: value}; the state before step 0 of every root scenario |
| `decision` | no | object | the trade-off card |
| `checks` | no | list | predict-before-reveal prompts (light ≤ 2, heavy unrestricted) |
| `compare` | heavy | list | scenario ids drawn on one clock |
| `visual_aids` | no | list (light ≤ 3, heavy ≤ 6) | cognitive visual mental-model cards (`analogy`, `contrast`, `cards`); see [Visual aids, evolution, lenses](#visual-aids-evolution-lenses) |
| `evolution` | no | object (light 2–3, heavy 2–4 stages) | strictly opt-in `v1 -> v2 -> v3` solution ladder ONLY when the user explicitly asks; omitted by default (`flow new --evolution`) |
| `lenses` | no | list (light ≤ 4, heavy ≤ 6) | optional collapsible real-world stress-test lenses (closed by default in HTML) |
| `context` | pr | object | what the PR does for a user and what it covers; required when `subject.kind` is `pr` |
| `tldr` | no | object | the three-line answer at the top of the page: what, how, watch out |
| `terms` | no | list ≤ 12 | the words a reader outside the module needs |
| `outline` | no | list (light ≤ 1, heavy ≤ 3) | pseudocode of the workflow, lines linked to steps |
| `diagrams` | no | list (light ≤ 2, heavy ≤ 4) | mermaid diagrams drawn beside the outline |
| `reference` | no | list (1-8) | Python files whose functions and classes the page lists; see [Code reference](#code-reference) |
| `system` | no | object | the one-picture overview: groups, parts, labelled links, a numbered journey; see [System map](#system-map) |
| `parent` | no | object | on a page opened from another page's part card: `{page, part, title}`, the folder name of that page, the id of the part, and the words for the link back; see `readable.md` |
| `layout` | no | `classic`\|`readable` | default `classic`: a page without the key builds as it always did. `readable` asks for `outline[].lines[].says` and `system.journey[].why`, one name per thing, and draws the page article-first; see `readable.md` |

Light is the subset without `compare` and `ja` text; a light check notes and ignores them (while
`checks` is supported in light up to 2 micro-predictions), so the same file upgrades with
`--tier heavy`. A value in state (`initial`, `cache.set`, `db.write`, `expect`) is a string,
integer, boolean or null: no floats, so the Python and JS reducers compare values identically.

## Context, vocabulary, outline

**`tldr`** — the first thing a reader sees: `what` (Text, req: what it does), `how` (Text, req:
how it works), `watch_out` (Text: the one risk to remember). Each is one plain sentence of at most
200 characters per language; the bare-number and jargon rules apply as they do to a step title.
Optional, so older files still check; a PR page should have one.

```json
"tldr": {"what": "Lets an editor tag an item from the gallery view.",
         "how": "The route checks the editor's role, then rewrites the item's tag list in one write.",
         "watch_out": "Two editors saving at once: the later save wins, with no warning."}
```

**`context`** — read before the player: `purpose` (Text, req: what a user can do, in their
words), `why_now` (Text), `in_scope` (1-8 Text, req), `out_of_scope` (≤ 8 Text), `entry_points`
(≤ 12). Say which entry points are animated and which follow "the same gates".

**Entry point**

| key | req | notes |
|---|---|---|
| `label` | yes | Text, e.g. `PATCH /items/:id/tags` |
| `kind` | no | `route` `job` `event` `command` `function` `screen` |
| `scenario` | no | the scenario that animates it; must exist |
| `note` | no | Text, e.g. "same gates as the route above" |
| `ev` | no | evidence id |

**Term** — `{term, means, example?}`: `term` a string, unique case-insensitively; `means` and
`example` Text. A word listed here may appear in a step title (see `jargon in step title`).

**Outline** — `{title, scenario, lines}`: `title` Text (a signature such as
`reconcile(itemId, add, remove)`), `scenario` an id, `lines` 1-20 of:

| key | req | notes |
|---|---|---|
| `code` | yes | pseudocode string; code, not prose, so the bare-number check skips it |
| `indent` | no | int 0-6 |
| `steps` | no | 0-based indexes into the scenario's visible steps, inherited included |
| `ev` | one of | evidence id |
| `tag` | one of | `inferred`; a line needs `ev` or `tag: inferred`, as a step does |
| `says` | readable | Text ≤ 140 characters: the line as one plain sentence; prose for the bare-number and jargon checks. The page shows it first and the code behind **Show the code** |

## System map

**`system`** — the first picture on the page: boxes inside boxes, labelled links, a numbered
journey. The agent writes a tree and the links; the engine lays it out (`assets/system-map.js`)
and also writes it to `explain.md` as a mermaid flowchart with subgraphs. How to build one from a
PR, a module, a concept or a process: `system-map.md`.

| key | req | notes |
|---|---|---|
| `items` | yes | non-empty list of groups and parts: the top level |
| `links` | yes | non-empty list of links |
| `title`, `caption` | no | Text; the caption says how to read it |
| `cols` | no | int 1-6: columns at the top level (default up to 3) |
| `about` (on a group or part) | readable | `{does, takes?, gives?, why?, ev?, tag?, open?}`: a card (`does`, `why` ≤ 160; `takes`, `gives` ≤ 100; `ev` or `tag: inferred`); `open` is `{page, title?}`, the folder name of a deeper page. Light ≤ 8 cards, heavy ≤ 16 |
| `journey` | no | list of `{title, why?, scenario?}`; step `n` is its 1-based position. `why` (Text, ≤ 200 characters): what happens and why, in plain words; required when `layout` is `readable` |

**Group** `{id, label, items, sub?, cols?}`: `items` non-empty, nested at most 3 deep, at most 12
groups. **Part** `{id, label, sub?, kind?, ev?, callout?}`: `kind` is `actor` (a person or client),
`data` (held at rest) or `external` (outside the boundary, drawn dashed). `callout` is an optional
inline note (`Text`, ≤ 80 characters per language, checked for bare numbers and jargon as `part callout`);
it appears in the part's SVG `<title>`, its `about` card, the focused journey step's callout strip,
and `explain.md`, leaving map box sizes untouched. `id` is `[a-z][a-z0-9_-]*` and unique across
groups and parts together. `label` ≤ 28 characters and `sub` ≤ 60, in every language: the box is
sized from the text and the check refuses what cannot fit.

**Link** `{from, to, label?, style?, n?, ev?, tag?}`: `from` and `to` name a part or a group, not
the same one and not a group and something inside it. `label` ≤ 28 characters. `style` is `call`
(default), `data`, `async` (dashed), `watch` (dotted) or `risk` (red). `n` ties the link to
journey step `n`: the picture shows the number, the list below it shows the step, and every step
needs at least one link. Like a step, a link has `ev` (evidence ids) or `tag: inferred`; an
inferred link is drawn faded. The same pair may repeat with different labels, never with the same.

Budgets: light 20 parts, 24 links, 8 journey steps; heavy 36, 48, 12 (`over budget` finding).
Working-memory guidance: if a `system` group or top-level `system.items` has more than 5 direct
items, `flow check` emits a non-blocking `NOTE` (recommended ≤ 5 per visual chunk). Every `label`,
`sub`, `callout`, journey title, `title` and `caption` is prose for the bare-number check, and
a journey title or `callout` for the jargon check (a word of a part or group `label` or `id` passes).

## Diagrams

**Diagram** — one mermaid diagram, drawn beside the Workflow outline and fenced in `explain.md`.

| key | req | notes |
|---|---|---|
| `id` | yes | `[a-z][a-z0-9_-]*`, unique among diagrams |
| `title` | yes | Text |
| `kind` | yes | `sequence` `flowchart` `state` `er` `class` `mindmap`; must be the type the source declares (`sequenceDiagram`, `flowchart`/`graph`, `stateDiagram`/`stateDiagram-v2`, `erDiagram`, `classDiagram`, `mindmap` as the first line after any frontmatter) |
| `source` | yes | mermaid source string; code, not prose, so the bare-number check skips it. Never HTML: the page hands it to mermaid as text and shows it as text when mermaid cannot load |
| `caption` | no | Text: one or two sentences on how to read it; prose, so bare numbers are checked |
| `ev` | one of | list of evidence ids |
| `tag` | one of | `inferred`; a diagram needs `ev` or `tag: inferred`, as a step does |
| `scenario` | no | the scenario it explains; the page links to it ("Watch it animated") |

`flow check` runs the source through `scripts/check_diagrams.py` (the `diagramming` skill's
checker): every error it reports is a finding, except its level-3 demand for a numbered step table
under the block, which the page's own step cards meet. A sequence participant must be declared
before its first message, a flowchart label holding parentheses is quoted, and no placeholder text
is left in.

A **mind map** (`kind: mindmap`) is for a concept or module overview: the nouns and how they group,
not the order things happen in, e.g. a module's routes, gates, data and risks around one root.
Its source starts with `mindmap`, has exactly one root at the smallest indent, uses one kind of
indentation (all spaces or all tabs), and a line that steps back out lines up with an earlier
sibling. Its node count takes the same level budgets as a flowchart (`%% level: 1` ≤ 12 nodes).

## Code reference

**`reference`** — the drill-down below the walkthrough: what each function and class in the files
behind the page does, and who uses it. The agent names files and writes notes; the inventory
itself is never written by hand. `flow build` reads each file at the page's revision (the same
one evidence resolves against) with `scripts/code_ref.py` and renders a table per file: symbol,
line span, what it does (the note, else the first docstring line, else "no docstring"), used by
(other symbols in the same file whose body names it, matched by name, so a method called `get`
is "used by" anything calling a `.get`; a decorator does not count), and a branch
count (ifs, loops, boolean operators: a rough measure of logic).

| key | req | notes |
|---|---|---|
| `path` | yes | repo-relative `.py` path; unique. Python only in this version |
| `symbols` | no | the names to show, in order (`Class.method` for a method); default every top-level function, class and method |
| `notes` | no | symbol name → Text: a one-line summary for a symbol with no docstring or a misleading one; prose, so the bare-number check applies; a note on a name not in `symbols` is a finding |

With `--repo`, `flow check` fails a file git cannot read or parse at that revision and a symbol or
note naming something the file does not hold (with a did-you-mean), so a page cannot describe a
function that is not there. Like evidence, this runs only on a file with no shape findings.
Without `--repo`, `flow build` leaves the section out and says so on stderr.
`100x code_ref build <file>… --md` prints the same inventory for any file;
`100x code_ref check reference.json` exits 1 once a file has changed since it was read.

## Nodes, numbers, evidence

**Node** — one box on the map; the column comes from `role`, the row from declaration order.

| key | req | type | notes |
|---|---|---|---|
| `id` | yes | `[a-z][a-z0-9_-]*` | unique |
| `role` | yes | enum | `client` `edge` `service` `queue` `worker` `cache` `store` `external` |
| `label` | yes | Text | |
| `ref` | no | string | display only, e.g. `src/notes.js:9` |
| `ev` | no | evidence id | |
| `outside_diff` | no | bool | drawn as context, not part of the change |
| `slots` | no | int 1-12 | worker only; default 1 |

**Number** — every number a reader sees in prose is `{{name}}`, rendered as `v` + `unit`.

| key | req | notes |
|---|---|---|
| `v` | yes | int or float |
| `unit` | yes | free text; `wait` needs `ms`, `s`, `min` or `h` |
| `tag` | yes | `verified` (needs `ev`), `measured` (needs `source`: the command or dashboard), `estimated` (needs `basis`: inputs and arithmetic) |
| `ev` / `source` / `basis` | per tag | evidence id / Text / Text |

**Evidence** — id `[A-Za-z][A-Za-z0-9_.-]*`, one of two shapes, both resolved with git:

| shape | keys | what check does |
|---|---|---|
| anchor | `at`: `path:line` or `path:line@<hex sha>`, `anchor`: token | `git show <rev>:<path>`; the token must appear within ±2 lines of `line` |
| absence | `absent`: Text, `git_grep`: ERE pattern, `path`: pathspec, `hits`: int | `git grep -n -E -e <pattern> <rev> -- <path>`; the line count must equal `hits` |

Paths are relative to the repo root. **Which revision:** the `@sha` on the entry, else
`subject.sha`, else `--rev`, else `HEAD` of `--repo` (default `.`). A PR scenario always pins
`subject.sha`; a concept or plan may leave it out and resolve against whatever clone `--repo`
names. That is how the committed example works: its anchors carry no SHA, and
`tests/test_flow.sh` turns `tests/flow/fixture-app/` into a throwaway repo and checks against its
`HEAD`. Evidence present and `--repo` not a git repo exits 2.

## Scenarios and steps

**Scenario**

| key | req | notes |
|---|---|---|
| `id` | yes | `[a-z][a-z0-9_-]*`, unique |
| `kind` | yes | `happy` `edge` `failure` `race` `load` `issue` `fix` |
| `title` | yes | Text |
| `steps` | yes | ≥ 1 step |
| `severity` | issue | `low` `medium` `high` `critical`. A scenario with a severity **is an issue**; `kind: issue` requires one; `happy` and `fix` may not have one |
| `fixed_by` | issue | non-empty list of `kind: fix` scenario ids |
| `open` | issue | `true` when no fix is shown; an issue needs `fixed_by` or `open: true` |
| `branch` | no | `{"from": <scenario id>, "at": N}`: the scenario starts with the first N steps a reader sees in `from` (inherited ones included; N past the end and cycles are `reducer` findings), then its own |
| `origin` | issue | `in-code` (the code at this commit does it), `what-if` (a counterfactual that shows why the real design is the way it is), `found-in-review`. Required on every issue. A fix of a `what-if` issue cites the real design: at least one of its own steps has `ev` |

A fix is its own scenario branched from the issue at the step where it diverges, so the reader
replays the same timeline with the fix in place. Budgets count the steps a reader sees,
inherited ones included. Step indexes (`#<scenario>.<step>`, `checks[].step`, reducer `step`)
count inherited steps too.

**Step**

| key | req | notes |
|---|---|---|
| `t` | yes | Text, the card title |
| `do` | yes | non-empty list of `[action, …args]` (`actions.md`) |
| `d` | no | Text, one or two sentences of why |
| `time` | no | Text, a clock label |
| `ev` | one of | list of evidence ids |
| `tag` | one of | `verified` \| `inferred`; with no `ev` it must be `inferred` (drawn dashed) |
| `hazard` | no | `"stale-writeback"` or a list; must equal what the reducer produces at this step |
| `expect` | no | asserted against the state after this step |
| `code` | no | 1-8 pseudocode strings for this step; exempt from the bare-number check |
| `callouts` | no | non-empty list of 1–3 `{node, text}` inline callouts (`[]` is a finding); `node` exists in `nodes` and is unique within the step; `text` is `Text` ≤ 100 chars per language (checked for bare numbers and jargon as `step callout`) |

**`expect`** keys, all optional: `hit` (`"hit"`\|`"miss"`\|null, the step's last `cache.get`),
`vars` {name: value}, `cache` {cache id: {key: value, null = absent}}, `stale` {cache id: {key:
bool}}, `store` {store id: {key: value, null = absent}}, `queues` {queue id: length}, `counters`
{name: int}. An inherited step's `expect` and `hazard` are checked once, in the scenario that owns it.
When a non-inherited step activates more than 5 nodes, `flow check` emits a non-blocking working-memory `NOTE`.

## Visual aids, evolution, lenses

All three keys are strictly optional; omitting them leaves classic and existing readable pages unchanged.
Every visual aid, evolution stage and lens must cite `ev` (list of known evidence ids) or `tag: "inferred"`.

**`visual_aids`** — non-empty list (light ≤ 3, heavy ≤ 6; `[]` is a finding). Every item has a
unique `id` (`[a-z][a-z0-9_-]*`), `kind` (`analogy` | `contrast` | `cards`), `title` (`Text` ≤ 100,
jargon-checked as `visual aid title`), optional `caption` (`Text` ≤ 200), and `ev` or `tag: "inferred"`.

| `kind` | required keys | optional keys | notes |
|---|---|---|---|
| `analogy` | `anchor` (`Text` ≤ 200), `maps` (1–5 `{familiar, concept}`, each `Text` ≤ 100) | `breaks_when` (`Text` ≤ 200) | maps a concrete familiar mental model to the system and states where the analogy stops holding |
| `contrast` | `before`, `after` | — | each side is `{label (Text ≤ 60, jargon-checked as "contrast label"), state (Text ≤ 180), outcome (Text ≤ 160), visual? (1–4 Text ≤ 60)}` |
| `cards` | `cards` (2–5 items) | — | each card is `{label (Text ≤ 60, jargon-checked as "visual card label"), summary (Text ≤ 180), visual? (Text ≤ 80), highlight? (Text ≤ 100)}` |

**`evolution`** — strictly opt-in `v1 -> v2 -> v3` solution ladder; never added by default and
omitted from HTML, Contents and `explain.md` unless authored. `100x flow new <slug> --evolution`
scaffolds a valid 2-stage `inferred` starter only when requested. Top object: `{stages, title?, caption?}`
(`title` `Text` ≤ 100, jargon-checked as `evolution title`; `caption` `Text` ≤ 200). `stages` holds
2–3 items (light) or 2–4 (heavy); fewer than 2 is a finding, more than the tier cap is `over budget`.

| stage key | req | notes |
|---|---|---|
| `version` | yes | non-empty string ≤ 16 chars (e.g. `"v1"`, `"v2"`, `"v3"`), unique case-insensitively within `stages`; badge label, not prose |
| `label` | yes | `Text` ≤ 80 chars, jargon-checked as `evolution stage label` |
| `idea` | yes | `Text` ≤ 220 chars |
| `breaks` | no | `Text` ≤ 220 chars: where/why this stage breaks; omit on the final stage when solved |
| `fixes_from_prev` | no | `Text` ≤ 200 chars |
| `scenario` | no | known scenario id (renders a jump button) |
| `ev` / `tag` | one of | list of known evidence ids, or `tag: "inferred"` |

**`lenses`** — optional collapsible real-world stress-test lenses (`#sec-lenses`, closed by default
in HTML so the initial walkthrough stays uncluttered). Non-empty list (light ≤ 4, heavy ≤ 6; `[]` is a finding).

| lens key | req | notes |
|---|---|---|
| `id` | yes | `[a-z][a-z0-9_-]*`, unique within `lenses` |
| `kind` | yes | `security` \| `concurrency` \| `ux` \| `scale` \| `failure` \| `ops` |
| `label` | yes | `Text` ≤ 40 chars, jargon-checked as `lens label` |
| `question` | yes | `Text` ≤ 160 chars |
| `impact` | yes | `Text` ≤ 240 chars |
| `mitigation` | no | `Text` ≤ 240 chars |
| `severity` | no | `low` \| `medium` \| `high` \| `critical` |
| `scenario` | no | known scenario id (renders a jump button) |
| `ev` / `tag` | one of | list of known evidence ids, or `tag: "inferred"` |

## Decision, checks, compare

**`decision`**: `options` (≥ 2, unique ids), `chosen` (an option id whose `fit` is `pass`),
`deciding_factor` (Text), `revisit_when` (Text), `source` (string: an ADR path, a thread, or
`SOURCE: original`). **Option**: `id`, `label` (Text), `fit` (`pass`\|`fail`: does it solve the
problem at all; the same filter `100x decide lint` applies), `pros` / `cons` (lists of Text),
`scenario` (optional: the scenario that shows it).

**`checks`**: `[{"scenario", "step", "q", "answer"}]`; supported in both `light` (≤ 2; recommend 1
micro-prediction; > 2 is an `over budget (light)` finding) and `heavy` (unrestricted). In `light`
cards and `readable` article steps it renders an inline Predict/Reveal card; in the `heavy` player
it pauses before `step` and asks `q`. **`compare`** (heavy): ≥ 2 distinct scenario ids, drawn on one clock.

## Rules check enforces

| finding (prefix of the message) | rule |
|---|---|
| `missing required key` / `unknown key` / `must be …` | shape, per the tables above |
| `unknown node` / `node 'x' is a <role>, <action> needs a <role>` | every action, `initial` and `expect` node ref resolves with the right role |
| `unknown action` / `wrong arity` | the frozen vocabulary in `actions.md` |
| `unknown evidence id` | every `ev` resolves |
| `step has no evidence` | `ev` non-empty or `tag: inferred` |
| `bad anchor` | the revision exists, the file exists at it, the line is in range, the anchor is within ±2 lines |
| `absence contradicted` / `absence: git grep failed` | the stated hit count is the real one |
| `bare number` | a word starting with a digit in any prose field (every Text, every language, `tldr`, `context`, `terms`, outline titles, diagram titles and captions, reference notes; not `code` or a diagram `source`) outside `{{name}}`. Allowed: words starting with a letter (`C3`, `v2`, `sha256`), the subject's PR number, a word of the subject's `repo` name (a project called `100x`), a PR or issue reference (`PR 1497`, `PR #1497`, `#1227`) and, in `reply` labels only, an HTTP status 100-599 |
| `unknown number` | every `{{name}}` is in `numbers` |
| `issue has neither fixed_by nor open: true` | Q4: every issue says what fixes it, or that nothing does yet |
| `expect contradicts reducer` | `expect` and a declared `hazard` match the replay |
| `undeclared hazard` | the reducer produced a hazard the step does not declare |
| `reducer` | an action that cannot apply: pickup from an empty queue or into a full worker, free with nothing held, an unbound `$var`, mark-stale on an absent key |
| `needs a $variable` | `cache.set-if-fresh` was given a literal: it compares against the read a `$var` came from |
| `subject.kind pr needs context` | a PR page says what the PR does for a user and what it covers |
| `issue has no origin` | every issue says whether it is in the code, a what-if, or found in review |
| `fix for what-if issue … cites no evidence` | a counterfactual's fix shows the real design, cited |
| `no symbol '<name>' in <path>` / `reference[i].path: …` | every `reference` file parses at the page's revision and holds every named symbol and note |
| `jargon in step title` / `jargon in tldr` | a camelCase, PascalCase (two capitals), snake_case or dotted (`Promise.all`; both parts ≥ 2 characters) word in a step `t` or a `tldr` line, any language, that is not a word of a `terms[].term`, of a node `label` or a node `id` (case-insensitive). `PATCH`, `ACL`, `postgres`, `e.g.` pass |
| `keep it to one sentence` | each `tldr` line is at most 200 characters in every language |
| `duplicate term` | each term is defined once, case-insensitively |
| `outline line has no evidence` | each outline line has `ev` or `tag: inferred` |
| `diagram has no evidence` | each diagram has `ev` or `tag: inferred` |
| `diagram '<id>': <problem>` | a problem `scripts/check_diagrams.py` reports in the source (undeclared sequence participant, unrecognised arrow, unquoted parentheses in a flowchart label, placeholder text, a declared level's node budget, a level-3 diagram with no shown branch, a mind map with no root, more than one root, inconsistent or mixed indentation, no recognisable diagram type); its level-3 step-table rule does not apply |
| `kind '<kind>' does not match the source` | `kind` names the diagram type check_diagrams reads from the source |
| `duplicate diagram id` | diagram ids are unique |
| `system …: unknown part or group` / `duplicate id` / `are nested` / `duplicate link` | links join two different, existing, non-nested boxes once; ids are unique across groups and parts |
| `system …: N characters, max 28` / `max 60` | a label or subtitle fits its box, in every language |
| `link has no evidence` | each link has `ev` or `tag: inferred` |
| `journey step N has no link` / `step N is past the end of the journey` | `n` on links and the journey agree |
| `groups nest more than 3 deep` / `a group needs at least one item` | the tree stays readable |
| `jargon in journey step title` | as a step title |
| `readable layout: a journey step needs why` / `an outline line needs says` | a `readable` page says every journey step and outline line in a plain sentence |
| `jargon in journey step` / `jargon in outline sentence` / `N characters, max 200` / `max 140` | `why` and `says` hold no undefined identifier and stay a sentence |
| `'<label>' is not a name on the system map` | on a `readable` page every scenario node carries the name the map gives that part or group |
| `layout: must be one of classic, readable` | the two layouts |
| `part cards belong to the readable layout` | `about` needs `"layout": "readable"` |
| `part card has no evidence` / `jargon in part card` / `N characters, max 160` | a card is held to the same rules as a link and a sentence |
| `over budget …: N part cards` | the tier's card limit |
| `parent.page: must be the folder name …` | `parent` and `open.page` are folder names (lowercase letters, digits, hyphens); `flow links` checks the pair |
| `step N is past the end of scenario` | outline `steps` and `checks[].step` index the scenario's visible steps |
| `duplicate callout for node '<id>'` / `unknown node '<id>'` | `step.callouts` names 1–3 existing, distinct nodes (`[]` rejected), each `text` ≤ 100 chars; `sys-part.callout` ≤ 80 chars |
| `visual aid has no evidence` / `evolution stage has no evidence` / `lens has no evidence` | every visual aid, evolution stage and lens cites `ev` or `tag: inferred` |
| `jargon in step callout` / `part callout` / `visual aid title` / `contrast label` / `visual card label` / `evolution title` / `evolution stage label` / `lens label` | undefined identifier or over-length text in callout, visual aid, evolution or lens labels/titles |
| `duplicate` (id or version) / `must be …` | unique `id` in `visual_aids` and `lenses`; unique case-insensitive `version` in `evolution.stages`; ≥ 2 stages; valid `kind`/`severity`/`scenario`; non-empty lists |
| `over budget` | the tier's limits below (including `over budget (light): N checks, max 2; keep 1-2 micro-predictions or use --tier heavy`) |

| budget | light | heavy |
|---|---|---|
| nodes | ≤ 8 | ≤ 12 |
| scenarios | ≤ 2 | ≤ 5 |
| steps per scenario, inherited included | ≤ 8 | ≤ 12 |
| outlines | ≤ 1 | ≤ 3 |
| diagrams | ≤ 2 | ≤ 4 |
| checks (predict-before-reveal) | ≤ 2 | unrestricted |
| visual_aids | ≤ 3 | ≤ 6 |
| evolution stages (opt-in only) | 2–3 | 2–4 |
| lenses | ≤ 4 | ≤ 6 |

**Working-memory `NOTE`s** (non-blocking; exit code remains 0, threshold 5):
- `working memory: system group '<id>' has <N> items (recommended <= 5 per visual chunk)`
- `working memory: system map has <N> top-level items (recommended <= 5 per visual chunk)`
- `working memory: scenario <sid> step <origin_step> activates <N> nodes (recommended <= 5 active elements per step)`

Exit 0 clean, 1 findings, 2 unreadable file, invalid JSON, `schema` ≠ 1, or evidence with no git
repo. Hazards and notes never change the exit code. `--json` prints
`{file, tier, findings: [{loc, message}], hazards: [str], notes: [str]}`.

## Build contract

`flow new <slug>` writes a starter `scenario.json` with **no** `evolution` key. Pass
`flow new <slug> --evolution` only when the user explicitly requests an iterative progression; it
adds a valid 2-stage `inferred` starter `evolution` block that passes `flow check`.

`flow build <scenario.json> [--tier] --out <dir> [--assets <dir>]` refuses (exit 1) a file with
structural or reducer findings (run `check` for evidence first), and exits 2 when
`<assets>/shell.html`, `flow-player.js` or `flow-player.css` is missing (default assets:
`skills/explain/assets/`). It writes `<out>/index.html` and `<out>/explain.md`. The HTML is the shell with `{{flow_css}}`,
`{{flow_js}}`, `{{flow_data}}` (all three required) and `{{flow_tier}}`, `{{flow_title}}`
(optional) replaced in one pass. `flow_data` is `{"tier", "scenario", "snippets"}` as JSON with
every `<` written `\u003c`, for a `<script type="application/json">` block; `</script` in the JS and
`</style` in the CSS are escaped. The player runs its own reducer; `tests/flow/states.json` pins
it to this one. `tier` picks the renderer: `light` draws one static card per step (a small map of
the state after it), `heavy` the animated player. When the engine has rendered it sets
`data-flow-ok` and `data-flow-steps` (`<scenario>:<steps>,…`) on `<html>`, or `data-flow-error`.
HTML section order (matching Contents): `system`, `before`, `visuals`, `outline`+`diagrams`,
`walk`/`steps`, `issues`, `evolution`, `lenses` (closed by default), `decision`, `numbers`,
`evidence`, `reference` — optional sections are omitted when absent.
`snippets` is real code, read by build and never written in the scenario: with `--repo`, for every
anchor evidence entry, `git show <rev>:<path>` at the revision `check` resolves, lines `line-3` to
`line+5` clamped to the file, as `{<evidence id>: {"path", "sha", "start", "lines", "hl"}}` (`start`
and `hl` are 1-based; `hl` is the line within ±2 that holds the anchor, nearest the cited one, so a
citation one line off still highlights the matched code). Without `--repo`, or where git cannot read an entry, the
entry is left out (`{}` with no repo), build still succeeds and prints one stderr note, and the
player shows pseudocode only.

`explain.md` is the PR-comment export: the H1; when `tldr` is present, one blockquote right under it
(`> **What:** …`, `> **How:** …`, `> **Watch out:** …`, one per line); the lede and its table;
`## Contents` (one row per `##` section present below it, in page order: a link to its GitHub
anchor and what the section answers); then only the sections whose data is present, in this exact
`##` order:

1. `Before you watch` (if `context`: purpose, why now, in/out of scope, entry points)
2. `Terms` (if `terms`)
3. `System map` (if `system`: mermaid flowchart with subgraphs and connection notes, appending ` — <callout>` when `sys-part.callout` is set)
4. `The parts` (if any `about` card exists, appending ` — <callout>` when `sys-part.callout` is set)
5. `Visual mental models` (if `visual_aids`: analogy mappings, before/after contrasts, stepped cards)
6. `Diagrams` (if `diagrams`: `###` title, ```` ```mermaid ```` fence, caption, scenario, evidence)
7. `Workflow outline` (if `outline`: fenced, indented, linked lines ending `# step N`, 1-based)
8. `Map` (always)
9. `<scenario titles>` (one `##` per scenario: kind, `origin:`, severity, what-if banner, table with inline `Callouts: Node: text; …` when `step.callouts` is set, fenced `Step N:` code blocks, and—only when `layout == "readable"`—`> **Predict (step N):** <q> — *Answer:* <a>` for `checks`, leaving classic `explain.md` untouched)
10. `Solution evolution` (if `evolution`: fixed `## Solution evolution` heading, optional bold `evolution.title` and `evolution.caption`, then stages)
11. `Stress-test lenses` (if `lenses`)
12. `Decision` (if `decision`)
13. `Numbers` (if `numbers`, with `{{name}}` filled in)
14. `Code reference` (if `reference`)
