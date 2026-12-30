# Writing standard

**Answer:** lead with the answer, size the text to the change, and put proof next to every
claim. This covers PR bodies, commits, review comments, replies, docs, specs, READMEs, reports,
chat answers and code comments. `100x prose_check` lints it; it warns and never blocks.

Good and bad PR bodies use the same links, tables and code blocks. Proportion and proof are
what separate them: best bodies ran a median 812 chars for 315 diff lines, worst ones 4,420
for 107. `SOURCE: original (private-repo PR communication survey: 120 human PRs, 251 inline review comments)`

## Core rules

| # | rule | enforced by |
|---|---|---|
| 1 | Lead with the answer: the first lines say what changed or what is true | `summary-first`, review |
| 2 | Size fits the change: a PR body is at most max(2500, 12 × diff lines) chars, image lines not counted | `body-budget` |
| 3 | A paragraph is at most 3 lines and 300 chars; past that, use bullets | `long-paragraph` |
| 4 | Why is 1 sentence with a link to the issue or decision | `missing-issue-link`, review |
| 5 | What is bullets of behaviour, including what is NOT done; a bullet is ≤ 160 chars | `long-bullet` |
| 6 | "verified/tested/confirmed/passed" only next to a command and its output, a sha, a link or a file:line | `claim-without-evidence` |
| 7 | No self-ticked boxes, no "This PR…" or "Successfully" filler | `self-ticked-box`, `filler-phrase` |
| 8 | No history, timeline or process notes (audit rounds, shas, warning counts) and no restating the diff; link the decision | `history-section`, `heading-overload`, review |
| 9 | Show structure: a table for 3+ items across 2+ attributes, a diagram for a flow or state | review |
| 10 | Links over prose: point at the issue, file:line or doc instead of retelling it | review |

Rules 2 and 8 come from the survey: history sections appeared in 24% of the worst bodies and 0%
of the best; an unbacked "verified" in 56% and 3%. Google asks for a first line that stands alone
and a body that says what and why (google/eng-practices@master:review/developer/cl-descriptions.md).

## Per output

**PR description.** The repo's own PR template wins on headings; fill its sections with this
content. PR text is always English. Do not tick a test box you did not run.

The Summary opens with the reason, then says what changed. Under 100 diff lines keep to the
Summary and the last two sections below, with no diagram. A visible UI change adds Before /
after and Try it as a user: four headings at most, so Not verified is a bold line.

```text
Refs #<issue>                        (or: Closes #<issue>; stacked: "Merge after #<PR>")
## Summary
<the reason first: the problem or root cause; then what this does. 3 sentences at most>

**Intent:** <who ends up able to do what, and the one thing left alone on purpose. 1 line>
| Part | Change |                    (Adds, Changes, Removes, Does not touch: 2 to 5 rows)
## Root cause
<fixes and refactors: what was wrong and why, 1 to 3 sentences>
## How it works
<100+ diff lines only: one mermaid diagram when logic, flow or structure changes>
## What changed
| Area | Change |                    (or at most 6 bullets of behaviour)
## Before / after
| | Before | After |                 (UI changes: images dragged into the box; else "No user-facing change")
## Try it as a user
<UI changes: a persona with a small mission, 3 to 5 steps, one of them the mischief step
(double click, back button, slow network, wrong input); else "No user-facing change">
| Do this | You should see | Result |    (Result: what you saw and where, or "not run")
## Verified
<env>: `<command>` → <result line>. Real app: yes / no
## Not verified / follow-ups
- <real gap or deferred item> → #<issue>
```

Enforced by `ui-without-images` and `ui-without-try-it` when the diff changes web UI files
(`.tsx`, `.css`, Rails and Angular views, …).

`local-image` flags an image at a local path, which renders broken on GitHub. Screenshots go in
the body, never in a commit; `100x pr_images` gets them there.

**Review comment.** One comment, one ask. Tag severity first, show what breaks, then the fix.
Explain the reasoning and label severity (google/eng-practices@master:review/reviewer/comments.md).

````text
[MUST|SHOULD|NIT|ASK] <one-line claim>
<input> → <failure> (<file>:<line>)
<evidence: command + 1–3 output lines, or a doc link>
```suggestion
<fix>
```
<one question, or "ignore if intended">
````

Enforced by `review-comment-no-severity`, `review-comment-no-scenario` (MUST/SHOULD) and
`review-comment-multi-ask`. A failure scenario was in 31% of threads that got a fix and 0% of
threads that ended in a clarification request (survey above).

**Closing report.** A turn that handed work to agents, or was woken by a finished
background task, ends with these four parts so the reader can act without asking for status.
Each "needs you" item stands alone: a reader who skipped the rest of the turn understands it.

<!-- closing-report:start -->
```text
**Done**: what now exists, one line each, with its proof (PR link, `command` → result, screenshot); a status table goes here
**Decided for you**: each choice made without asking: the choice, why in one sentence, how to undo it
**Needs you**: at most 3, blocking first; each in plain words with an example, the options, and your pick
**Next**: what runs next, and what it waits on
```
Write "none" for an empty part. Never name an internal id (R3, F7, B11, a task number)
without saying what it is.
<!-- closing-report:end -->

Enforced by `hooks/closing_report.py` on answers of 800+ characters in such turns.

| output | shape | enforced by |
|---|---|---|
| commit message | Conventional Commits `<type>(<scope>): <imperative summary>`; body says why in 1–3 lines, then `Closes #N` (conventional-commits/conventionalcommits.org@master:content/v1.0.0/index.md) | `long-paragraph`, review |
| reply to a review comment | `Done in <sha>: <what changed>; covered by <test>.` or `Kept: <measured reason> (<evidence>). Follow-up: #<issue>.` | `reply-fixed-no-sha` |
| docs, specs, READMEs, reports | a 2–5 line answer or summary table first; long-doc index rules are OPERATING-MODEL §9 | `summary-first` |
| chat answer | the answer in the first sentence, then only what the reader acts on | `long-paragraph`, `filler-phrase`, `answer-not-first`, `unexplained-id` |
| inline code comment | why, not what, in 1–2 lines; link the issue or decision instead of narrating (`code-craft` rule 10) | `code-comment-narration` |

## Pages and explanations

For anything that teaches a reader something new: an explanation in chat, PR text that explains a mechanism, an explainer page. Evidence and its limits: `research/40-findings-reader-first-writing.md`.

| # | rule | enforced by |
|---|---|---|
| 1 | The first sentence, and the first screen, state the verdict | `summary-first`, review |
| 2 | A heading states what the section found (`Retries cause the double charge`, not `Analysis`) | review |
| 3 | Define each term in plain words where it first appears | review |
| 4 | Introduce about four new ideas per screen at most; group or split the rest (a heuristic, not a measured limit) | review |
| 5 | A number that carries the point gets a comparison or a picture (`4 s, up from 1 s`) | review |
| 6 | Explaining a mechanism takes one worked example with a named case, followed start to end | review |
| 7 | Every visual teaches something the reader needs; delete decoration | review |
| 8 | End with the decision or ask, then what was not verified | review |
| 9 | A page longer than about three screens has a contents list or section links | `check_index` (repo docs), review |
| 10 | Put expert detail in a later or collapsed layer, so a newcomer can stop before it and an expert can jump to it | review |

## One vocabulary map

Each tool keeps its own terms; these rows say which ones mean the same thing.

| meaning | `_evidence-labels` | comprehension | pr-review `evidence.type` | §3 `confidence` | learn |
|---|---|---|---|---|---|
| opened or ran it, with file:line or command | `Verified` | `verified` | `ran`, `read` | `definite` | `Verified` |
| deduced from names or structure | `Inferred` | `inferred` | `inferred` | `probable` | `Inferred` |
| unchecked or unresolved | `Uncertain` | `inferred` | `assumption` | `possible` | `Uncertain` |
| a source's opinion, not a fact | — | — | — | — | `Speaker's view` |

| meaning | comment tag | `diff-review` | pr-review `review.json` | §3 findings | Conventional Comments |
|---|---|---|---|---|---|
| must change before merge | `[MUST]` | blocking | `issue`, `blocks: merge` or `rollout` | `blocking: true` | `issue (blocking)` |
| should change, not blocking | `[SHOULD]` | should-fix | `issue`/`suggestion`, `blocks: none`, `major`/`minor` | `blocking: false`, `major`/`minor` | `suggestion` |
| take it or leave it | `[NIT]` | optional | `suggestion`/`nit`, `blocks: none` | `minor`/`trivial` | `nitpick` |
| needs an answer | `[ASK]` | question | `question`, `status: question` | a `questions[]` entry | `question` |

Labels: https://conventionalcomments.org; Google's `Nit:` and `Optional:` map to `[NIT]`.
