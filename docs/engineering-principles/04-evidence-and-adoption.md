[Index](INDEX.md)

# Evidence, gaps and adoption

**Answer:** the principles come from ponytail, T3 Code and an audit of our own platforms.

- ponytail is a "don't over-build" ruleset; it says almost nothing on scale or extensibility.
- Our platforms are strong where a machine enforces a rule and weak on error codes: none has a catalogue.
- Below: evidence, gaps, parked language rules, open decisions.

## Contents

| Section | Answers |
|---|---|
| [Sources and method](#sources-and-method) | What was read, at which version, how? |
| [What ponytail showed](#what-ponytail-showed) | Does it cover scalability and readability? What did we take? |
| [What T3 Code showed](#what-t3-code-showed) | Which of its standards are portable, and how are they enforced? |
| [What our platforms showed](#what-our-platforms-showed) | Which standards repeat across platforms, and where do they fall short? |
| [Principle to evidence](#principle-to-evidence) | Which source backs each principle? |
| [Parked language-specific rules](#parked-language-specific-rules) | What waits for the per-language guides? |
| [Open items](#open-items) | What needs a decision or a follow-up change? |
| [Not verified](#not-verified) | What this research did not check |

## Sources and method

| Source | Version read | How |
|---|---|---|
| DietrichGebert/ponytail | `c01848810e99` (2026-12-14) | Shallow clone, read as data (nothing run); skills, rules, contributing guide; sampled 15 merged PRs and issues |
| andypitcher/ponytail-sec, ilindaniel/ponytail-lite | `067f37398ac6`, `e7b42dc2d384` | Same; siblings, not the original author |
| pingdotgg/t3code | `8dac317c` | Shallow clone, read as data; agent rules, internals docs, lint and CI config; 41 merged PRs for review themes |
| Our own platforms | Main branches, 2026-12-24 | Read-only review of code and configuration across backend, web, mobile and infrastructure repositories. SOURCE: original (private-codebase review; not published). Platform names, paths and exact counts are left out of this public repository |
| This plugin | `1bb4697` | Existing skills and reviewer cards, to avoid duplicating them |

A count of "N call sites" comes from a text search, not a semantic analysis.

## What ponytail showed

**Premise check.** ponytail ("the laziest senior dev in the room") is mostly an
anti-over-engineering ruleset. Its review checklist has one Scale item ("a query per item",
"lists that only grow", skills/ponytail-review/SKILL.md:40-42). A search of its skills and
agent file found no rule on pagination caps, retries, timeouts, idempotency, logging, naming
or layering, and extensibility is treated as a smell. It enforces nothing on user code: its
checks are on its own prompt files. Absence is a finding: do not cite it as a scalability
standard.

**What we took.**

| Idea | Where it lives in ponytail | Our principle |
|---|---|---|
| The ladder: needed, in repo, in platform, installed dependency, one line, minimum code | DietrichGebert/ponytail@c01848810e99:skills/ponytail/SKILL.md:27 | CP-17 |
| The floor that is never cut: validation at boundaries, data-loss handling, security, accessibility | skills/ponytail/SKILL.md:44 | CP-17 |
| `shortcut: <limit>, <when to upgrade>` markers, harvested into a debt ledger | skills/ponytail/SKILL.md:42, skills/ponytail-debt/SKILL.md | CP-17, CP-22 |
| Fix the root cause once in shared code; moved code keeps its guards | skills/ponytail/SKILL.md | CP-17 |
| Findings ordered correct, safe, load, tested, fast, lean; each needs a concrete failing case | skills/ponytail-review/SKILL.md:12, :61 | [no-dig test](03-no-dig-test.md) |
| Split by job, never by line count | skills/ponytail-review/SKILL.md:56-57 | CP-15 |
| Rule text is code: one canonical file, copies checked in CI, changes measured before merge | .github/CONTRIBUTING.md; scripts/check-rule-copies.js | CP-18, CP-24 |

**Tension recorded.** ponytail says "no abstraction, wrapper, type conversion ... nobody
asked for", which collides with a mandated typed error model. The resolution in
[01-core-principles.md](01-core-principles.md#tensions-between-principles) uses ponytail's
own carve-out (validation and error handling at trust boundaries): typed errors where a
caller branches, plain fail-fast elsewhere. Its benchmark figures are the vendor's own and
were not independently checked.

## What T3 Code showed

Its rules are written for AI agents first, and are enforced mechanically more than by
people: a custom lint plugin, about 160 diagnostics from a typed-effects plugin, strict
compiler settings, a dead-export check, performance budgets in CI, and review bots that
read the docs as a rubric. Human review comments are rare; bots carry most review.

| T3 Code standard | Reference | Portable form | Our principle |
|---|---|---|---|
| One contracts package shared by every client and server; shared logic never copied into an app | pingdotgg/t3code@8dac317c:AGENTS.md:60, :63 | One owner per fact | CP-01 |
| Entry points decode, call one service, translate errors | docs/internals/02_effect-services.md:15-22 | Thin edge, behaviour in the service | CP-05, CP-07 |
| Failures are typed with structured attributes, keep the cause, message never built from the cause | docs/internals/02_effect-services.md:126-139 | Typed error model | CP-04, CP-06 |
| Time, randomness, network and logging come from the environment, not globals | docs/internals/02_effect-services.md:77-80; lint bans | Inject dependencies | CP-09 |
| "A rule is an error or it is off: warnings fail nothing, so nobody fixes them" | vite.config.ts:458 | No advisory checks | CP-18 |
| Every suppression states why; adding one blocks auto-approval | AGENTS.md:156; require-suppression-reason; .macroscope/approvability.md:5-7 | Reasoned escape hatches | CP-18 |
| Comments only for what code cannot show, 4 lines max | AGENTS.md:155; no-low-value-comments | Comments say why | CP-16 |
| Test keep bar; no sleeps or polling; fakes and recorded real responses over mocks; a ratchet for legacy | docs/internals/15_testing.md | Tests that can fail | CP-19 |
| Performance budgets as CI gates; everything bounded | docs/internals/16_performance-regressions.md | Performance is a number | CP-12, CP-13 |
| Surface parity: update every client in the same change | AGENTS.md:54-67; PR template | Changes are whole | CP-22 |
| Capabilities declared by each provider; no vendor special cases in shared code | docs/internals/03_providers.md:3-5 | Declared seams | CP-10 |
| Docs record decisions and traps, never plans or catalogues | AGENTS.md:99-113 | Document what code cannot show | CP-22 |
| Secrets as a redacted type; no raw payloads or signed URLs in errors or logs | prefer-redacted-config; 02_effect-services.md:133-137 | Redaction | CP-03, CP-06 |
| User-facing copy externalised and checked in CI | i18n check; no-untranslated-copy | Message keys | CP-02 |

**Absent in T3 Code** (so we do not cite it for these): file or function size limits
(some files exceed 19,000 lines), a magic-number lint, a coverage target, a commit-message
linter, an N+1 rule by name (performance is gated by wire-size and query-count benchmarks
instead), and a human-written style rubric for naming.

**Review themes**, 41 merged pull requests sampled, mostly bot comments: a failure or stale
state shown as success or empty (8); lifecycle, race and cleanup of long-lived work (5);
one client missing from a cross-client change (5); low-value permanent tests (5); platform
edge cases (3); data integrity across concurrent writes (3); security and privacy (2);
performance (2).

## What our platforms showed

Standards that repeat on three or more of our platforms, in different languages, and so
became core principles:

| Standard (language-agnostic) | Platforms (of 6) | Principle |
|---|---|---|
| One canonical instruction file; tool-specific files are thin pointers | 4 | CP-24 |
| Freeze legacy: no new code in the legacy zone | 4 | CP-22 |
| Layers have a direction; effects live in one layer | 6 | CP-07 |
| The API spec is the source; generated code is never hand-edited; CI checks no diff after regeneration | 3 | CP-01 |
| No hard-coded copy, paths, colours or magic values; use the registry | 5 | CP-02 |
| Readable control flow: early return, no nested ternary, no unchecked escape hatch | 3 | CP-15 |
| Report errors once with context, never swallow, no personal data in crash reporters | 5 | CP-06 |
| Lists are paged with a named cap; batch or eager-load | 4 | CP-11, CP-12 |
| A new dependency is a proposal | 5 | CP-23 |
| Tests assert what callers observe; no fixed sleeps | 5 | CP-19 |
| Secrets and personal data are never committed or logged; one validated place for env | 5 | CP-03 |

Where a backend service is strongest, a machine enforces the rule: one catch-all error
handler, architecture rules written as failing tests that assert their target list is not
empty, a per-route guard wiring test, a branded tenant id type, one outbound gateway with a
timeout, migrations run forward and back in CI, and N+1 queries kept to a single ledgered case.

**Gaps that shaped the principles:**

| Gap | What it means | Principle |
|---|---|---|
| No platform has typed errors with a stable code catalogue; error shapes differ inside one product; clients match on class names copied by hand | A client cannot branch on a stable code; a rename breaks the API silently | CP-04 to CP-06, [error model](02-error-model.md) |
| Gates are declared but soft: advisory complexity checks, an analyser with no failure threshold, a linter that runs only in local builds, an infrastructure repository with no CI | A rule that does not fail the build decays | CP-18 |
| Hard-coded copy and values persist beside a registry; a documented i18n choice is not what the code does | The registry exists but is not enforced | CP-02 |
| Environment access ranges from one validated module to scattered reads; some variables are missing from the validation schema | A missing value is found in production | CP-03 |
| N+1 detection runs in development only on one platform; another has no page-size cap constant | The cap and the detector are not in the gate | CP-11, CP-12 |
| The same rule lives in two homes and drifts | Drift | CP-01, CP-24 |
| "Legacy" modules called disposable now carry production traffic | A freeze without an owner or expiry becomes permanent | CP-22 |
| Stack decisions recorded as bans without reasons | Rules without reasons are not portable | CP-22 |

## Principle to evidence

| Principle | ponytail | T3 Code | Our platforms | Already in 100x |
|---|---|---|---|---|
| CP-01 One owner | yes (one canonical rule copy) | yes (contracts) | yes | one review row |
| CP-02 No hard-coded values | no | lint for copy; named constants by convention | yes, uneven | rule 15, advisory |
| CP-03 Config | no | yes (typed config, redacted secrets) | yes, uneven | stack rows |
| CP-04 Typed errors, codes | tension | yes (tagged errors; the tag names the error; no separate catalogue) | **gap** | partial |
| CP-05 One translation point | no | yes | yes (one platform) | NestJS only |
| CP-06 Never swallow | no | yes (cause lint) | yes | yes |
| CP-07 Layers | no | yes | yes | partial |
| CP-08 Validate at boundary | yes (never cut) | yes | yes | yes |
| CP-09 Inject dependencies | no | yes | partial | one row |
| CP-10 Declared seams | **discouraged** | yes (capabilities) | partial | **none** |
| CP-11 N+1 | one bullet | benchmarks | yes | yes |
| CP-12 Bounded | no | yes | yes | yes |
| CP-13 Performance is a number | "judge against load" | yes (CI budgets) | partial | yes |
| CP-14 Retries | no | partial | n/a | yes |
| CP-15 Readable | partly (split by job) | partial | yes | yes |
| CP-16 Comments | no | yes (lint) | n/a | yes |
| CP-17 Simplest thing | **core** | yes (yagni) | n/a | yes |
| CP-18 Machine-enforced | yes (benchmarked rules) | **core** | uneven | partial |
| CP-19 Tests | one test per risky logic | **core** | yes | yes |
| CP-20 Tenancy | no | n/a | yes | yes |
| CP-21 Observability | no | yes | yes | yes |
| CP-22 Whole changes, ledger | debt ledger | surface parity | yes | partial |
| CP-23 Dependencies | no | yes | yes | yes |
| CP-24 One instruction file | yes | yes (pointer) | yes | yes |

## Parked language-specific rules

Not in the core. Each goes in a per-language guide later; this list is the intake.

| Language or area | Rules collected so far |
|---|---|
| TypeScript | Strictest compiler flags; no `any`; explicit return types; named exports; subpath exports instead of barrels; `null` versus `undefined` convention; regex literals for static patterns |
| React and web | Container and presentation split; no default exports; memoisation only with a reason; CSS modules over CSS-in-JS; viewport and device gates; flex and percentage sizing traps |
| Typed-effects libraries (TypeScript) | Tagged errors and catch combinators; service layers; the single-runtime boundary; the global-ban lint list |
| Kotlin and Android | No custom operators or `Pair` returns; limits on scope functions; one DI framework; Compose conventions (modifier first, previews) |
| Swift and iOS | Shorthand syntax rules; weak capture only when needed; module assembly pattern; Swift Testing and stubbed network |
| Ruby and Rails | Models hold logic, no new generic `utils` or services folder; delayed enqueue after commit for replica lag; request specs instead of controller specs; schema tool and `ignored_columns` before a drop |
| Python | Typed settings module; narrow `except`; framework exception handler per the error model |
| Go | Sentinel errors with `%w`; context first; error as value mapped once at the edge |
| Terraform | Thin root over modules; state per component; name-based cross-root references; plan in CI |
| Tooling | Linter configuration and plugin choices per language; knip-style dead-code checks |

## Open items

| # | Item | Why it is open | Suggested next step |
|---|---|---|---|
| 1 | Duplication threshold: `minimal-diff` rule 3 says second caller, `reviewers/_engineer-standards.md:14` says third | The [tensions table](01-core-principles.md#tensions-between-principles) reconciles them (facts at the second, logic at the third), but the two existing files are not edited here | A follow-up change that edits both files to match |
| 2 | The four engineer agents read only `reviewers/_engineer-standards.md`, not this folder | New principles do not reach agents until a row links here | A follow-up that adds rows linking to the chapters (CP-01 to CP-04, CP-10 first) |
| 3 | `craft_check` covers Python and JS/TS only; the other languages have no signal for bare errors or literals | The principles say "check", but a Go or Ruby repo has no tool here | Choose a free, local pattern scanner per language, or extend `craft_check` |
| 4 | No platform has an error code catalogue | Adopting the [error model](02-error-model.md) is a design and migration decision per platform | Pilot on one backend service: write the first ten codes, then decide |
| 5 | Per-language guides | Order of work is a product decision | Suggested order by usage: TypeScript, Ruby, Kotlin, Swift, then Go and Python |
| 6 | Metric name: "code DWT" is read as "WTFs per minute" | The original wording was ambiguous | Confirm or rename [the no-dig test](03-no-dig-test.md) |
| 7 | CP numbering and wording | A new principle gets a new number; an edit that changes meaning supersedes (do not renumber) | Keep ids stable once merged |

## Not verified

- The ponytail and T3 Code claims are from reading their repositories at the versions above.
  No repository's tools, hooks or scripts were run.
- ponytail's benchmark numbers are its own.
- Internal counts come from text searches and are rounded. Some enforcement settings (module
  boundaries, mobile CI workflows, coverage configuration) were not opened. One further
  internal service was not audited.
- The principles have not been applied to a real change yet; this is documentation only,
  with no tool or check added.
