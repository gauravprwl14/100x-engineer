# ADR-0016: A done checklist merges every layer from the built-ins up to --file, never replaces

```json meta
{
  "id": "ADR-0016",
  "title": "A done checklist merges every layer from the built-ins up to --file, never replaces",
  "status": "accepted",
  "date": "2026-12-18",
  "decided_by": "gaurav, 2026-12-18",
  "tags": [
    "orchestrate"
  ],
  "affects": [
    "scripts/done.py",
    "skills/orchestrate/SKILL.md",
    "docs/OPERATING-MODEL.md"
  ],
  "commit": "4939c4d",
  "assumptions": [
    {
      "id": "A1",
      "claim": "Every layer applies: built-ins, then each walked .100x-done.json outermost first, then HUNDREDX_DONE_FILE, then --file; the same id replaces in place, a new id appends, disabled drops an inherited item, and the same file reached twice is one layer",
      "verify": "out=$(bash tests/test_done.sh 2>&1) && printf '%s' \"$out\" | grep -qF 'ok   override: same id keeps its earlier position' && printf '%s' \"$out\" | grep -qF 'ok   disabled: the parent' && printf '%s' \"$out\" | grep -qF 'ok   flag: layered on top of env and walked' && printf '%s' \"$out\" | grep -qF 'ok   symlink: the file' && printf '%s' \"$out\" | grep -qF 'ok   child only: built-ins still apply, child item appended'",
      "revisit_when": "a user needs a nearer checklist to hide a farther one wholesale more often than --no-inherit or disabled covers",
      "confidence": "high"
    },
    {
      "id": "A2",
      "claim": "Every walked-up layer, not only the nearest, is refused when owned by another user or writable by its group or anyone, judged on the opened file; one bad layer makes the whole run invalid",
      "verify": "out=$(bash tests/test_done.sh 2>&1) && printf '%s' \"$out\" | grep -qF 'ok   trust: a world-writable parent fails the run though the child is fine' && printf '%s' \"$out\" | grep -qF 'ok   walk-up: a symlink to a world-writable checklist is refused' && grep -q 'st.st_uid != os.getuid()' scripts/done.py",
      "revisit_when": "done.py runs on a platform without POSIX ownership",
      "confidence": "high"
    },
    {
      "id": "A3",
      "claim": "A known commit, push, tag or publish command in any layer is refused before any layer's command runs",
      "verify": "out=$(bash tests/test_done.sh 2>&1) && printf '%s' \"$out\" | grep -qF \"ok   screen: the child's command did not run either\" && printf '%s' \"$out\" | grep -qF 'ok   refused: npm version patch'",
      "revisit_when": "agent_report's command refusal list changes",
      "confidence": "high"
    }
  ],
  "options": [
    {
      "name": "First match wins: --file, else env, else the nearest walked-up file, else the built-ins (ADR-0013)",
      "fit": "fail",
      "chosen": false,
      "why_not": "A repo's own .100x-done.json silently drops the workspace checklist above it and the built-in clean and pushed; the user asked that a nearer checklist never replace a farther one."
    },
    {
      "name": "Layer every source, built-ins at the bottom, merged by id with in-place override and disabled",
      "fit": "pass",
      "chosen": true,
      "why": "Matches how Claude Code applies every CLAUDE.md from the working directory up, which is the model the user named: parent and child both apply, and dropping an inherited item is explicit."
    },
    {
      "name": "Layer the files only; the built-ins apply when no file exists",
      "fit": "pass",
      "chosen": false,
      "why_not": "A repo that writes one cmd item silently loses clean and pushed, the same surprise as first match one layer down; disabled already lets a file drop a built-in on purpose."
    }
  ],
  "supersedes": "ADR-0013",
  "revisit_by": null
}
```

## Context

ADR-0013 found the done checklist by walking up from the working directory and took the first match. The user then found that a repo's own `.100x-done.json` hid the workspace one above it and the built-ins, and decided (gaurav, 2026-12-18): "It never the replacement. Think of like how the CLAUDE.md has been created ... always see how to merge them and build a better checklist."

## Options considered

### Option A — first match wins
What ADR-0013 shipped. Simple to explain, but a nearer file hides everything farther away without saying so.

### Option B — layer everything, built-ins at the bottom (chosen)
Built-ins < every walked file, outermost first < `HUNDREDX_DONE_FILE` < `--file`. Costs a `from` column so a reader can see which layer an item came from.

### Option C — layer the files, built-ins only as a fallback
Keeps a single-file checklist exactly as written, but a repo that adds one item loses `clean` and `pushed` silently.

## Decision

Every layer applies. Items merge by `id`: a higher layer's item with an inherited id replaces it in place, a new id is appended, and `{"id": ..., "disabled": true}` drops an inherited item; disabling an id no lower layer defines is invalid. The same file reached twice is loaded once, at its highest-precedence position. `--no-inherit` gives the old single-source behaviour. Walk-up location, the ownership check (now on every walked file) and the ship screen (now on every layer) carry over from ADR-0013.

## Consequences

A workspace checklist and a repo checklist both run, and a user-wide `~/.100x-done.json` applies to every repo under the home directory. A checklist that came with a cloned repo now adds its commands to the user's own rather than replacing them, so orchestrate shows every layer's commands before the first `--yes`. The JSON output's `checklist`/`source` keys became `layers` plus a per-item `from`.

## Gaps accepted

| gap | consequence if hit | accepted? | follow-up |
|-----|--------------------|-----------|-----------|
| A walked file far up (`~/.100x-done.json`) applies to every repo below it | a personal item runs in a repo it was not meant for | accepted | the repo disables it by id, or `--no-inherit` |
| A layer cannot reorder inherited items | an override keeps the inherited position | accepted | none |
| Disabling an id that a middle layer already disabled is a no-op, not an error | a stale `disabled` line goes unnoticed | accepted | none |
| The command screen reads the command text | a script that ships from inside runs | accepted | orchestrate shows every layer's commands before `--yes` |
