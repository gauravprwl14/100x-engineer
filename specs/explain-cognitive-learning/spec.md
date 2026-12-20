# explain-cognitive-learning — spec

| field | value |
|---|---|
| feature | explain-cognitive-learning |
| kinds | universal |
| stack | Python 3 stdlib + vanilla JS/CSS |
| prd | none |
| baseline | 1 |
| created | 2026-12-20 |
| status | ready |

Status becomes `ready` only when `100x plan_feature audit` passes. Until then the spec is incomplete by definition, not by opinion.

## 0. Non-functional requirements

Load tier and risk are DECLARED here, never defaulted — see `skills/scale-appropriateness/SKILL.md`. Risk adds security and compliance items without adding capacity items. Changing either after this spec is written is a re-plan: it needs an ADR (`100x decide new`).

| field | value |
|---|---|
| scale tier | small |
| risk | none |
| work types | cli, web-ui |
| expected users / requests | < 10,000 users; local CLI builds and offline browser viewing |
| data volume | single `scenario.json` per page (< 1 MB) |
| p95 latency budget | 300ms — STARTING POINT, not an SLO: local `flow check` / `flow build` and instant browser interactions (< 50ms toggle/step). |
| availability target | offline self-contained HTML; no network required |
| required at this tier | strict boundary schema validation, deterministic builds, offline HTML, WCAG 2.2 AA contrast, keyboard & focus accessibility, responsive < 640px |
| explicitly NOT required at this tier | server runtime, database, external npm/pip dependencies, telemetry |

## 0b. Implicit requirements

31 baseline item(s) for work=cli,web-ui, tier=small, risk=none (`100x baseline show --work cli,web-ui --tier small --risk none`). Status is one of covered, applied, accepted, deferred, waived(<reason or ADR>), n/a(<reason>), ASK(<answer>), ASSUMED(<recommendation>). Class C rows are asked, never defaulted; residency, retention, compliance regime and cost must be answered with ASK(<answer>) before the spec is ready.

| id | default | status | evidence |
|---|---|---|---|
| web-ui.reflow-320 | content reflows at a 320 CSS px wide viewport with no two-dimensional scrolling | covered | tests/test_flow.sh Chrome 400px + CSS responsive grids (`min(100%, ...)`) in `skills/explain/assets/flow-player.css` |
| web-ui.text-resize-200 | text resizes to 200% without loss of content or function | applied | relative spacing/flex/grid wrapping in `skills/explain/assets/flow-player.css` |
| web-ui.contrast-and-targets | text contrast >= 4.5:1, UI component contrast >= 3:1, pointer targets >= 24x24 CSS px | applied | existing WCAG 2.2 AA CSS tokens (`--fg`, `--surface`, `--accent`, `--bad`, `--good`) and `min-height: 34px` buttons in `flow-player.css` |
| web-ui.keyboard-focus-names | every control is keyboard operable, focus is visible and not obscured, and every control has an accessible name and role | covered | `tests/flow/readable-probe.js` + native `<button>`/`<details>` + `aria-pressed`/`aria-expanded` in `flow-player.js` |
| web-ui.view-states | each view designs loading, empty, error and partial-data states, not only the populated one | applied | optional sections omitted cleanly when absent; error/fallback boxes preserved in `flow-player.js` |
| web-ui.core-web-vitals | LCP <= 2.5s, INP <= 200ms, CLS <= 0.1, each at the 75th percentile of page loads | applied | single inlined offline HTML, zero layout-shift toggles, instant DOM updates in `flow-player.js` |
| web-ui.browser-target | Browserslist `defaults` query (> 0.5%, last 2 versions, Firefox ESR, not dead) | applied | standard ES2020 + CSS Grid/Custom Properties + `:focus-visible` in `flow-player.js` / `flow-player.css` |
| web-ui.security-headers-csrf | a Content-Security-Policy, the standard security response headers, and CSRF protection on every state-changing request when auth is cookie-based | n/a(static offline local HTML file with no HTTP server, cookies, or state-changing requests) | — |
| web-ui.design-tokens | colours, spacing, radii and type come from the repo's own design system or tokens, never inline literals | applied | all new styles use existing `:root` CSS custom properties (`--bg`, `--surface`, `--accent`, `--bad`, `--good`, `--s1`..`--s6`) in `flow-player.css` |
| web-ui.i18n-ready | user-visible strings are externalised and dates, numbers and currency are formatted with the platform locale APIs (Intl on the web) | applied | all new UI strings externalized in `UI.en` and `UI.ja` dictionaries in `flow-player.js`; `Intl.NumberFormat` used for numbers |
| web-ui.color-scheme | respects prefers-color-scheme when the design system ships a dark theme | applied | dark mode token overrides in `flow-player.css` cover all new components automatically |
| web-ui.seo-meta | public, indexable pages carry a unique <title>, a meta description and a canonical URL | n/a(noindex local review/walkthrough pages with `<meta name="robots" content="noindex">` in `shell.html`) | — |
| web-ui.analytics-consent | non-essential analytics and tracking load only after opt-in consent | n/a(zero analytics or tracking; fully offline HTML) | — |
| api.boundary-validation | every input is validated at the trust boundary for type, range, length and format, with explicit size limits | covered | `scripts/flow.py` strict `check_keys` (unknown-key rejection with did-you-mean), bounds, length limits, tested in `tests/test_flow.sh` |
| cli.conventions | --help works, failure exits non-zero, data goes to stdout and diagnostics to stderr, NO_COLOR disables colour | covered | `scripts/flow.py` argparse `--help`, exit codes 0/1/2, plain output (no ANSI color), tested in `tests/test_flow.sh` |
| cli.semver-changelog | releases are versioned with SemVer and recorded in a CHANGELOG | n/a(plugin internal script under repo SemVer; no standalone CLI package release) | — |
| cli.minimal-deps-lockfile | minimal dependencies, each vetted, with a committed lockfile | applied | `scripts/flow.py`, `AGENTS.md` rule 12 (Python stdlib + git only) |
| all.no-secrets-in-code | no secrets in code or config files; secrets come from the environment or a secret manager, and secret scanning runs on every push | applied | `scripts/flow.py`, `tests/test_flow.sh` (static code and test fixtures only) |
| all.sast-deps-pinned-actions | SAST in CI, automated dependency update PRs, and third-party CI actions pinned by commit SHA | n/a(no CI workflow changes in this feature) | — |
| all.threat-model-paragraph | the spec's security section names the assets, the trust boundaries crossed and the top abuse cases | covered | `specs/explain-cognitive-learning/spec.md` §10 Security |
| all.golden-signals-tracing | latency, traffic, errors and saturation are measured; logs are structured; trace context propagates across hops | n/a(local offline CLI and static HTML with no network service) | — |
| all.tests-in-same-change | tests ship in the same change as the code, and they are deterministic (no sleeps, no wall-clock, no network) | covered | `tests/test_flow.sh`, `tests/flow/reduce.test.mjs`, `tests/flow/system.test.mjs`, `tests/flow/readable-probe.js` (V2, V3) |
| all.e2e-critical-journeys | an end-to-end test covers each critical user journey, and only those | covered | `tests/test_flow.sh`, `tests/flow/bench-picture.mjs` (V3, V4) |
| all.flags-tested-rollback | risky behaviour ships behind a feature flag, and the rollback step is written and has been executed once | applied | ADR-0008, `tests/test_flow.sh` (opt-in keys; omitting `layout` reverts byte-for-byte) |
| all.small-changes | work lands as small, self-contained changes | covered | `scripts/flow.py`, `skills/explain/assets/`, `tests/test_flow.sh` (verified by V3 and `scripts/bloat_check.py`) |
| all.readme-adrs | the README states how to run and test; architecturally significant choices are recorded as ADRs | covered | ADR-0007, ADR-0008, ADR-0009, `skills/explain/references/schema.md` |
| all.time-unicode | timestamps stored in UTC (RFC 3339 on the wire), zones from the IANA tz database, DST transitions tested, text handled as Unicode with normalisation where compared | applied | `scripts/flow.py`, `skills/explain/assets/flow-player.js`, `skills/explain/assets/system-map.js` (V2, V3) |
| all.copyleft-review | a dependency under a copyleft licence (GPL, AGPL, LGPL, MPL, EPL family) is flagged for licence review before adoption | n/a(zero new dependencies added) | — |
| all.wcag-aa-floor | WCAG 2.2 Level AA is the floor at every tier | applied | `skills/explain/assets/flow-player.css`, `tests/flow/readable-probe.js` (V3) |
| ask.cost-ceiling | ASK: What recurring spend may this add (a monthly ceiling, or 'existing infrastructure only')? | ASK(existing infrastructure only: offline stdlib CLI + self-contained HTML, zero recurring spend) | user constraint: offline self-contained HTML, AGENTS.md rule 12 zero dependencies |
| ask.unusual-targets | ASK: Must any browser, device or OS outside the defaults (Browserslist `defaults`, current and previous major OS) be supported? | ASSUMED(Browserslist defaults + responsive <640px, dark mode, prefers-reduced-motion, offline HTML) | user constraints in prompt; logged in autopilot closing report |

## 1. Outcome

Engineers and learners reading `100x explain` walkthroughs — whether for a PR, a codebase flow, or a non-code concept — can choose their entry depth (**New here (Full map)** vs **Have context (Delta)**), track visual state changes step-by-step without cognitive overload via spotlight/dimmed focus, inline spatial-contiguity callouts, and structured visual mental-model aids (analogies, before/after contrast frames, stepped concept cards), test their understanding with lightweight predict-before-reveal micro-checks in the default `light` tier, inspect optional real-world stress-test lenses on demand, and—strictly when explicitly requested—walk through an opt-in `v1 -> v2 -> v3` solution evolution ladder, all while keeping 100% backward compatibility with existing classic and readable `scenario.json` pages.

## 2. In scope / out of scope

| # | in scope | | # | explicitly OUT of scope |
|---|---|---|---|---|
| S1 | Dual-entry reader toggle (**Have context (Delta)** vs **New here (Full map)**) on `"layout": "readable"` pages | | O1 | Breaking `schema: 1` or changing classic pages without `"layout": "readable"` or new fields |
| S2 | Stepped visual focus (spotlight active nodes/edges, dim unchanged parts on `svg.map` and interactive journey stepping on `svg.sysmap`) | | O2 | Auto-generating an evolution ladder by default or on every page |
| S3 | Spatial contiguity inline callouts (`step.callouts`, `sys-part.callout`) attached directly to visual elements | | O3 | Adding any third-party Python or JS dependency or requiring network access |
| S4 | Visual mental-model aids (`visual_aids`: `analogy`, `contrast`, `cards`) rendered offline in HTML and `explain.md` | | O4 | Modifying `creator-os` or `content-creator-app` repos (noted only as follow-up schema bridge in closing report) |
| S5 | Soft working-memory guardrails (`flow check` `NOTE` hints when groups or steps exceed 5 active elements) | | O5 | Pushing commits, opening a PR, or modifying unrelated skills/tools |
| S6 | Active retrieval (`checks`) enabled in `light` tier (up to 2 micro-prediction cards) and rendered in light cards and readable article mode | | | |
| S7 | Strictly opt-in `evolution` ladder (`v1 -> v2 -> v3`) in schema, `flow new --evolution`, renderer, `explain.md`, and intake rules | | | |
| S8 | Optional collapsible real-world stress-test `lenses` overlay strip in schema, renderer, and `explain.md` | | | |
| S9 | Updated skill/reference documentation (`SKILL.md` <= 250 lines, `schema.md`, `readable.md`, `research-recipe.md`, `system-map.md`) and comprehensive regression/Chrome tests | | | |

Out-of-scope is load-bearing: it is the difference between a gap and a decision.

## 2b. Acceptance criteria

AC-1: On `"layout": "readable"` pages, a top-level entry toggle switches between **New here (Full map)** (default, preserving all existing readable/bench contracts) and **Have context (Delta)** (showing delta summary/issues/decision while folding onboarding scaffolding and restoring cleanly on toggle back). (S1)
AC-2: Stepping through a flow spotlights active nodes/edges and dims unchanged parts on `svg.map`, and a `system` map with a `journey` provides an interactive journey stepper that spotlights the active step's links and endpoints and dims unrelated parts without breaking initial-load picture benchmarks. (S2)
AC-3: Optional `step.callouts` and `sys-part.callout` validate with strict unknown-key rejection, bare-number/jargon checks, and render inline attached to visual elements in HTML and `explain.md`. (S3)
AC-4: Optional `visual_aids` (`analogy`, `contrast`, `cards`) validate with strict schema/evidence/prose/jargon checks and render cleanly offline in HTML (dark mode, reduced motion, <640px) and `explain.md`. (S4)
AC-5: `100x flow check` emits non-blocking `NOTE` working-memory hints when a `system` group has >5 direct items or a step activates >5 nodes, with exit code 0. (S5)
AC-6: `checks` (predict-before-reveal) is supported in `light` tier (budget <= 2; >2 is a finding; no longer ignored with a heavy-only note) and renders interactive Predict/Reveal cards in both light step cards and readable article mode. (S6)
AC-7: Optional `evolution` (`v1 -> v2 -> v3`) validates strictly, renders an interactive progression rail in HTML and a section in `explain.md` ONLY when authored, is opt-in via `flow new --evolution` (off by default), and produces zero ladder output when omitted. (S7)
AC-8: Optional `lenses` validates strictly, renders as a collapsible overlay strip (closed by default so initial spine pass stays uncluttered) with category filters in HTML and a section in `explain.md` ONLY when authored. (S8)
AC-9: Existing classic and readable `scenario.json` files pass `100x flow check`, `100x flow build`, `bash tests/test_flow.sh`, `node --test tests/flow/system.test.mjs`, and `node tests/flow/bench-picture.mjs --cases tests/flow/system/bench-cases.json` with zero regressions. (S1, S2, S3, S4, S5, S6, S7, S8, S9)
AC-10: `skills/explain/SKILL.md` (<= 250 lines, <= 3 convention rules, project-agnostic) and `skills/explain/references/*.md` document all new capabilities and hard opt-in rules, passing `python3 scripts/lint_skills.py` and `python3 scripts/check_index.py`. (S9)

## 3. Interfaces touched

| # | surface | change | backward compatible? |
|---|---|---|---|
| I1 | `scenario.json` (schema 1) | Additive optional keys: `visual_aids`, `evolution`, `lenses`, `step.callouts`, `sys-part.callout`; `checks` enabled in `light` tier (<= 2) | yes — all new keys optional; existing files validate and build identically |
| I2 | `scripts/flow.py` CLI (`check`, `build`, `new`) | Validates new keys, emits working-memory `NOTE`s, adds `--evolution` opt-in flag to `new`, renders new sections in `explain.md` only when present | yes — default `new` unchanged; existing commands and exit codes unchanged |
| I3 | `skills/explain/assets/{flow-player.js,flow-player.css,system-map.js}` | Dual-entry toggle (readable), stepped focus, inline callouts, light checks, visual aids, opt-in evolution rail, collapsible lenses overlay | yes — classic pages unchanged; existing readable pages keep default Full map view |
| I4 | `skills/explain/{SKILL.md,references/*.md}` | Documents schema, visual learning, dual-entry, light checks, strict opt-in evolution rule, stress-test lenses | yes — additive guidance, preserves all existing rules |

## 3b. Precedent

| # | need | closest existing | decision | why not reuse |
|---|---|---|---|---|
| P1 | Optional schema 1 keys + strict validation + `explain.md` | scripts/flow.py | extend | Adding optional keys directly in `flow.py` keeps one authoritative validator and exporter |
| P2 | Readable-mode UI controls & collapsible sections | skills/explain/assets/flow-player.js | extend | Single inlined offline engine (`ASSET_FILES`), zero new files needed |
| P3 | Interactive SVG system map layout & rendering | skills/explain/assets/system-map.js | extend | Preserves existing layout/routing guarantees and `system.test.mjs` property suite |
| P4 | Headless Chrome probes and seeded bad-case tests | tests/test_flow.sh | extend | Keeps all explain engine verification under `bash tests/test_flow.sh` |

## 4. Sequence

```mermaid
sequenceDiagram
  actor U as Reader
  participant C as CLI flow.py
  participant P as flow-player.js
  participant M as system-map.js
  U->>C: flow check scenario.json
  C-->>U: findings, hazards, working-memory notes
  U->>C: flow build scenario.json --out dir
  C->>M: inline system-map.js when system present
  C->>P: inline flow-player.js + css + scenario data
  C-->>U: index.html + explain.md
  U->>P: open index.html, toggle Delta/Full, step visuals, reveal check, open lenses
  P-->>U: spotlighted SVG, inline callouts, visual aids, opt-in ladder
```

## 5. Decisions required

| # | decision | options | deciding factor | default (recommended) | chosen | ADR |
|---|---|---|---|---|---|---|
| D1 | Schema versioning | Keep `schema: 1` with optional keys vs bump to `schema: 2` | 100% backward compatibility with existing pages and ADR-0007/0008/0009 precedent | Keep `schema: 1` with optional keys | default | ADR-0008 |
| D2 | Default dual-entry mode on readable pages | `New here (Full map)` default vs `Have context (Delta)` default | Existing `readable-probe.js` and `bench-picture.mjs` require full readable explanations visible on initial load | `New here (Full map)` default with 1-click Delta toggle | default | ADR-0008 |
| D3 | Light-tier `checks` budget | Max 1 vs max 2 micro-predictions | Existing `stale-writeback.json` light variant carries 2 checks; max 2 prevents breaking it while keeping light tier concise | Max 2 checks in light tier (recommend 1) | default | none |
| D4 | Working-memory chunk guardrail enforcement | Non-blocking `NOTE` vs hard `FINDING` | User requires soft guidance without breaking existing pages | Non-blocking `NOTE` when >5 items/group or >5 active nodes/step | default | none |

## 6. Open questions

| # | type | question | why it matters | recommendation (proceeding with this) | answered |
|---|---|---|---|---|---|
| Q1 | must-ask | What recurring spend may this add (a monthly ceiling, or 'existing infrastructure only')? (§0b `ask.cost-ceiling`) | blocks `ready` until answered with ASK(<answer>) in §0b | Existing infrastructure only ($0 recurring spend; offline stdlib CLI + self-contained HTML) | yes |
| Q2 | must-ask | Must any browser, device or OS outside the defaults (Browserslist `defaults`, current and previous major OS) be supported? (§0b `ask.unusual-targets`) | until answered, work proceeds on the recommendation, marked ASSUMED(...) in §0b | Browserslist defaults + responsive <640px, dark mode, reduced motion, offline HTML | no |

## 7. Edge cases

| # | source | edge case | why it gets missed | status | test / reference |
|---|---|---|---|---|---|
| E1 | universal | Concurrent duplicate request (double-click, retried POST) | happy path is single-threaded in the author's head | covered | repeated clicks on Delta/Full toggle, journey stepper, Reveal button, and lens filters are idempotent (`tests/flow/readable-probe.js`) |
| E2 | universal | Partial failure mid-operation | multi-step writes are written as if atomic | covered | `flow build` refuses any scenario with findings before writing `index.html` or `explain.md` (`tests/test_flow.sh`) |
| E3 | universal | Downstream dependency times out | local dev is always fast | n/a(offline self-contained HTML and local CLI with no network dependencies; mermaid CDN already fails open to source) | — |
| E4 | universal | Downstream returns malformed or unexpected shape | the type says it cannot happen | covered | wrong-type fuzzing loop + seeded bad cases for `visual_aids`, `evolution`, `lenses`, `callouts`, `checks` in `tests/test_flow.sh` |
| E5 | universal | Empty, single-item, and very large collections | examples always have 3 items | covered | empty/over-budget `visual_aids`, 1-stage and 5-stage `evolution`, 0 and >4 `lenses`, >5 items/group working-memory notes tested in `tests/test_flow.sh` |
| E6 | universal | Unauthorized and wrong-tenant access | only the authorized path is exercised | n/a(single-user local static walkthrough with no auth or multi-tenancy) | — |
| E7 | universal | Clock skew, DST boundary, timezone of the caller | the author's machine is UTC | n/a(scenario clock is relative simulated milliseconds with no wall-clock dependency) | — |
| E8 | universal | Input at boundary sizes and with unicode/emoji/RTL | tests use ascii names | covered | max-length, over-max, `ja`/CJK text, and script-tag/HTML-comment escaping tests in `tests/test_flow.sh` |
| E9 | universal | Rate limit or quota exhausted | quota is never hit in dev | n/a(no external API calls or quotas) | — |
| E10 | universal | Rollback path actually works | rollback is written, never run | covered | omitting new keys / `layout` reverts to classic output; verified by existing classic and readable cases in `tests/test_flow.sh` |

## 8. Verification plan

| # | check | command | gate | covers |
|---|---|---|---|---|
| V1 | skill & index lint | `python3 scripts/lint_skills.py && python3 scripts/check_index.py` | pre-commit | AC-10 |
| V2 | unit & property tests | `node --test tests/flow/reduce.test.mjs tests/flow/system.test.mjs` | pre-commit | AC-2, AC-9 |
| V3 | full flow suite + Chrome probes | `bash tests/test_flow.sh` | pre-PR | AC-1, AC-2, AC-3, AC-4, AC-5, AC-6, AC-7, AC-8, AC-9 |
| V4 | picture & readable benchmark | `node tests/flow/bench-picture.mjs --cases tests/flow/system/bench-cases.json` | pre-PR | AC-1, AC-2, AC-9 |

## 9. Rollout and reversal

| aspect | plan |
|---|---|
| feature flag | All new schema fields (`visual_aids`, `evolution`, `lenses`, `callouts`, `callout`) are opt-in per page; dual-entry activates only on `"layout": "readable"` pages |
| migration | Additive schema 1 only; no migration required |
| rollback | Delete new optional keys from a `scenario.json` (or `git revert` the feature commit) to return to prior behavior |
| blast radius if wrong | Local HTML/Markdown build output for `100x explain` pages only; zero impact on other skills or runtime services |

## 10. Security

Assets: user browser session opening locally generated `index.html` and markdown viewers rendering `explain.md`. Trust boundary: untrusted/semi-trusted `scenario.json` text (and PR snippets read via git) rendered into DOM, inline SVG, and JSON script payload. Top abuse cases: (1) XSS via HTML/SVG injection in new text fields (`visual_aids`, `evolution`, `lenses`, `callouts`, `callout`) — mitigated by using `document.createElement` / `textContent` (`h()`/`txNode()`) in `flow-player.js`, XML-escaping (`esc()`) in `system-map.js`, and `<` -> `\u003c` escaping in `flow.py` `build()`; (2) closing script-tag or HTML-comment breakout in embedded JSON — mitigated by `flow.py` payload escaping; (3) unknown/injected keys — rejected by `check_keys` in `flow.py`.

## 11. Privacy

N/A because `100x explain` runs locally offline on repository or user-provided scenario data, collects no personal data, sends no telemetry, and stores only local UI theme/language preferences in `localStorage`.

## 12. Observability

N/A because `100x explain` is a local CLI and offline static page generator with no server process; build/check diagnostics go to stdout/stderr (`--json` supported) and rendered pages expose `<html data-flow-ok="true" data-flow-steps="...">` or `data-flow-error` for automated verification.

## 13. Migration

N/A because all changes are additive optional fields on `schema: 1`; existing `scenario.json` files require no migration.

## 14. Cost

N/A because the feature uses Python stdlib, vanilla JS/CSS, and local offline HTML with zero external services or recurring spend.
