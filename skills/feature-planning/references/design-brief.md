# Design brief — step 0, before any spec, proposal or mock

Reference for `feature-planning` and `solution-architecture` (loaded on demand). The
numbered rules live in each `../SKILL.md`.

A proposal is usually rejected for one of three reasons, none of them technical: it
builds something new when something close already exists, it ignores a constraint the
project already wrote down, or it ignores the design system the product already uses.
All three are visible before the first line of the proposal. `SOURCE: original`

## Steps

| # | step | how | output |
|---|---|---|---|
| 1 | Read the stated constraints | Open the repo's `CLAUDE.md`/`AGENTS.md` and every file it imports or names (a constraints, architecture or conventions file). Do not stop at the top-level file. | the constraints, as written |
| 2 | Find the nearest existing thing per need | For each endpoint, table, service, component, screen and job the feature needs: `git grep -n "<noun>"`, `git ls-files '*<noun>*'`, the router or route table, the schema or migrations folder, the component library, and the repo's own tools (`100x decide trace <path>` for a governing decision). Keep the search you ran, including the ones that found nothing. | a candidate path per need, or the empty search |
| 3 | Read the design system | The tokens, theme, component library or screen patterns the project names. Open two or three existing screens of the same kind as the new one. | the patterns the new work must match |
| 4 | Check current `main` | `git fetch origin && git log --oneline -10 origin/main -- <paths from step 2>`. A branch days old can miss the cache, helper or screen that already solves this. | the precedent as of today |
| 5 | Restate the constraints | Write them back in §0b (or the brief) in your own words, each with its source file, before proposing anything. A constraint you cannot restate is one you will break. | a restated list the user can correct |
| 6 | Fill §3b Precedent | One row per need: closest existing path (or `none: <the search>`), `reuse`/`extend`/`new`, and why not reuse when `new` sits beside a real path. | the table `plan_feature audit` checks |

`SOURCE: original` for the step order; step 6's checks are `100x plan_feature audit`'s
§3b warnings.

## Signals that the brief was skipped

- A new shared folder, module or package created for a single use case.
- A second client, cache or wrapper for an upstream that already has one, or a call on
  every request that bypasses an existing cache.
- A new table whose columns mostly duplicate an existing one.
- A mock or screen whose layout, spacing or media treatment matches none of the
  product's existing screens.

`SOURCE: original`

## UI mocks

- Build from what exists: start from the nearest existing screen and the
  product's own components and tokens, not a blank canvas or a generic kit.
- Use realistic data volume: if production lists hold thousands of rows, the mock
  shows a long list, pagination or virtualisation and an empty state, not five sample
  rows. Long names, missing images and slow loads belong in it too.
- Keep earlier versions selectable: add a new design version beside the earlier
  ones (tabs, a toggle or separate files) rather than overwriting them, so a reviewer
  can compare and go back.

`SOURCE: original`
