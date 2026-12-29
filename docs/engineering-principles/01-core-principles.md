[Index](INDEX.md)

# Core engineering principles

**Answer:** 24 principles for any language: one owner per fact, no hard-coded values,
typed errors with codes, layers, bounded work, readable code, enforced rules.
Each says what to do, what a violation looks like, how to check.
Language rules are [parked](04-evidence-and-adoption.md#parked-language-specific-rules).

How to use it: reading a diff, run the [no-dig test](03-no-dig-test.md) and walk the
chapter that matches the change. Writing code, read the chapter before you start. A
principle is a default, not a law: a deviation is allowed when the line says why
(`shortcut: <limit>, <upgrade trigger>`, see CP-17).

**Scale tier first.** Apply the cards by tier (`scale-appropriateness`), and name the
failure a card prevents before adopting it. At `prototype`: CP-02, CP-04 (a plain list of
code constants is enough), CP-06, CP-08, CP-11, CP-12 (caps only), CP-15 and CP-17. The
rest arrive from `small` as the failure they prevent appears. Machinery (ratchets, layer
tests, a debt ledger, a code catalogue test) starts at `growth`.

**Weight (proposed).** A smell from CP-02, CP-04, CP-06, CP-08, CP-11, CP-12, CP-14 or CP-20
in a diff should be fixed before merge. A smell from any other card is a request.

**Applicability.** CP-08, CP-11, CP-13 and CP-20 assume a server with a database and several
tenants. A library, CLI or mobile app takes the idea (validate at the edge, bound the work)
and skips the rest.

**Terms.** *Ratchet*: an allowlist of today's violations that may only shrink. *Debt ledger*:
a list of marked shortcuts with their upgrade triggers. *Seam*: a declared place where a
second variant plugs in. *Composition root*: the one place that builds objects and passes
them their dependencies. *Gateway*: the one module that calls a third party. *Outbox*:
write the event in the same transaction as the data, publish it afterwards. *YAGNI*: do not
build what nobody needs yet.

## Contents

| Chapter | Answers |
|---|---|
| [A. Truth](#a-truth-one-owner-no-literals) (CP-01 to CP-03) | Where does a fact live, and how do I stop copying it? |
| [B. Errors](#b-errors) (CP-04 to CP-06) | How must a failure be named, carried and reported? |
| [C. Structure](#c-structure) (CP-07 to CP-10) | Which layer does what, and where may variation go? |
| [D. Load and scale](#d-load-and-scale) (CP-11 to CP-14) | What stops a feature falling over at ten times the data? |
| [E. Readability and restraint](#e-readability-and-restraint) (CP-15 to CP-17) | Can a stranger read it, and did I build only what was needed? |
| [F. Gates and hygiene](#f-gates-and-hygiene) (CP-18 to CP-24) | Which rules must a machine enforce, and how do changes stay whole? |
| [Tensions](#tensions-between-principles) | When two principles pull apart, which wins? |

Each card has: **Rule**, **Do**, **Smell** (what a reviewer sees when it is broken),
**Check** (how to prove it, in any language), and **Already in 100x** (the existing skill
rule this builds on; this document adds to those rules and replaces none).

---

## A. Truth: one owner, no literals

### CP-01 One owner per fact

**Rule.** Every fact the system relies on has exactly one owner. Everything else imports,
generates or looks it up; nothing copies it.

**Do.**
- Name the owner for each kind of fact: closed value sets (status, role, type), limits and
  defaults, error codes, API shapes, permissions, feature flags, user-facing copy, design
  tokens, SQL fragments that define a business meaning ("a ready item").
- Cross-boundary shapes (API request and response, events, error envelope) live in one
  dependency-free contract that client and server both consume. Generate the client; never
  hand-edit generated output.
- A rule that must be true in two runtimes (for example web and mobile) is written once and
  generated, or tested for equality in CI.

**Smell.** The same literal, regex, URL, limit or error name in two files; a frontend constant
that mirrors a backend class name by hand; a copied rule that drifts (two clients
with two different limits); a second copy of the instruction file.

**Check.** Regenerate and diff in CI (a non-empty diff fails); a test that imports the owner
and asserts consumers use it; for a value (a limit, a rate), grep for the literal and expect
one hit, in the owner. An identifier such as a code is referenced on purpose by the
catalogue, the throw site and the tests, so check it with the regenerate-and-diff instead.

**Already in 100x.** `pr-review` structure pass (one row, review only). There is no
author-side rule yet, which is the gap this card closes.

### CP-02 No hard-coded values

**Rule.** A value that carries meaning or may change is a named constant, a config entry or a
catalogue key. Never an inline literal.

**Do.**
- **Numbers**: a name, a unit and a reason ("`MAX_PAGE_SIZE = 100`, protects the database").
- **Strings that are identifiers** (status, event name, header name, route, queue name): a
  constant or a member of a closed type; the compiler or a lint can then see every use.
- **Strings a person reads** (UI copy, emails, error text shown to users): a message key
  resolved from a catalogue; code never contains the sentence.
- **URLs, hosts, buckets, feature flags**: config (CP-03), never code.
- Allowed literals: the `code-craft` rule 15 exemptions (`-1`, `0`, `1`, `2`, `100`, `1000`,
  array indexes, tests) and `""`. If you hesitate, name it.

**Smell.** `if status == "ready"` repeated; `timeout=5` with no unit; a user-facing
sentence inside a handler; the same colour hex in many style files; `env == "production"`
inline in three guards.

**Check.** A literal scan scoped to the domain layers (numbers in comparisons and timeouts,
repeated strings of 3+ characters); an i18n lint that fails on untranslated copy; CP-18 turns
the scan into a ratchet so it only ever gets stricter.

**Already in 100x.** `code-craft` rule 15 and `craft_check --only magic-number` (advisory,
Python and JS/TS only); `frontend-engineer` agent i18n row.

### CP-03 Configuration: read once, validate at boot, inject

**Rule.** The process environment is read in exactly one module, validated at startup, and
handed to everything else as a typed object. A bad config stops the process before it serves
traffic.

**Do.**
- One config module owns every environment variable; the rest of the code never touches the
  environment directly.
- Declare each variable's type, default and whether it is required per environment.
  Unknown or renamed variables under the app's own prefix (or keys in its config file) fail
  at boot so a stale note cannot linger; the platform's own variables are left alone.
- Secrets come from the environment or a secret store, never from code or logs (a redacted
  type keeps them out of error text).
- Non-secret per-environment values (bucket names, flags) may live in reviewed code as a map
  with an explicit safe default for an unknown environment.
- Code that runs before the config exists (crash reporter, tracer) is the only exception, and
  says so on the line.

**Smell.** `getenv("X")` deep in a service; a variable read in code but absent from the
validation schema (a missing value is only found in production); a feature flag hard-wired
as `if env == ...`.

**Check.** Grep for direct environment reads outside the config module and expect only the
named exceptions (list each language's forms: `os.environ`, `getenv`, `os.Getenv`,
`os.LookupEnv`, `process.env`, `ENV[...]`, `ENV.fetch`, and names imported from those modules); a boot test that starts with a missing required variable and expects a
clear failure.

**Already in 100x.** Stack rows only (`reviewers/nestjs.md`, `reviewers/django-fastapi.md`);
`app-security` rule 11 (secrets from env). No generic rule yet.

---

## B. Errors

The full design is in [02-error-model.md](02-error-model.md). The three rules below are the
summary every change must satisfy.

### CP-04 Typed errors with stable codes

**Rule.** A failure that a caller, a client, an alert or a person may act on is an instance
of the project's error type: a stable **code**, a **category**, a fixed developer **message**,
a **message key** for the person, bounded structured **details**, and the wrapped **cause**. The edge handler derives
`retryable` from the category (see the error model). Never a bare `Error("something failed")`.

**Do.**
- Codes live in one catalogue (CP-01). A code is never renamed, and is never the name of the
  class or exception that carries it.
- Clients branch on the code, never on message text or class name.
- Plain fail-fast assertions are still fine for programmer errors that no caller handles (an
  impossible branch, a violated invariant). They end as an internal error (see CP-05).

**Smell.** `raise Exception("...")`, `throw new Error("...")`, `errors.New("...")` returned
across a package boundary; `if "not found" in str(e)`; a client that switches on a class
name copied by hand.

**Check.** A scan for bare error construction in the domain and service layers with a ratchet
allowlist (CP-18); match each language's constructors, subclasses included (`TypeError`),
and exempt wrapping such as `fmt.Errorf("...: %w", err)`; a test that every code in the catalogue has a description, category and
message key, and no two share a value.

**Already in 100x.** `code-craft` rule 8 (typed taxonomy), `api-contract` rule 5 (stable
`type` or code), `reviewers/go-service.md` and `reviewers/nestjs.md` rows. No generic scan
and no catalogue rule.

### CP-05 One translation point at the edge

**Rule.** Exactly one place turns any failure into the public error shape. Internals
never reach the caller.

**Do.**
- A single handler (a filter, middleware, interceptor or top-level recover) maps
  `category` to the transport status and writes one envelope for the whole product.
- Unknown failures become a generic internal error with a correlation id; the real text goes
  to the log, not the response.
- Entry points do three things only: decode, call one service, translate errors. Behaviour
  lives in the service so every caller (web, mobile, CLI, job, agent tool) gets it.

**Smell.** Two or three different error JSON shapes in one product; a controller building its
own error body; a stack trace or SQL text in a 500 response; business rules inside a handler.

**Check.** Grep for error-body construction outside the handler; an e2e test that a forced
internal failure returns the generic envelope with no internal text.

**Already in 100x.** `code-craft` rule 8; `reviewers/nestjs.md:29` (global filter, NestJS only).

### CP-06 Never swallow; wrap the cause; report once

**Rule.** An error is handled, translated or re-raised. It is never dropped. A wrapper keeps
the original as its cause.

**Do.**
- Create the error where the failure happens; translate it only at the edge.
- A message is fixed or built from attributes, never from the cause's text.
- Report to the error tracker once, with context, and only for real faults (server errors,
  upstream faults), not for user mistakes or expected refusals.
- Keep personal data out of logs, tracers and crash reporters; log identifiers, not names,
  emails or tokens.
- Cancellation is not an error.

**Smell.** Empty `catch`/`rescue`/`except`; `catch` that logs and returns `null`; the same
failure logged at three layers; an alert fired by a validation error.

**Check.** The `bare-except` check (blocking) flags empty handlers in Python and JS/TS; a
handler that logs and then returns a default is not flagged, so review for log-and-continue.
A lint that requires a cause on every wrapped error does not exist in this plugin yet.

**Already in 100x.** `code-craft` rule 8 and `craft_check bare-except` (blocking, Python and
JS/TS); `observability-design` rules 3 to 5.

---

## C. Structure

### CP-07 Layers have a direction

**Rule.** Code is arranged in layers (edge, service, data access, integrations); each layer
may call only the one below it, and each kind of effect lives in exactly one layer.

**Do.**
- Edge: decode and validate input, call one service, shape the output, translate errors.
- Service: the rules. Data access: queries, owned by the module that owns the data.
- A module exports services, not its repositories. Third-party calls go through one gateway
  that sets a timeout, maps errors, validates the response and states a page cap.
- Write the dependency rule as a test that discovers its targets from disk and fails when it
  finds none (so it cannot pass vacuously).

**Smell.** A controller that imports a repository; a service that reads the HTTP request; a
raw upstream `fetch` in three feature modules; a layering rule that lives only in a wiki.

**Check.** An architecture test or import lint per rule (CP-18); module visibility in the
language where it exists.

**Already in 100x.** `code-craft` rule 7 (review), `frontend-architecture` rules 1 to 4
(blocking `fe_layers_check`). No backend layering rule outside the NestJS stack card.

### CP-08 Validate at the boundary, then trust

**Rule.** Every external input (request, message, file, upstream response, environment) is
parsed once at the boundary into a typed value with a type, a range and a length bound.
Inside the boundary the value is trusted.

**Do.**
- Allow-list fields; reject unknown ones (no mass assignment).
- Bound every number and collection: id ranges that match the storage type, page limits,
  array sizes, string lengths.
- The tenant and the user come from the verified session, never from the request body;
  a cross-tenant lookup answers "not found", not "forbidden".
- Treat third-party responses as untrusted input.

**Smell.** `body: any`; a numeric path parameter with no range; the tenant id read from a
query string; validation repeated deep in the service because the edge did not do it.

**Check.** Edge tests for each bound; one cross-tenant test per query.

**Already in 100x.** `baseline` item `api.boundary-validation`, `app-security` rules 4, 5, 14.

### CP-09 Dependencies come from outside

**Rule.** Time, randomness, network, file system, logger and configuration are passed in or
injected, not reached for as globals.

**Do.**
- A service declares what it needs; the composition root supplies it. Tests supply fakes.
- Wrap a third party behind a port you own (see CP-07 gateway).

**Smell.** `now()` or `random()` called inside business logic; a test that patches a module
global; `console.log`/`print` as logging.

**Check.** Lint bans on the global calls in domain code; tests run with a fixed clock.

**Already in 100x.** `test-design` rules 6 (own a port in front of a third party) and 9 (no real clock).

### CP-10 Extensibility through declared seams

**Rule.** Variation goes behind an interface that advertises what each variant can do.
Core code branches on **capability**, never on vendor, tenant or type name.

**Do.**
- Add the seam when a second real variant exists, in the product today or in the same
  change. Otherwise write the direct code (CP-17).
- Use a registry or table for "one entry per variant", so adding a variant is one new
  entry plus one new file, with no edit to shared code.
- Declare only what a variant really supports; never emulate a missing capability silently.
- Route by instance (this provider), not by kind (all providers of type X).

**Smell.** `if provider == "x"` in shared code; adding a variant means editing six files; an
interface with one implementation and no second planned; a god `switch` on a type string.

**Check.** The "add a case" drill: list the files a new variant would touch. More than the
new file plus one registry line is a finding.

**Already in 100x.** None as a positive rule (only `minimal-diff` rule 3 "do not build it
early"). This card adds the other half: when a seam is earned.

---

## D. Load and scale

State the expected load tier first (`scale-appropriateness`). These rules are cheap at every
tier; the costly machinery (caches, queues, sharding) is not.

### CP-11 No N+1: fetch per page, not per row

**Rule.** A loop never makes a query or a remote call per item. Fetch the whole page in one
call (`IN (...)`, join, batch endpoint, data loader).

**Do.**
- Batch to the upstream's stated page size and name that size.
- Fan-out work is bounded: a concurrency cap and a deadline.
- A known N+1 you cannot fix now goes in the debt ledger with a trigger (CP-22).

**Smell.** `await`/call inside a `for` over rows; a serializer that lazily loads a relation;
list endpoints whose latency grows linearly with page size.

**Check.** A query-count assertion in a test for each list endpoint; N+1 detection enabled
in test and CI, not only in development.

**Already in 100x.** `performance-budgets` rule 4 and `perf_check n-plus-one`.

### CP-12 Everything is bounded

**Rule.** Every page, retry, timeout, payload, queue, cache, concurrency level and log field
has an explicit, named limit.

**Do.**
- Server-side maximum page size, even when the client asks for more.
- Every outbound call has a timeout. Every retry has a count and backoff and is safe to
  repeat (CP-14).
- Name each limit in the constants module with its reason (CP-02).
- Streams have back-pressure; caches have a size and an expiry.

**Smell.** A list endpoint with no maximum; `while True` retry; a call with the library's
default (often infinite) timeout; unbounded in-memory accumulation.

**Check.** `perf_check no-timeout` and `unbounded-query` where they exist (a plain grep
flags a call whose timeout is on the next line); a test that asks for a page larger than
the cap and gets the cap.

**Already in 100x.** `performance-budgets` rules 6, 7, 9 and `perf_check unbounded-query`,
`no-timeout`; `api-contract` rule 7.

### CP-13 Performance is a number

**Rule.** "Fast enough" has a number, a place it is measured, and a gate where practical.

**Do.**
- State the budget (latency percentile, payload bytes, rows scanned) in the spec.
- Every filter and join column that serves a hot query has an index, tenant column first in
  multi-tenant tables; confirm with the query plan, not by guessing.
- A cache is never the source of truth: its key contains the tenant and a schema version, it
  has an expiry, and its failure falls back to the database (fail open).
- Measure on the pull request when you can (a wire-size or query-count report).

**Smell.** "Should be fast"; a cache with a key that omits the tenant; a hot query with a
sequential scan; a cache outage that becomes an application outage.

**Check.** `EXPLAIN` in the PR for a new hot query; budget tests; a test that the cache can
be disabled with reads still working.

**Already in 100x.** `performance-budgets` rules 5, 6, 11; `data-modeling` rule 10 (and rule 11 for foreign keys);
`distributed-correctness` rule 11.

### CP-14 Side effects survive retries

**Rule.** Anything that changes the world (a charge, a message, a write to another system)
is safe to repeat, or is guarded by an idempotency key. Anything that waits on another
system has a timeout.

**Do.** Write the change and the outgoing event in one transaction (outbox) rather than two
writes. Make consumers tolerate duplicates and reordering.

**Smell.** "Exactly once" assumed; a retry loop around a non-idempotent call.

**Check.** A test that delivers the same message twice.

**Already in 100x.** `distributed-correctness` rules 2, 3, 6, 7; `api-contract` rules 6, 9.

---

## E. Readability and restraint

### CP-15 Readable without digging

**Rule.** A new reader can say what a unit does, what can fail, and what it needs from
the signature, the name and the immediate lines. No hop to another file is required to
understand the unit itself. The [no-dig test](03-no-dig-test.md) is the measure.

**Do.**
- Names state intent (`calculate_late_fee`, not `process`); booleans read as predicates;
  functions start with a verb; abbreviations are established domain terms only.
- One level of abstraction per function. Return early; keep nesting at or under 4.
- Defaults to aim for, not caps: a function fits one screen (about 60 lines), takes at
  most five parameters, groups parameters that travel together into one value.
- Signatures carry the data shape and the failure modes (types, or a one-line doc where the
  language has no types). Money, ids and durations are types, not raw numbers.
- File and folder names predict content: a reader can guess where a thing lives.
- No clever one-liners, nested ternaries, double negatives, hidden global state or
  action at a distance.

**Smell.** A reviewer has to open three files to learn what a function returns; a function
named `handle` or `process`; a `data`/`info`/`manager` noun; a comment that translates the
code line by line.

**Check.** The no-dig test on every non-trivial diff; the `craft_check` names, length,
params and nesting signals where the language is supported.

**Already in 100x.** `code-craft` rules 1 to 6, 10, 14; `reviewers/_code-craft.md`.

### CP-16 Comments say why, briefly

**Rule.** The code says what. A comment says what the code cannot: a constraint, an external
quirk, an invariant, a trade-off. One or two lines.

**Do.** Delete narration and commented-out code. A TODO carries a link to an issue.

**Smell.** `// increment i`; section divider banners; a comment that disagrees with the code.

**Check.** A lint on low-value comments and on bare TODOs; `bloat_check commented-code`.

**Already in 100x.** `code-craft` rule 10, `minimal-diff` rule 10, AGENTS.md rule 11.

### CP-17 The simplest thing that is correct

**Rule.** Before writing code, climb the ladder and stop at the first rung that works.
But never cut the floor.

**The ladder.** (1) Is it needed at all? (2) Does the repo already do it? (3) Does the
language or platform provide it? (4) Is there an installed dependency that does it?
(5) Can it be one line? (6) Only then write the minimum code.

**The floor (never cut).** Validation at a boundary, handling of data loss, security, and
accessibility. Simplicity never pays for these.

**Do.**
- Fix a root cause once, in the shared code; search every caller first. Moved code keeps its
  guards.
- Name a deliberate shortcut where you take it: `shortcut: <the limit>, <what triggers an
  upgrade>`, and record it in the debt ledger (CP-22).

**Smell.** An abstraction with one user; a config option nobody asked for; a wrapper that
only renames; the opposite: "temporary" code with no limit and no trigger.

**Check.** `bloat_check`; review asks "what would break if this were deleted?".

**Already in 100x.** `minimal-diff` rules 1 to 10 (see [Tensions](#tensions-between-principles)
for the duplication threshold).

---

## F. Gates and hygiene

### CP-18 A rule is a check or it is a suggestion

**Rule.** A standard that matters is a failing build, lint or test. A rule stated only in a
document decays.

**Do.**
- A lint rule is an error or it is off. Warnings fail nothing, so nobody fixes them.
- Every suppression carries its reason on the line and triggers a human look.
- Turn a rule that was broken once into a test that discovers its targets from disk and
  asserts the target list is not empty.
- Adopt a new rule on an existing codebase with a ratchet: an allowlist of today's
  violations that may only shrink.
- Write the standard once and point humans, agents and bots at the same file.

**Smell.** A "complexity" check set to warn; CI that runs with the diagnostic level raised
to hide findings; an `.md` rule with no test; a suppress-all comment.

**Check.** The gate list in CI matches the rules list; a deliberately broken sample proves
each check can fail.

**Already in 100x.** AGENTS.md rule 13 (never suppress a check), `audit_ci_gates.py`.

### CP-19 Tests that can fail

**Rule.** A permanent test must meet both conditions: it catches a realistic regression
that types, schemas, lint and the existing tests would miss, and the failure would reach
users or sits in a high-consequence area (security, data loss, migrations, protocol
correctness). One-off proof that a change works (a screenshot, a benchmark, a manual run)
belongs in the pull request, not in the suite.

**Do.**
- Name a test as a claim about behaviour; assert what a caller or user observes.
- Use the real datastore for constraints, concurrency and filters; use in-memory fakes and
  recorded real responses instead of hand-written mocks.
- Never wait on time (sleeps, polling). Wait on an event. A flaky test is a defect, not a
  retry setting.
- A regression test fails on the base commit and passes on the fix.
- Zero new tests is a valid outcome when nothing new can break.

**Smell.** A test with no assertion; a mock that re-implements the code under test; `sleep(2)`;
a skipped test with no issue link.

**Check.** Run the new test against the base commit and see it fail; a mutation spot-check.

**Already in 100x.** `test-design` rules 1 to 12; `minimal-diff` rule 5; `fails_without_fix.py`.

### CP-20 Identity, tenancy and authorisation are explicit

**Rule.** Every route states its access policy. Tenant and user identity come from the
verified session. Every data query is scoped to the tenant.

**Do.** No global default that silently allows. A test reads the framework's route metadata,
so a deleted guard turns the build red. A cross-tenant test per query.

**Smell.** A new route with no policy; `findById(id)` with no tenant filter; policy ordering
that exists only in a comment.

**Check.** The per-route wiring test; one cross-tenant test per query.

**Already in 100x.** `app-security` rules 1 to 6; `baseline` multi-tenant items.

### CP-21 Observable by default

**Rule.** One logger, structured, carrying a correlation id; log decisions and outcomes,
not payloads.

**Do.** Stable field names; levels mean something; redaction in the logger, not at call
sites; each request is traceable from edge to data store.

**Smell.** `print`/`console.log`; free-text messages with interpolated ids; a different
logger per module.

**Check.** The linter's print rule where one exists (`no-console`, `T201`, `forbidigo`), or a
grep for the language's print functions in non-test code, which is noisy for strings and
Ruby's `p`; a log-shape test.

**Already in 100x.** `observability-design` rules 3 to 5.

### CP-22 Changes are whole, and gaps are written down

**Rule.** A change is complete for every consumer it touches. Accepted shortcuts and known
gaps are recorded with a trigger to revisit.

**Do.**
- Before done, list every consumer (clients, agents, jobs, reverse paths, docs) and either
  update it or name the exception ("surface parity").
- One problem per pull request; cleanup goes in its own.
- A known gap gets a ledger entry: what, cost, trigger to revisit. A "legacy freeze" names an
  owner and an expiry, otherwise it silently becomes permanent.
- A migration is hand-reviewed, has a reverse, runs forward on a blank database and backward
  once in CI.
- Documentation records decisions and traps, not what the code already shows.

**Smell.** A fix that works on the path tested and is missing everywhere else; a TODO with no
trigger; a "temporary" module now carrying production traffic.

**Check.** The pull request template lists consumers; the debt ledger has no entry without a
trigger.

**Already in 100x.** `decision-records`, `release-rollout`, `data-modeling` expand/contract
rules, `minimal-diff`.

### CP-23 A new dependency is a proposal

**Rule.** Adding a package is a decision that is asked for, not a side effect of a change.

**Do.** Check maintainers, licence, install scripts, size, and whether the platform already
does it. Record the choice.

**Smell.** A lockfile diff in a feature pull request.

**Check.** `dependency-vetting`; a CI rule on manifest changes.

**Already in 100x.** AGENTS.md rule 12, `dependency-vetting` rules 1 to 8.

### CP-24 One canonical copy of every instruction

**Rule.** Project rules live in one file. Tool-specific files (for each agent or editor) are
thin pointers to it. A rule that must be hand-synced in two places will drift.

**Do.** Check that pointer files stay pointers. Give each rule a stable id so a project
can say "overrides CP-xx, because ...".

**Smell.** Three copies of the coding rules, edited by hand.

**Check.** A CI check that every secondary instruction file contains only a pointer.

**Already in 100x.** `agent-instructions` skill; this repo's own `CLAUDE.md`;
`scripts/check_agents_md.py`, which warns when `CLAUDE.md` is long and never mentions
`AGENTS.md`. It is a heuristic, not a pointer-only gate.

---

## Tensions between principles

| Pull | Resolution |
|---|---|
| CP-04 typed errors vs CP-17 simplest thing | Typed errors where a caller, client, retry or alert must branch. A programmer-error assertion that no caller handles may stay a plain fail-fast error. |
| CP-01 one owner vs CP-17 no early abstraction | Duplicated **facts** (a limit, a code, a literal set) are centralised at the second use. Duplicated **logic** waits for the third use, and only if the copies change together. |
| CP-10 seams vs CP-17 YAGNI | A seam needs a second real variant, in the product today or in the same change. Without one, write the direct code and note where the seam would go. |
| CP-18 enforce everything vs reality | Adopt with a ratchet. An advisory check is acceptable for a new rule for one release, with a date it becomes an error. |
| CP-18 a rule is an error vs advisory by design | A check stays advisory when its signal is a heuristic and a human decides (`code-craft` rules 3 to 6, 12, 14 and 15 say so). Write the reason on the rule. Anything mechanical with near-zero legitimate exceptions is an error. |
| CP-19 test keep bar vs coverage targets | Keep the bar: justify each permanent test. A coverage number rewards tests that cannot fail. |
| CP-19 keep bar vs "every changed behaviour gets a boundary and a negative test" (`reviewers/_engineer-standards.md` row 17, `test-design` rule 1) | Row 17 says what a behaviour change must cover; the keep bar says which cases earn a permanent place. A boundary or authorisation test for changed behaviour is high-consequence, so it stays. A cosmetic tweak or one-off proof does not. |
| CP-15 readability vs CP-13 performance | Write the readable version, measure, then optimise the measured hot path and say so in a comment (CP-16). |

The duplication threshold in the first row is open in the existing guidance: see
[open items](04-evidence-and-adoption.md#open-items).
