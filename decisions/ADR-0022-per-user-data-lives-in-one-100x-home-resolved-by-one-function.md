# ADR-0022: per-user data lives in one 100x home resolved by one function

```json meta
{
  "id": "ADR-0022",
  "title": "per-user data lives in one 100x home resolved by one function",
  "status": "accepted",
  "date": "2026-12-22",
  "decided_by": "gaurav",
  "tags": [
    "storage"
  ],
  "affects": [
    "scripts/_paths.py",
    "tests/test_one_home.sh"
  ],
  "commit": "4111cf9",
  "assumptions": [
    {
      "id": "A1",
      "claim": "No script or hook builds a per-user path outside scripts/_paths.py",
      "verify": "bash tests/test_one_home.sh",
      "revisit_when": "a tool needs data that must live beside another tool's files (a shared format that tool reads)",
      "confidence": "high"
    },
    {
      "id": "A2",
      "claim": "The resolver every store goes through still exists",
      "verify": "grep -q 'def user_path' scripts/_paths.py",
      "revisit_when": "a store has to survive the user wiping ~/.config/100x",
      "confidence": "high"
    }
  ],
  "options": [
    {
      "name": "Each tool picks its own folder",
      "fit": "fail",
      "chosen": false,
      "why_not": "this is how pr-review ended up in ~/.config/pr-review and session aliases in ~/.claude: no single place to back up, inspect or wipe"
    },
    {
      "name": "A new ~/.100x folder",
      "fit": "fail",
      "chosen": false,
      "why_not": "autopilot, work, facts, the signing key and two hooks already use ~/.config/100x; a new folder would be a second home"
    },
    {
      "name": "One home, ~/.config/100x, moved by HUNDREDX_HOME, resolved by _paths.user_path and guarded by a test",
      "fit": "pass",
      "chosen": true,
      "why": "most stores already live there, so only two move; the guard test makes a new stray fail run_all"
    }
  ],
  "supersedes": null,
  "revisit_by": null
}
```

## Context

Gaurav asked for one place for everything 100x keeps per user, the way Claude Code keeps
everything under `~/.claude`. A survey of the code found seven tools already under
`~/.config/100x`, each building that path itself. Two stores lived elsewhere:
pr-review in `~/.config/pr-review`, session aliases in `~/.claude/session-aliases.json`.
A planned miss store at `~/.100x/misses/` would have added a third place. Nothing checked
for this.

## Options considered

### Option A — each tool picks its own folder
The state before this decision. Fails: it produced two strays and nearly a third.

### Option B — a new `~/.100x` folder
Fails: it would move every existing store and still leave the old folder in use.

### Option C — one home with a resolver and a guard
`_paths.user_home()` returns `$HUNDREDX_HOME`, else `~/.config/100x`. `user_path(name,
env=, legacy=)` keeps each tool's existing override variable, and uses a tool's old folder,
with a hint to move it, while only that folder exists. `tests/test_one_home.sh` parses every
script and hook and fails on a path built from `Path.home()`, a `"~/..."` literal or a
`.config` tuple.

## Decision

Option C. Deciding factor: most stores already used `~/.config/100x`, so the choice costs
two moves, and the guard turns "remember the convention" into a failing test.

## Consequences

Easy: back up, inspect or wipe 100x data in one folder; move all of it with one variable;
a new tool gets its path from one call. Hard: the scanner is pattern-based, so a path built
some other way (string concatenation with `os.environ["HOME"]`) passes it; `work.py` now
skips writing bytecode so `doctor` still leaves the plugin install untouched.

## Gaps accepted

| gap | consequence if hit | accepted? | follow-up |
|-----|--------------------|-----------|-----------|
| Old pr-review and alias folders are not moved automatically | data stays in the old place, with a hint on every run, until the user moves it | accepted, not planned | user runs the `mv` the hint prints |
| The ecc `sessions` skill, if still installed, keeps writing `~/.claude/session-aliases.json` | once the user moves the store, names ecc creates later are not seen | accepted, not planned | none: this tool replaced ecc's |
| `~/.100x-done.json` stays a user-wide layer of a checklist read upward from the working folder | it is config read like CLAUDE.md, not stored data, so it is outside the home | accepted, not planned | none |
| The scanner misses a home path built without `Path.home()`, `~/` or a `.config` tuple | a stray could pass the test | accepted, not planned | review |
