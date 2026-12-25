# ADR-0024: the pre-PR review and docs work is asked for at gh pr create by a hook sized to the diff and set per workspace, not per commit and not by a rule alone

```json meta
{
  "id": "ADR-0024",
  "title": "the pre-PR review and docs work is asked for at gh pr create by a hook sized to the diff and set per workspace, not per commit and not by a rule alone",
  "status": "accepted",
  "date": "2026-12-25",
  "decided_by": "gaurav",
  "tags": [
    "pre-pr"
  ],
  "affects": [
    "hooks/pre_pr_gate.py",
    "scripts/pre_pr.py",
    "hooks/hooks.json"
  ],
  "commit": "836d4b9",
  "assumptions": [
    {
      "id": "A1",
      "claim": "With no .100x-pre-pr.json at or above a repo the hook does nothing, so a workspace opts in and no repo is gated by installing the plugin",
      "verify": "bash tests/test_pre_pr.sh",
      "revisit_when": "a repo is gated that no settings file names",
      "confidence": "high"
    },
    {
      "id": "A2",
      "claim": "require_verification's parser already recognises `gh pr create` and gives its working directory, so the new hook reuses it instead of a second parser",
      "verify": "grep -q 'Action(\"gh pr create\"' hooks/require_verification.py",
      "revisit_when": "the parser stops emitting an action labelled gh pr create",
      "confidence": "high"
    },
    {
      "id": "A3",
      "claim": "small_lines 30 and large_lines 400 are placeholders, not measured from real PR sizes",
      "verify": "grep -q 'DEFAULT_LARGE_LINES = 400' scripts/pre_pr.py",
      "revisit_when": "a workspace's PR size spread is measured and its settings file sets its own numbers",
      "confidence": "low"
    }
  ],
  "options": [
    {
      "name": "A rule alone in the workspace instructions",
      "fit": "fail",
      "chosen": false,
      "why_not": "stmninc rulebook rule 7 and P-01 already say to update docs made false in the same PR and the rulebook counts about 406 Copilot comments on it; a rule loaded at session start does not fire at the moment of the PR"
    },
    {
      "name": "Per-repo .claude/verification-policy.json with review and docs as labels",
      "fit": "fail",
      "chosen": false,
      "why_not": "a label binds to a command and review is a judgement; it is read from the repo root only, so each repo needs its own file, and none of the 10 stmninc repos has one"
    },
    {
      "name": "Check at every commit or push",
      "fit": "fail",
      "chosen": false,
      "why_not": "a review per commit makes every small change slow, and the work is only owed once, when the PR is made"
    },
    {
      "name": "A prompt hook that nudges when the user says 'raise the PR'",
      "fit": "fail",
      "chosen": false,
      "why_not": "advisory only and English phrases only; nothing checks that the model did it"
    },
    {
      "name": "A PreToolUse hook on gh pr create, sized to the diff, settings per workspace, record per commit",
      "fit": "pass",
      "chosen": true,
      "why": "fires once at the moment the PR is made, costs nothing for docs-only or tiny diffs, reuses the existing command parser and deny-work-retry loop, and one settings file covers every repo in a workspace"
    }
  ],
  "supersedes": null,
  "revisit_by": null
}
```

## Context

Review and a docs update before a PR kept being skipped unless the user said so every time. The only automatic gate (`require_verification.py`) proves that declared commands passed, and neither review nor docs is a command. A written workspace rule (stmninc rulebook rule 7, P-01) already exists and docs still go stale. Running a review on every commit would be slow, and many PRs (docs-only, one-line fixes) need none.

## Options considered

- **A rule alone.** Already in place in the stmninc workspace and still missed. Not chosen.
- **Per-repo verification policy.** Cannot express a judgement as a command; repo-root only; none of the repos has one. Not chosen.
- **Every commit or push.** Slow, and the work is owed once. Not chosen.
- **Prompt nudge.** Advisory, English only. Not chosen.
- **Chosen: a `gh pr create` hook, tiered by diff size, settings per workspace.**

## Decision

`hooks/pre_pr_gate.py` denies `gh pr create` once, with a plain list of what to do, when `scripts/pre_pr.py` finds a `.100x-pre-pr.json` at or above the repo and the diff's tier needs work: skip (docs-only or small), light (docs check), full (review and docs check; large diffs and risky paths). `100x pre_pr record` stores the answer per commit, bound to the fork point, so a later commit asks only for what changed since. The settings are a separate file, not a key in `.100x.json`, because `.100x.json` refuses unknown keys and an older plugin would fail every tool on a new key. The hook is its own script, not a branch in the 1500-line `require_verification.py`, so a fault in it cannot touch the test gate.

Deciding factor: it fires at the one moment the work is owed, and costs nothing for the PRs that need none.

## Consequences

Easy: one settings file turns the rule on for a whole workspace, thresholds are visible and tunable, an excluded repo (third-party, another organisation's) is left alone, and a worktree outside the workspace still finds the file through its primary checkout. Hard: the line counts are guesses until measured; the docs check is a name-matching heuristic, so the model still judges; the record is a declaration the agent makes, so the gate is a forcing function, not proof.

## Gaps accepted

<!-- What this decision deliberately does NOT handle. An agent that records nothing
     here is claiming it thought of everything, which is never true. Each gap needs
     either a follow-up reference or an explicit "accepted, not planned". -->

| gap | consequence if hit | accepted? | follow-up |
|-----|--------------------|-----------|-----------|
| Line-count defaults are not measured | a wrong tier asks too much or too little | accepted until measured per workspace | set `small_lines` and `large_lines` from each workspace's PR sizes |
| Docs drift matches names and sibling READMEs only | a doc that describes behaviour without naming the file is missed | accepted, not planned | the model's own check at the full tier |
| The record is declared, not proven | an agent can record without reviewing | accepted, not planned | the reviewed text is stored for audit |
| Only `gh pr create` run through Claude Code's Bash tool is seen | a PR opened in the web UI or by `gh api` is not gated | accepted, not planned | none |
| `risky` adds up across settings files; `docs` and `exclude` replace | a repo can add risky paths but not drop its workspace's; a repo that wants fewer docs lists them again | accepted, chosen after review | none |
| A repo's own `.100x-pre-pr.json` is trusted because you own it | `{"mode":"off"}` in a cloned repo you own switches the gate off for that repo, silently | accepted, not planned | `exclude` and the owner check are the controls; a repo you do not trust should not be in the workspace |
| Pattern length and wildcard count are capped (6 wildcards, 200 characters) | a longer pattern is refused with a message instead of risking a regex that takes minutes | accepted | none |
| A rebase or `commit --amend` after `record` changes HEAD | the gate asks again for the same work, though no code changed | accepted, not planned | run `record` again after the rebase |
| `gh pr create` run from a script, a Makefile target, an alias, or an MCP tool that opens PRs is not seen | not gated | accepted, not planned | a hook on the MCP tool name would cover that route; not written |
| Line counts treat a renamed file, a lockfile, a binary and a submodule bump as plain lines or as zero | such a PR is sized too high or too low | accepted until it bites | a per-workspace `ignore` key |
| Glob patterns understand `*`, `**` and `?` only; `{a,b}` and `[x]` match literally | such a pattern in `risky` or `docs` silently matches nothing | accepted, documented in `pre_pr.py` | none |
| A risky file that also matches a `docs` glob counts as documentation | for example a `docs/**` file listed under `risky` is not treated as risky | accepted until it bites | list risky paths outside the docs globs |
| Only the first 200 changed files are searched for docs that name them | a very large PR can miss a stale doc | accepted, not planned | the model's own check at the full tier |
| The permission check refuses a group-writable settings file | on a machine whose default umask is 002 a new settings file is refused, with a visible message, and the gate fails open | accepted | `chmod 644 .100x-pre-pr.json`; `.100x-done.json` has the same rule |
| stmninc is not enabled yet | those repos behave as before | accepted for now | enable last, after the user approves |
