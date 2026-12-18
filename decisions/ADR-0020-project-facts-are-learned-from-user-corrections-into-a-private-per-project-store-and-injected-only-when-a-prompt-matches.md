# ADR-0020: Project facts are learned from user corrections into a private per-project store and injected only when a prompt matches

```json meta
{
  "id": "ADR-0020",
  "title": "Project facts are learned from user corrections into a private per-project store and injected only when a prompt matches",
  "status": "accepted",
  "date": "2026-12-18",
  "decided_by": "gaurav",
  "tags": [
    "hooks",
    "context-budget"
  ],
  "affects": [
    "scripts/facts.py",
    "scripts/facts_mine.py",
    "hooks/facts_hook.py"
  ],
  "commit": "ccc30b0",
  "assumptions": [
    {
      "id": "A1",
      "claim": "The always-on session-start context gains no line from project facts",
      "verify": "bash tests/test_hooks_stop_session.sh && ! grep -q 'facts' hooks/session_start.py",
      "revisit_when": "facts move into the session-start context",
      "confidence": "high"
    },
    {
      "id": "A2",
      "claim": "A prompt that matches no fact and is no correction gets no added context",
      "verify": "bash tests/test_facts_hook.sh",
      "revisit_when": "the hook adds a standing line to every prompt",
      "confidence": "high"
    },
    {
      "id": "A3",
      "claim": "An opposite claim on the same subject replaces the old fact instead of reinforcing it",
      "verify": "bash tests/test_facts.sh",
      "revisit_when": "fact matching changes from word overlap to another method",
      "confidence": "medium"
    },
    {
      "id": "A4",
      "claim": "Skills are not loaded on plain requests, so a skill would not reach the agent",
      "verify": "test -f bench/README.md && grep -q 'No plugin skill was loaded' bench/README.md",
      "revisit_when": "a bench run's plugin arm shows Skill calls on plain requests",
      "confidence": "medium"
    }
  ],
  "options": [
    {
      "name": "Write facts into the repo (AGENTS.md or lessons/) after each correction",
      "fit": "fail",
      "chosen": false,
      "why_not": "every fact becomes a change to a shared repo, which needs a person's approval each time, the opposite of what was asked; AGENTS.md is always loaded, so every fact costs context in every session"
    },
    {
      "name": "A new skill that recalls and records facts",
      "fit": "fail",
      "chosen": false,
      "why_not": "skill descriptions load in every session, and no bench session loaded a skill on a plain request, so it would cost context and not run"
    },
    {
      "name": "Private per-project store, rule-based engine, prompt hook that adds only matching facts",
      "fit": "pass",
      "chosen": true,
      "why": "no approval per fact, +0 always-on lines, at most 3 facts and 600 characters only when a prompt matches, and every add, merge and removal is logged"
    }
  ],
  "supersedes": null,
  "revisit_by": "2027-01-31"
}
```

## Context

The user corrects sessions with the same project facts again and again ("we only have SQLite",
"the standard library only"). Their pushback replies run to a median of 87 words against 9 for an
acceptance, and those words are mostly the missing facts. Asked for an approach that learns them
without asking per fact, removes stale ones by itself, notices repeated instructions, and does not
grow the context with every fact learned.

## Options considered

### Option A: facts in the repo
Shared with the team, but each write is a shared-repo change that needs approval, and AGENTS.md
is paid for in every session whatever the task.

### Option B: a facts skill
Costs a description line in every session and, by the bench evidence, would not be loaded.

### Option C: private store, engine and matching hook (chosen)
`facts` keeps facts per project under `~/.config/100x/facts` (worktrees share one key). The
engine, with no model call: a repeat strengthens a fact; an opposite claim replaces it (a user's
word beats an agent's); secrets, personal data and download-to-shell lines are refused; an agent
fact needs a check that passes; a fact unused for 90 days, or whose check fails twice, retires;
over 40 the lowest score is evicted. `facts_hook` adds matching facts to a prompt (two shared
words, or one trigger word named when the fact was recorded) and, when the prompt reads as a
correction, one line asking the agent to record it. `facts_mine corrections` lists a project's
past corrections for a one-time catch-up; `facts_mine repeats` reports instructions typed in 4+
sessions on 3+ days as rule or skill candidates, and facts held in 2+ projects as global-rule
candidates.

## Decision

Option C. The deciding factor: the only design that needs no per-fact approval and adds no
always-on context.

## Consequences

Facts are private to the machine: a teammate does not get them until one is promoted into the
repo by hand (`learn add`, then `learn promote`). Matching is by words, so a fact phrased with
no words the future request uses is missed unless it has trigger words; a broad trigger word can
add an unneeded fact (at most 600 characters). The engine's thresholds (similarity 0.6, 90 days,
40 facts, 2 failed checks) are first guesses to tune from the decision log.

## Gaps accepted

| gap | consequence if hit | accepted? | follow-up |
|-----|--------------------|-----------|-----------|
| Facts are not shared with teammates | each person relearns them | accepted for v1 | promote by hand with `learn`; automatic promotion not planned |
| Word matching misses paraphrases with no shared word | a relevant fact is not shown | yes | trigger words at record time; revisit if `facts log` shows few hits |
| An opposite claim with no negation word ("use Postgres" after "use SQLite") is a new fact, not a replacement | two conflicting facts can both show | yes | `--replaces ID`; the user's current words win by the header |
| `repeats` cannot always tell an agent's brief from the user's words: transcripts tag both as user turns | some agent prompts appear as candidates | yes | relay markers, 3-day spread, `--skip-prefix` |
| Repeats and global-rule candidates are reported, not acted on | the user still decides each new rule, skill or agent | yes, by design: these change agent configuration | none |
| Catch-up reads past transcripts, which can hold customer data | data could be copied into a fact | partly: output redacted, refusals in `add` | run catch-up only on projects whose sessions hold no customer data |
