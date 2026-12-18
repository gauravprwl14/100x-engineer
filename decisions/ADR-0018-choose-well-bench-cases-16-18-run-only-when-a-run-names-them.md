# ADR-0018: Choose-well bench cases 16-18 run only when a run names them

```json meta
{
  "id": "ADR-0018",
  "title": "Choose-well bench cases 16-18 run only when a run names them",
  "status": "accepted",
  "date": "2026-12-18",
  "decided_by": "gaurav",
  "tags": [
    "bench"
  ],
  "affects": [
    "bench/run.sh",
    "bench/cases/1[6-8]-*/**"
  ],
  "commit": "3b9bb44",
  "assumptions": [
    {
      "id": "A1",
      "claim": "A run without --case leaves the choose-well cases out of its session count",
      "verify": "bash bench/run.sh 2>&1 | grep -q '(15 cases x 3 runs x 3 arms)'",
      "revisit_when": "a prompt, judge or plugin change makes the arms differ on cases 16-18",
      "confidence": "high"
    },
    {
      "id": "A2",
      "claim": "Naming the cases still runs them",
      "verify": "bash bench/run.sh --case '*-choose-*' --arms new 2>&1 | grep -q '(3 cases x 3 runs x 2 arms)'",
      "revisit_when": "the glob or the case names change",
      "confidence": "high"
    }
  ],
  "options": [
    {
      "name": "Keep them in every full run",
      "fit": "pass",
      "chosen": false,
      "why_not": "27 more sessions (about $8) per full run for cases that tied between arms in both paid runs, so they cannot move the result"
    },
    {
      "name": "Opt-in: run only when --case names them",
      "fit": "pass",
      "chosen": true,
      "why": "keeps them ready as a regression check for choosing well without charging every full run"
    },
    {
      "name": "Remove them until a change shows a gap",
      "fit": "fail",
      "chosen": false,
      "why_not": "loses the probes and samples that took two paid runs and four reviews to get right"
    }
  ],
  "supersedes": null,
  "revisit_by": null
}
```

## Context

Two paid runs of cases 16-18 (18 sessions each, about $7.60) scored the plugin and no plugin
the same (0.99 / 1.00, then 0.95 / 0.95). In a full run they would add 27 sessions that the
sign test drops as ties. The PR 29 review asked whether they should stay in the default run;
the maintainer chose opt-in.

## Options considered

### Option A — keep them in every full run
Simplest, and every full run would show regressions in choosing well. It costs about $8 a run for
cases that currently cannot separate the arms.

### Option B — opt-in
`run.sh` drops directories matching `OPT_IN_GLOB` from the eval copies unless `--case` is given.
A run that names them, or `--case '*'`, includes them.

### Option C — remove them
Cheapest, but the fixtures, probes and samples would have to be rebuilt when they are needed.

## Decision

Opt-in. The deciding factor: they cost money on every full run and, today, cannot change its result.

## Consequences

Full runs are cheaper (135 sessions instead of 162). A regression in choosing well is not caught
unless someone runs `--case '*-choose-*'`; `bench/test_bench.sh` still grades their samples offline
on every test run.

## Gaps accepted

| gap | consequence if hit | accepted? | follow-up |
|-----|--------------------|-----------|-----------|
| Nobody runs the opt-in cases after a change to `approach-selection` | a regression in choosing well goes unseen | accepted | run them after changes to how the plugin recommends approaches |
| A new case whose name matches `*-choose-*` becomes opt-in silently | it is left out of full runs | accepted, not planned | name new default cases without `-choose-` |
