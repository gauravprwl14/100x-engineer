# ux-audit file schemas

`100x ux_audit check <dir>` enforces everything here. `<dir>` is
`<records root>/ux-audits/<slug>/` (`100x ux_audit new <slug>`).

| file | written by | holds |
|---|---|---|
| `map.json` | the manager, Phase 0 | screens, shared components, user journeys |
| `findings/<lens>.json` | one lens agent each | that lens's findings, or why it found none |
| `verdicts.json` | the Defender | one ruling per finding |
| `report.json`, `report.md` | `ux_audit score` | scorecard, ranked fixes F1..Fn, defended, rejected |
| `preview.json` | the manager, Phase 4 | 1 to 5 redesigned screens |
| `ux-redesign-preview.html` | `ux_audit preview` | the self-contained page |

## map.json

```json
{"schema": 1, "app": "Shop", "surfaces": ["web"],
 "screens": [{"id": "orders", "name": "Orders", "route": "/orders", "file": "src/Orders.tsx",
              "audited": true}],
 "shared": [{"id": "button", "file": "src/ui/Button.tsx", "used_by": ["orders"]}],
 "flows": [{"id": "buy", "name": "Buy something", "steps": ["orders", "checkout"]}]}
```

`id` is a lowercase slug. A screen needs a `route` or a `file`; a `file` must exist.
`audited: false` marks a screen a sharded run skipped; coverage is audited over mapped screens,
and under 80% the scorecard is marked provisional. A screen in no flow is warned about.

## finding

```json
{"id": "STR-1", "screen": "checkout", "component": "PayButton", "area": "comprehension",
 "title": "Pay button says Process", "problem": "Nothing says what Process does or costs.",
 "standard": "comprehension: primary action unclear within 5 seconds",
 "severity": 3, "effort": "low",
 "solution": "Replace the label \"Process\" with \"Pay $42.00 now\".",
 "evidence": [{"kind": "code", "ref": "src/Checkout.tsx:12", "quote": "Process", "grade": "verified"}]}
```

- `id`: `NAV-n`, `STR-n`, `MIN-n`, `STD-n`, `FRI-n`, matching the lens file.
- `area`: navigation, comprehension, hierarchy, accessibility or flow; defaults to the lens's area.
- `standard`: `Nielsen H1`..`H10`, `WCAG 2.2 SC x.y.z`, or `comprehension|cognitive-load|slop|flow: <named blocker>`.
- `evidence.kind`: `code` (`path:line` or `path:a-b`; the lines must exist, and the required
  `quote` must appear in them or within 3 lines either side),
  `render` (a file inside the audit folder, such as a screenshot or DOM dump), `tool`
  (`ref` names the tool and rule, `quote` is its printed output).
- `friction` findings add integer `steps_before` and `steps_after`, after lower.

## verdict

```json
{"id": "STR-2", "verdict": "reject", "kind": "defended-legal",
 "reason": "The consent checkbox is a legal requirement before account creation."}
```

`verdict`: `keep`, `reject` (with `kind`), `downgrade` (with a lower `severity`), `merge`
(with `into`). Reject kinds: `subjective`, `false-positive` (needs `counter_evidence`, same shape
as evidence), `defended-trust`, `defended-legal`, `defended-safety`, `defended-a11y`.
A WCAG finding cannot be rejected as `subjective`; rejecting it as anything but `defended-legal`,
or downgrading it, also needs `counter_evidence`.

## Scoring

Points per surviving finding: S1 0.25, S2 1, S3 3, S4 8. Area score
`10 / (1 + (points / audited screens) / 2)`, rounded to one decimal; an area with an S4 finding
is capped at 4.0. Overall is the mean of the five areas. Ranking: severity high to low, then
effort low to high, then id. Two surviving findings with the same screen, first evidence ref and
area are merged.

## preview.json

```json
{"schema": 1, "title": "Shop redesign",
 "screens": [{"id": "orders", "title": "Orders", "fix_ids": ["F1", "F4"],
   "before_source": "src/Orders.tsx", "before_html": "<h1>Orders</h1>...",
   "after": {"default": "...", "empty": "...", "loading": "...", "error": "..."},
   "pins": [{"side": "before", "target": "old-cta", "note": "Three equal buttons compete."},
            {"side": "after", "target": "main-cta", "note": "One primary action, named by its result."}]}]}
```

Fragments are allowlisted static markup in the shell's mock look (`m-row`, `m-stack`, `m-card`, `m-chip`,
`m-primary`, `m-muted`, `m-nav`, `m-skeleton`, `m-error`, `m-empty`, `m-drawer`). They may carry
their own `<style>` (no `@import`, backslash escapes or external `url()`). Allowed tags are plain
text, table, form-control and layout elements; `<script>`, `<iframe>`, `<svg>`, `<link>`, `<meta>`,
`<form>`, event-handler attributes and `srcset` are refused, `href` may only be `#anchor`, and
`src` only a `data:image/` URI. The built page also sets a Content Security Policy. Interaction comes from data attributes the shell wires up:

| attribute | effect |
|---|---|
| `data-goto="<screen id>"` | opens that screen's After |
| `data-tab="group/name"` with `data-tab-panel="group/name"` | tabs; first tab of a group starts selected |
| `data-drawer-open="name"` and `data-drawer="name"`, `data-drawer-close` | slide-in drawer, hidden at start |
| `data-pin="name"` | anchor for a pin whose `target` is `name` |

Rebuild `before_html` from the real screen's strings and structure (cite it in `before_source`),
never from memory. `fix_ids` must exist in `report.json`.
