---
name: pr-description
description: >
  PR description, pull request body, commit message or review reply: reason and intent first,
  summary table, root cause, a diagram when logic changes, before/after images for UI, a
  "Try it as a user" walkthrough, real output under Verified, no process noise. Not for reviewing a PR (→ pr-review).
---

# PR description

A reviewer reads the body before the diff, so a body longer than the change or a "verified"
with no proof costs every reviewer time. The shared rules and templates are in
[`docs/WRITING.md`](../../docs/WRITING.md); this skill is the procedure that applies them and
the check that measures the draft.

## Trigger

**Fire when:** writing or editing a PR description or pull request body (`gh pr create`,
`gh pr edit`), a commit message, or a reply to a review comment on your own PR.

**Do not fire when:** reviewing someone else's PR (→ `pr-review`) or your own diff before
pushing (→ `diff-review`); designing the repo's PR template or merge checks
(→ `review-gates`); proving work is done before commit (→ `verification-gate`).

## Steps

| # | step |
|---|---|
| 1 | Read the repo's PR template if one exists (`.github/pull_request_template.md`, `.github/PULL_REQUEST_TEMPLATE/`, `docs/`); its headings win |
| 2 | Compute the diff size: `git diff --shortstat <base>...HEAD`, insertions + deletions = N. Find the issue number in the commit messages (`git log <base>..HEAD`) |
| 3 | Pick the shape by N: under 100 lines use the short form below; 100 or more use the full template in `docs/WRITING.md`. Either way the Summary opens with the reason |
| 4 | Run `100x prose_check --kind pr --diff-lines N body.md` (commits: `--kind commit`; replies: `--kind reply`) |
| 5 | Fix what it reports, or keep a finding only with a reason you can state |
| 6 | Write the Summary with its **Intent:** line (rule 12). For a change a user can see, write the "Try it as a user" steps (rule 13) and run them yourself in the real app before opening the PR |
| 7 | Under Verified, paste the commands you ran and their output lines; never tick a test box you did not run |

## Short form (under 100 diff lines)

```text
Refs #88

## Summary
The invite email went out twice on a double click, because the Send handler had no guard while
the request was in flight. The button now disables itself until the request settles.

**Intent:** a manager who clicks too fast sends one invite, not two. Retry on failure is untouched.

## Try it as a user
You are Maya, a manager who sends a lot of invites and clicks too fast.

| Do this | You should see | Result |
|---|---|---|
| Type a colleague's email, click Send once | "Invite sent" toast, one email arrives | saw it, local app |
| Now hammer Send five times in a row (the mischief step) | Button greys out after click one, still one email | saw it, local app |
| Set the network to Slow 3G and send | Button stays grey until the toast shows | not run |

## Verified
`pnpm vitest run InviteForm` → 6 tests passed.
**Not verified:** the Slow 3G step above, and a request slower than 10 s: the button stays disabled, no test.
```

Four headings is the most a PR under 100 diff lines keeps (`heading-overload`), so Not verified
is a bold line here; Before / after, when images are needed, is the fourth heading.

## Screenshots

For a visible change (rule 11). The one upload is the user's browser attaching files in
GitHub's PR editor; `100x pr_images` never uploads, calls `gh` or touches the network.

| # | step |
|---|---|
| 1 | Save shots outside the repo (or the project's configured folder) as `before/<screen>.png` and `after/<screen>.png`: same page, state and width; `<screen>@mobile` / `<screen>@desktop` names the width |
| 2 | `100x pr_images plan <dir> --out <dir>/m.json`, plus `--report T1.json` for an agent report's `artifact` shots. Fix every error (not an image by its first bytes, over 10 MB); read every warning (widths differ, a before with no after) |
| 3 | Ask the user before uploading: list the staged files, name the PR, and say GitHub will host them. No yes, no upload |
| 4 | In the user's signed-in browser, with whatever browser tool the session has (Chrome DevTools MCP `upload_file` on the editor's file input, Playwright `setInputFiles`): open the PR, Edit the description, attach the staged files one at a time in plan's order, wait until each shows its `user-attachments` URL, save the textarea's text to `uploaded.txt`, then Cancel the edit so the browser saves nothing |
| 5 | `100x pr_images urls m.json uploaded.txt --out u.json` (exit 1 on a missing, extra or non-GitHub URL), `100x pr_images render m.json u.json --body body.md` (between `<!-- pr-images:start -->` markers, after Summary; re-runs replace it), `100x pr_images check body.md` |
| 6 | Update the PR with the repo's normal PR tool, run by the agent (`gh pr edit --body-file body.md`), never by the script |

## Rules

1. The repo's own PR template wins on headings; fill its sections with the WRITING.md content
   rather than adding a second set of headings.
   *Enforced by:* review
   `SOURCE: original (private-repo PR communication survey: 120 human PRs, 251 inline review comments)`: default AI headings in place of the
   team's template broke the team's reading habit.

2. The body is at most max(2500, 12 × diff lines) chars; image lines are not counted. Under
   100 diff lines it is short: Summary (with its Intent line) and Verified, with Not verified as
   a bold line. A visible UI change adds Before / after and Try it as a user, four headings at
   most, and nothing else. Cut process notes, history and restated diff first.
   *Enforced by:* `100x prose_check --kind pr --diff-lines N` (`body-budget`, `history-section`)
   `SOURCE: original (private-repo PR communication survey: 120 human PRs, 251 inline review comments)`: best bodies ran a median 812 chars for
   315 diff lines, worst ones 4,420 chars for 107.

3. The first line closes or links the issue. The Summary opens with the reason: the problem
   or, for a fix or refactor, the root cause, in one sentence. A second sentence says what
   changed and starts with a verb ("Adds…", "Replaces…"), never "This PR…". A 2–5 row table (Adds, Changes, Removes, Does not touch) comes only when the change
   spans several parts, and a Root cause section only on a PR of 100 or more lines.
   *Enforced by:* `100x prose_check --kind pr` (`missing-issue-link`), review
   The description must stand on its own for a future reader
   (google/eng-practices@master:review/developer/cl-descriptions.md).

4. Every "verified", "tested", "confirmed" or "passed" sits next to the command and its output,
   a sha, a link or a file:line. No ticked boxes the agent did not run.
   *Enforced by:* `100x prose_check --kind pr` (`claim-without-evidence`, `self-ticked-box`)
   `SOURCE: original (private-repo PR communication survey: 120 human PRs, 251 inline review comments)`: an unbacked "verified" was in 56% of
   the worst bodies and 3% of the best.

5. A commit subject follows Conventional Commits, `<type>(<scope>): <summary>`, and the body says
   why in 1–3 lines.
   *Enforced by:* `100x prose_check --kind commit`; the type prefix by review
   conventional-commits/conventionalcommits.org@master:content/v1.0.0/index.md

6. A reply to a review comment says `Done in <sha>: <what changed>` or `Kept: <measured reason>
   (<evidence>)`.
   *Enforced by:* `100x prose_check --kind reply` (`reply-fixed-no-sha`)
   `SOURCE: original (private-repo PR communication survey: 120 human PRs, 251 inline review comments)`: 42% of the 238 author replies cited a
   commit.

7. PR text is always English, whatever language the conversation is in.
   *Enforced by:* convention
   `SOURCE: original` (a user decision for this plugin).

8. A PR of 100 or more diff lines that alters logic, a request flow, a data path, state or
   module structure shows it in one mermaid diagram of how it works now: a flowchart for
   decisions, a sequence for calls between services, at most 10 nodes, plain-word labels. A
   smaller PR, or a copy, style or rename change, gets no diagram. A stack of 3+ PRs gets a table.
   *Enforced by:* review
   `SOURCE: original` (a user decision, 2026-11-26, from a review of recent PR bodies).

9. Show structure instead of telling it: a table for 3+ items across 2+ attributes, a diagram
   for a flow, at most 6 bullets otherwise, no bullet over 160 chars, no paragraph over 3 lines.
   *Enforced by:* `100x prose_check --kind pr` (`long-paragraph`, `long-bullet`), review
   `SOURCE: original` (a user decision, 2026-11-26).

10. Leave out process noise: audit or review-round counts and severity tallies, head and run
    shas beyond the one commit Verified names, "same warnings as main" counts, runner or timeout
    notes, "screenshots to follow". Keep only what changes a reviewer's decision: a failing
    check, a path not verified, a deferred item with its issue link.
    *Enforced by:* review
    `SOURCE: original` (a user decision, 2026-11-26, from a review of recent PR bodies).

11. A change a user can see gets a Before / after table of images in the body: same page, state
    and width, desktop and phone. GitHub hosts them, attached in the PR editor (Screenshots);
    never commit them, push a screenshots branch, use another host, or leave an image pointing
    at a local path. Say so when they come from a fixture page and not the real app. A minor or
    invisible change writes "No user-facing change" (the linter also accepts "No UI change").
    *Enforced by:* `100x prose_check --kind pr` (`local-image`), `100x pr_images check`; the rest by review
    `SOURCE: original` (a user decision, 2026-11-26).

12. The Summary carries one **Intent:** line after the what-changed sentence: who ends up able to
    do what, and the one thing this PR leaves alone on purpose. The reason says what was wrong;
    the intent says what should be true afterwards, so a reviewer can hold the diff against it.
    One line, plain words, no "improve" or "better" without the thing that gets better.
    *Enforced by:* review
    `SOURCE: original` (a user decision, 2026-12-30).

13. A change a user can see or feel gets a `## Try it as a user` section: a named persona with a
    small mission, then 3 to 5 steps as a table of Do this | You should see | Result. One step is
    the mischief step: the double click, the back button, the slow network, the empty or wrong
    input. Keep it fun and concrete: verbs a person does, one line per cell, no test-case ids.
    The author runs the steps in the real app before opening the PR; Result says what they saw
    and where ("saw it, local app") or `not run`, and a `not run` step also goes under Not
    verified. A step never carries a pass nobody ran (rule 4). An invisible change writes
    "No user-facing change".
    *Enforced by:* `100x prose_check --kind pr` (`ui-without-try-it`); the persona, mischief step
    and run-it-yourself by review
    `SOURCE: original` (a user decision, 2026-12-30).

## Verify

```bash
git diff --shortstat origin/main...HEAD
100x prose_check --kind pr --diff-lines 40 body.md
100x prose_check --kind pr --diff-lines 40 --strict body.md   # exit 1 while findings remain
100x pr_images check body.md                                   # exit 1 on an image at a local path
bash "$(100x root)/tests/test_prose_check.sh"
```

## Failure modes

This skill rejects:

- **The 4,000-char body for a 40-line diff** with Summary, Background, Timeline and Risks
  headings → rule 2; the history goes, the link to the decision stays.
- **"Five audit rounds, last found 0 critical"**, head shas and lint-warning counts → rule 10;
  they do not help a reviewer decide.
- **A UI change with "screenshots to follow"** → rule 11; add the table before opening the PR.
- **`![tag list](artifacts/tag-list.png)` from an agent report** → rule 11; a local path renders
  broken on GitHub. Run Screenshots with `--report`.
- **"Verified everything works"** with nothing run → rule 4; paste the command and its output.
- **`- [x] Tests pass` ticked by the agent** → rule 4; the box becomes a command and its output.
- **"Fixed, thanks"** on a review thread → rule 6; name the sha.
- **A Summary that says what was wrong but not what should now be true** → rule 12; add the
  Intent line.
- **"Test the form" as the whole testing note on a UI change** → rule 13; name a persona, give
  steps with what they should see, and include one step that tries to break it.
- **A Try it table with every Result "pass"** and no sign anyone ran it → rules 4 and 13; write
  what you saw and where, or `not run`.

Known limits: `prose_check` measures size and proof, not truth; a pasted output line can still
come from another commit. `verification-gate` binds results to the code.

## Scale

`solo` and up. On a solo project the reader is you in six months; on a team, every reviewer.

## Sources

- Shared rules, templates and the vocabulary map: `docs/WRITING.md`.
- CL descriptions: google/eng-practices@master:review/developer/cl-descriptions.md
- Review comments and replies: google/eng-practices@master:review/reviewer/comments.md
- Commit subjects: conventional-commits/conventionalcommits.org@master:content/v1.0.0/index.md
- Length, proof and reply numbers:
  `SOURCE: original (private-repo PR communication survey: 120 human PRs, 251 inline review comments)`.
