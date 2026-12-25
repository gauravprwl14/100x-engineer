[Index](INDEX.md)

# The no-dig test: can a stranger read it without digging?

**Answer:** a five-question cold read. A reviewer new to the module reads only the diff and
answers five questions without opening another file. Each "had to dig" is one hop; two or
more hops is a finding. It turns "is this readable?" into a score. This is the measure for CP-15.

The metric is an engineering version of the old joke "WTFs per minute": how often a reader
stops and asks what the code is doing.

## Contents

| Section | Answers |
|---|---|
| [The five questions](#the-five-questions) | What does the reviewer ask, and what passes? |
| [Scoring](#scoring) | How is a hop counted and when does it block? |
| [Smells that cause digging](#smells-that-cause-digging) | What usually forces the hop? |
| [Defaults to aim for](#defaults-to-aim-for) | Which sizes and counts are reasonable starting points? |
| [Locatability](#locatability-finding-the-code-in-the-first-place) | Can a reader guess where a thing lives? |
| [Review comment template](#review-comment-template) | How to write the finding so it is actionable |
| [Limits](#limits) | What this test does not prove |

## The five questions

Read the unit once. Close the other tabs. Answer from what is in front of you.

| # | Question | Passes when | The dig it prevents |
|---|---|---|---|
| 1 | **What does it do?** | The name and the first lines say it in one sentence | Reading the body, then the callers, to guess the purpose |
| 2 | **What goes in and what comes out?** | Types or a one-line doc show the shape, units and ranges | Opening the callee or a test to learn the return value |
| 3 | **What can go wrong?** | Failure modes are visible: typed errors named, early returns, a documented condition | Reading every callee for an unexpected throw |
| 4 | **Where do its inputs come from, and what does it touch?** | Dependencies are parameters or named collaborators; no hidden global, clock or environment | Grepping for who sets a global |
| 5 | **How would I add one more case?** | One obvious place: a table row, a registry entry, a new file | Tracing the whole flow to find where to edit |

A reviewer who needs the answer from another file records one hop per question and writes
down which file.

## Scoring

| Result | Meaning | Action |
|---|---|---|
| 0 to 1 hops across the five | Reads cold | Pass |
| 2 to 3 hops | Some digging | Request names, a type, or a one-line doc on the unit |
| 4 or more, or a hop on question 3 or 5 | The structure hides things | Request a restructure; do not merge as is |

Question 3 and question 5 are weighted: hidden failure modes cause incidents, and a hidden
extension point causes shotgun edits.

## Smells that cause digging

| Smell | Hop it causes | Fix |
|---|---|---|
| Vague noun or verb: `data`, `info`, `manager`, `handle`, `process` | Q1 | Rename for intent: `calculate_late_fee` |
| Boolean parameter that selects a code path (`save(x, true)`) | Q1, Q2 | Two named functions, or an options object |
| Return type is a loose map or `any` | Q2 | A named type; units in the name or type |
| Money, ids or durations as raw numbers | Q2 | Small types (`Money`, `TenantId`, `Duration`) |
| A function mixes validating, parsing and looping | Q1 | One level of abstraction; extract until each reads at one altitude |
| Deep nesting, flag variables threaded through loops | Q1 | Guard clauses and early returns |
| Silent `catch`, or an error swallowed into `null` | Q3 | Typed errors (CP-04); handle or re-raise |
| Reads the environment, clock or a global inside logic | Q4 | Inject it (CP-09) |
| Hidden side effect in a getter-like name | Q4 | Name the effect: `save_and_notify` |
| Behaviour switched on a type or vendor string in shared code | Q5 | Capability and registry (CP-10) |
| A literal or limit repeated or unexplained | Q2, Q5 | Named constant with a reason (CP-02) |
| Reaching through collaborators (`a.b.c.d()`) | Q4 | Ask the neighbour; give it a method |
| Comment narrating each line | Q1 | Delete it; fix the names instead |
| Cleverness: nested ternary, double negative, one-line regex chain | Q1 | Plain statements |

## Defaults to aim for

Thresholds are signals to look harder, not hard caps. The existing `craft_check` tool
measures these for Python and JS/TS.

| Signal | Default | Source |
|---|---|---|
| Function length | about 60 lines (real range 40 to 100) | `code-craft` rule 3 |
| Parameters | at most 5; group those that travel together | `code-craft` rule 4 |
| Nesting depth | at most 4 | `code-craft` rule 6 |
| Name length | grows with scope; short names only in short scopes | `code-craft` rule 14 |
| Comment | why, 1 to 4 lines | CP-16 |

Hard size limits are a weak lever: T3 Code, which gates nearly everything else with lint,
sets none and carries files of tens of thousands of lines (see the evidence file). Use the
no-dig test as the measure; use the numbers to decide where to look first.

## Locatability: finding the code in the first place

A reader digs before reading when they cannot guess where code lives.

- One folder per feature, with the same internal layout everywhere (edge, service, data,
  errors, constants, tests). After seeing one feature, the reader can predict the next.
- File names state content (`invoice-item.repository`, `refund-policy.error`), not role
  alone (`utils`, `helpers`, `common`).
- A "utils" file is a smell: if it is small, put the code next to its only user; if it is
  shared, name it for what it does.
- The route-to-database path of a typical request is written down in one diagram and fits in
  five or fewer files.
- Documentation holds what the code cannot show: decisions and traps. Do not document what
  a reader can see in the code (it goes stale).

## Review comment template

Findings must be specific enough to act on, per the review rule "no concrete failing case,
no finding".

```text
No-dig: Q3 (what can go wrong). `charge()` can raise an upstream timeout, but nothing in the
signature or the docstring says so; I had to read `gateway.send()` to find it.
Suggest: raise a typed `PAYMENT_UPSTREAM_TIMEOUT` and name it in the docstring.
```

One finding per question, ordered correct, safe, load, tested, readable, lean.

## Limits

- It tests the first read of one unit. It does not prove the design is right, or that the
  code is fast or correct; those are other chapters.
- It depends on the reviewer being genuinely new to the code. The author cannot run it on
  their own work; ask a teammate or a fresh agent that has not seen the conversation.
- A highly domain-specific unit may need domain knowledge. Count a hop only for what a
  reader with the domain knowledge would still need to look up.

## Sources

- Review ordering and "no concrete failing case, no finding": DietrichGebert/ponytail@c01848810e99:skills/ponytail-review/SKILL.md:61 (every finding needs a concrete case).
- Thresholds and name rules: `skills/code-craft/SKILL.md` rules 1 to 6, 10, 14.
- One level of abstraction, split by job rather than by line count: DietrichGebert/ponytail@c01848810e99:skills/ponytail-review/SKILL.md:56-57.
- Readable control flow (early return, no nested ternary, no unchecked escape hatches) is a
  rule on three of our own platforms: SOURCE: original (private-codebase review; not published).
- Cold-read method and hop score: SOURCE: original.
