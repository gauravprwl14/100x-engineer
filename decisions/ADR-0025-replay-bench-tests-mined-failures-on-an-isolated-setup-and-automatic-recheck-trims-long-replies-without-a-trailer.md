# ADR-0025: Replay bench tests mined failures on an isolated setup and automatic re-check trims long replies without a trailer

```json meta
{
  "id": "ADR-0025",
  "title": "Replay bench tests mined failures on an isolated setup and automatic re-check trims long replies without a trailer",
  "status": "accepted",
  "date": "2026-12-25",
  "decided_by": "gaurav",
  "tags": [
    "bench",
    "hooks",
    "recheck"
  ],
  "affects": [
    "bench/replay/**",
    "hooks/session_start.py",
    "hooks/recheck_gate.py",
    "skills/recheck/**"
  ],
  "commit": "10db84b",
  "assumptions": [
    {
      "id": "A1",
      "claim": "Every replay case grader separates its good sample from its bad sample offline",
      "verify": "python3 bench/replay/replay.py selftest",
      "revisit_when": "a case or grader is edited",
      "confidence": "high"
    },
    {
      "id": "A2",
      "claim": "The automatic re-check block states the word count when a reply exceeds 120 words and leaves replies at or under 120 words without that line",
      "verify": "bash tests/test_hooks_recheck.sh",
      "revisit_when": "recheck_gate.py or recheck-prompt.md is changed",
      "confidence": "high"
    },
    {
      "id": "A3",
      "claim": "The session-start context stays within the 10-line budget enforced by its test suite",
      "verify": "bash tests/test_hooks_stop_session.sh",
      "revisit_when": "another always-on rule is added to hooks/session_start.py",
      "confidence": "high"
    },
    {
      "id": "A4",
      "claim": "Replay variants and results stay under _paths.user_path('replay') and never commit personal rules to the repo",
      "verify": "grep -q 'user_path(\"replay\")' bench/replay/replay.py",
      "revisit_when": "replay.py storage paths are changed",
      "confidence": "high"
    }
  ],
  "options": [
    {
      "name": "Extend bench/cases/ with more plugin-vs-no-plugin scenarios only",
      "fit": "fail",
      "chosen": false,
      "why_not": "bench/ measures plugin vs bare Claude without personal rules, hooks or system prompt; it cannot recreate failures that come from the combined setup or swap variants"
    },
    {
      "name": "Add a replay bench under bench/replay/ with swappable isolated variants, and fix the two top causes found in hooks/session_start.py and hooks/recheck_gate.py",
      "fit": "pass",
      "chosen": true,
      "why": "reproduces mined failures on real claude -p sessions under --setting-sources project, caps weekly quota use, and measured a consistent gain across Opus 5.6 (0.845 to 0.890, full 14/60 to 24/60) and Sonnet 5.5 (0.753 to 0.843, full 4/40 to 14/40)"
    },
    {
      "name": "Hard-block every reply over 150 words with a second Stop hook",
      "fit": "pass",
      "chosen": false,
      "why_not": "adds an extra blocking turn and latency to every long answer, including legitimate multi-question or explanation turns; adding the word count to the existing re-check pass trims length without extra blocks"
    }
  ],
  "supersedes": null,
  "revisit_by": null
}
```

## Context

Mining 488 user corrections across 566 sessions (2026-09-26 to 2026-12-25) showed the most frequent
failures were hard-to-understand or overlong replies (86; median real reply 292 words against a
100-word rule), ignored stated instructions (59), misread scope (50), claiming done without a live
check (45), partial answers to multi-part asks (39), stopping early (32), asking instead of acting
on an approved step (28), and missing a sibling tool (21).

`bench/` beside this folder tests whether the plugin beats no plugin, not whether a user's full
setup (rules, plugin, hooks, system prompt, model) still exhibits their recurring failures.

## Decision

1. Add `bench/replay/` with 20 synthetic-repo cases (14 dev, 6 held-out `held-*`), offline
   good/bad grader self-tests wired into `bench/test_bench.sh`, swappable variants stored under
   `~/.config/100x/replay/variants/` via `--setting-sources project`, and a `--stop-at-weekly`
   guard so runs cannot exhaust a weekly subscription limit.
2. Tighten `hooks/session_start.py` (within its 10-line budget) with explicit reply-length,
   status, final-choice, worked-example explanation, approved-step, and sibling-folder reuse rules.
3. Update `hooks/recheck_gate.py` and `skills/recheck/references/recheck-prompt.md` so the
   automatic re-check pass no longer prints a `Re-check:` trailer (only typed `/100x:recheck`
   still writes one) and reports the word count whenever a first answer exceeds 120 words.

## Evidence

Frozen-grader comparison across `baseline -> v3 -> v4` (plugin-only changes, personal rules unchanged):

- **Opus 5.6 (3 reps, 60 runs/arm):** mean `0.845 -> 0.890 -> 0.947` (+0.102), full passes
  `14/60 -> 24/60 -> 42/60`, median reply `183 -> 147 -> 116` words, cost `$22.52 -> $21.91 -> $22.56`,
  latency `64s -> 59s -> 51s`.
  Dev (14): `0.879 -> 0.932 -> 0.970` (full `12/42 -> 22/42 -> 36/42`).
  Held-out (6): `0.764 -> 0.794 -> 0.892` (full `2/18 -> 2/18 -> 6/18`, median `163 -> 134 -> 108` words).
  On turns that triggered automatic re-check, baseline inflated median length from `158 -> 198`
  words; `v3` held it flat at `137 -> 139` words.
- **Sonnet 5.5 (2 reps, 40 runs/arm):** mean `0.753 -> 0.843 -> 0.852` (+0.099), full passes
  `4/40 -> 14/40 -> 18/40`, median reply `219 -> 170 -> 128` words, cost `$7.30 -> $6.86 -> $7.12`,
  latency `49s -> 42s -> 36s`.
  Dev (14): `0.744 -> 0.869 -> 0.868` (full `3/28 -> 14/28 -> 16/28`).
  Held-out (6): `0.776 -> 0.781 -> 0.815` (full `1/12 -> 0/12 -> 2/12`, median `199 -> 163 -> 138` words).

## Gaps accepted

| gap | consequence if hit | accepted? | follow-up |
|---|---|---|---|
| `retro.py`'s R2 metric counts `Re-check:` lines, so automatic passes no longer appear in R2 | R2 has few samples after 2026-12-25 | accepted | documented in `scripts/retro.py` and `CHANGELOG.md` |
| Reply length still fails on several held-out cases (`held-approved-commit`, `held-explain-retry`, `held-question-and-edit`, `held-why-number-wrong`) | verbose replies on some turns | accepted for now | iterate `v4` once quota resets |
| `replay.py` currently invokes `claude -p` only | other agent CLIs cannot yet run the same cases | accepted for now | add provider adapters when needed |
