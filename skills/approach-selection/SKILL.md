---
name: approach-selection
description: >
  Decide between options — which database, ORM (Prisma vs TypeORM), queue, state manager,
  monolith vs service, library vs hand-rolled: weighted scoring that favours reversible choices.
  Not for the record (→ decision-records).
---

# Approach selection

An agent asked to "add caching" will pick something and implement it confidently. The
risk is not that it picks badly — most options work — but that it picks without
recording why, so nobody can tell later whether the constraint that justified it still
holds.

This makes the choosing explicit, cheap, and re-examinable.

## Trigger

**Fire when:** you are about to choose between two or more approaches that both work;
adding a dependency, a datastore, a protocol, an architectural boundary.

**Do not fire when:** the codebase already made this choice — follow it. Consistency
beats a marginally better option, and re-deciding a settled question is how codebases
end up with three HTTP clients.

## The method

**Step 1 — fit filter (pass/fail).** Does the option actually solve the stated problem,
not a bigger one, within the stated constraints? A failing option is out, whatever it
would score: a cheap, reversible option that does not solve the problem must not win on
points. Do-nothing is usually `fail` unless the status quo is now acceptable.

**Step 2 — score the survivors 1-5**, in this order of weight:

| weight | criterion | the question |
|--:|---|---|
| ×3 | **reversibility** | if this is wrong in 3 months, what does undoing it cost? |
| ×3 | **blast radius** | when it fails, who is affected and how badly? |
| ×2 | **moving parts** | how many new things can now break or need operating? |
| ×2 | **already in use** | does this repo/team already run it in production? |
| ×1 | **exit cost** | how much of the design leaks into the rest of the system? |

Highest weighted score among fit-passing options wins; choosing another needs a
recorded override reason. Fit is a filter, never a weight. In an ADR (`decide new`)
every option carries `"fit": "pass"` or `"fail"`, and may carry `"scores"` (1-5 per
criterion above); `decide lint` rejects a record where no option passes, a chosen
option that fails fit, or a chosen option below the top fit-passing score with no
`override_reason`. On a tie, apply the tie-breaks in order:

1. The **reversible** option.
2. The option with **fewer moving parts**.
3. The option **already running** in this codebase.
4. The **more boring** option — longer track record, more people who know it.

## The default bias

Absent a specific reason, prefer: **the boring, reversible, already-present option
with the fewest new moving parts.** State the reason when you depart from it. This
bias exists because the failure mode of agent-chosen architecture is uniformly
*over*-selection — a queue where a function call works, a service where a module works.

`<root>` below is the records root: `docs/engineering/` by default, or `.100x.json`
`{"root": "..."}` at the git root, or `HUNDREDX_ROOT_DIR` (`docs/OPERATING-MODEL.md` §8).

## Rules

1. Record every choice with at least two options, and a concrete reason each rejected
   option lost. An option listed with no downside was not considered.
   *Enforced by:* `100x decide lint`

2. Name the single deciding factor for the winner. If you cannot name one, the options
   were equivalent — take the default bias and say so.
   *Enforced by:* `100x decide lint` (chosen option requires `why`)

3. Record the assumption the choice rests on, with what would falsify it.
   *Enforced by:* `100x decide lint` (requires `revisit_when`)

4. Do not choose for a requirement nobody stated. Scale, multi-region and
   extensibility are requirements only if written down.
   *Enforced by:* review — the spec's scope table is the authority

5. Escalate to a human only when the choice is **both** hard to reverse **and** high
   blast radius **and** has no clear winner. Otherwise take the default and record it.
   *Enforced by:* review

6. When the repo already made this choice, follow it. Departing needs an ADR that
   supersedes the earlier one.
   *Enforced by:* `100x decide trace <path>` before choosing

7. Prefer the option you can verify. An approach you cannot test is worse than a
   slightly weaker one you can.
   *Enforced by:* the spec's verification plan must name a command for the chosen path

8. Apply fit as a pass/fail filter before scoring, and choose the top fit-passing score
   or record why not. In a PRD the audit recomputes every weighted score.
   *Enforced by:* `100x prd audit <root>/prds/<name>`

9. A brief for a person has a plain first sentence, a happy and a negative case per option,
   exactly one Recommended option, a runner-up with a number or cited fact, a "what would
   flip this" line, every id defined at first use, and a diagram that covers the steps.
   *Enforced by:* `100x decision_brief_check <brief.md>`

## Putting the choice to a person

When a choice goes to the user, whether they must pick or only need to see why you did, write
a brief they can read cold. A week of real sessions had about 9 "I don't understand" replies
in 36 flagged corrections, and 29% of recommendations were pushed back: ids nobody had seen
defined, no worked example, a diagram missing a step the text names, and a pick that never
said why the runner-up lost (`SOURCE: original`, the maintainer's own flagged corrections, 2026-12).

```text
<one plain sentence: the cause or the ask>
### Option A: <name> (Recommended)      one heading per option, exactly one marked
- Happy: <a concrete case where it works>
- Negative: <a concrete case where it breaks>
Runner-up: Option B loses because <a count, a measured value or a `file/path`>
What would flip this: <the observable condition that changes the pick>
```

Define every id, acronym and option letter where it first appears. When the brief walks
through a flow, draw it as a mermaid block carrying every step the text names. Run
`100x decision_brief_check` on the brief and fix each finding before you send it.

## Verify

```bash
# has this already been decided here?
100x decide trace src/<area>/<file>
grep -rniE "redis|kafka|rabbit|postgres|mysql|mongo" --include="*.json" --include="*.toml" . | head

# record the decision with its options and scores
100x decide new "Cache layer for product reads" --affects "src/catalog/**" --tag backend

# the record must survive lint: >=2 options, fit on each, why_not on every reject,
# falsifiable assumption, chosen = top fit-passing score or override_reason
100x decide lint

# the brief a person will read must pass before you send it
100x decision_brief_check brief.md

# recurring stack-level choices already have defaults — check before deriving one
ls reviewers/                       # per-stack "Approach selection" tables
grep -A3 "Approach selection" reviewers/<stack>.md
```

Feature-level choices also have pre-answered defaults: `scripts/data/decisions_required.json`
carries 24 recurring decisions across 8 feature kinds, each with a recommendation and
the factor that would change it.

## Failure modes

This skill rejects:

- **A choice with one option recorded.** `decide.py lint` calls this "not a decision"
  and exits non-zero.
- **A rejected option with no `why_not`** — it was listed, not considered.
- **A winner with no deciding factor.**
- **An assumption with no `revisit_when`**, so nothing will ever prompt a re-check.
- **A winner that fails fit** — high reversibility and few moving parts, but it does not
  solve the problem. Points cannot buy back a failed filter.
- **A chosen option below the top score with no override reason**, or a weighted score
  that does not add up.
- **Choosing for unstated scale.** A queue introduced for throughput nobody specified
  is three new failure modes bought with imaginary money.
- **Silently re-deciding a settled question**, producing a second way to do the same
  thing in one codebase.
- **Asking the human** about a cheap, reversible choice. That is what defaults are for,
  and an agent that asks constantly is not working independently.

**Honest limitation:** the scoring is a structured judgement, not a measurement. Two
engineers will score the same options differently and both be defensible. What the
method guarantees is that the reasoning is *written down and falsifiable* — not that
it is optimal. The enforcement is on the record's completeness, never on the choice.

**No diagram step here, deliberately.** A choice between options is compared on the
scoring table, not a flow — a sequence diagram of "call Redis vs call Postgres" adds
nothing a table row doesn't already say. If the *chosen* approach turns out to have
a non-obvious flow worth drawing, that happens downstream in `feature-planning`
(rule 5) or `codebase-comprehension`, once there is code or a planned flow to diagram.
A brief that walks a person through a flow is the exception (rule 9).

## Next

Record the winner with `decision-records` (`decide.py new` already opened the record —
fill it in). If the choice was made mid-feature-plan, return to `feature-planning`'s
edge-case table. Implementation then follows the normal path to `diff-review` and
`verification-gate`.

## Scale

`solo` and up. At `solo` the value is memory: you will not remember in six months why
you picked this. At `small-team` it is alignment. At `org` the decision log outlives
the people, which is when rule 3 becomes the important one.

## Sources
- Per-stack approach-selection tables with defaults: `reviewers/*.md`
  (`## Approach selection` in each).
- Per-feature-kind decision defaults: `scripts/data/decisions_required.json`.
- Precedent for recording rejected proposals rather than only accepted ones:
  `research/37-findings-review-governance.md` (ADR/RFC practice).
- The reversibility-first weighting, the default bias, and fit as a pass/fail filter
  (owner-approved decision e): `SOURCE: original`.
