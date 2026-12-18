# ADR-0017: Recommendation quality is tracked by a keyword pushback rate read from session transcripts

```json meta
{
  "id": "ADR-0017",
  "title": "Recommendation quality is tracked by a keyword pushback rate read from session transcripts",
  "status": "proposed",
  "date": "2026-12-18",
  "decided_by": "gaurav",
  "tags": [
    "measurement"
  ],
  "affects": [
    "scripts/pushback.py",
    "tests/test_pushback.sh"
  ],
  "commit": "8369ea0",
  "assumptions": [
    {
      "id": "A1",
      "claim": "The transcript layout this reads is the one session_find already reads, so one format change breaks a tested tool, not only this one",
      "verify": "grep -q 'from session_find import' scripts/pushback.py",
      "revisit_when": "Claude Code changes where or how it stores session transcripts",
      "confidence": "medium"
    },
    {
      "id": "A2",
      "claim": "The word lists are pinned by tests, so two runs of one plugin version classify the same reply the same way and a before/after comparison is like for like",
      "verify": "bash tests/test_pushback.sh",
      "revisit_when": "a word is added to or removed from PROPOSAL, ACCEPT or PUSHBACK: rates from before the change are no longer comparable",
      "confidence": "high"
    },
    {
      "id": "A3",
      "claim": "The count needs no model call and no dependency: the script imports the standard library and session_find only",
      "verify": "python3 -c \"import ast,sys; names={n.module if isinstance(n,ast.ImportFrom) else n.names[0].name for n in ast.walk(ast.parse(open('scripts/pushback.py').read())) if isinstance(n,(ast.Import,ast.ImportFrom))}; sys.exit(0 if names=={'argparse','json','re','statistics','sys','session_find'} else 1)\"",
      "revisit_when": "the keyword match is replaced or supplemented by a model-judged classifier",
      "confidence": "high"
    }
  ],
  "options": [
    {
      "name": "Keyword classifier over local transcripts, shipped as a plugin tool",
      "fit": "pass",
      "chosen": true,
      "why": "Free, repeatable and offline: the same transcripts give the same number on every run, so a change in the number comes from the sessions, not from the measuring."
    },
    {
      "name": "Model-judged classifier (each reply read by an LLM judge)",
      "fit": "pass",
      "chosen": false,
      "why_not": "Costs a model call per reply, sends reply text off the machine, and gives a different answer run to run, which makes a small before/after difference unreadable."
    },
    {
      "name": "A personal script outside the plugin",
      "fit": "fail",
      "why_not": "The plugin's own changes to how recommendations are made are what need measuring; a script only one person has cannot back a claim in this repo."
    },
    {
      "name": "Do nothing and judge recommendation changes by the bench alone",
      "fit": "fail",
      "why_not": "The bench scores synthetic tasks with hidden checks; it cannot say whether a real user accepted a real recommendation."
    }
  ],
  "supersedes": null,
  "revisit_by": null
}
```

## Context

`approach-selection` enforces that a choice is recorded, not that the choice suited the project, and the bench has no case in which two designs compete. A change meant to make recommendations fit a project better therefore had no number to move. Session transcripts already hold the signal: after a recommending message the user either agrees in a few words or objects at length.

## Options considered

### Option A — Keyword classifier over local transcripts
Chosen. `scripts/pushback.py` pairs each typed reply with the assistant message before it and, when that message recommends, classes the reply as accept, pushback or unclear by English word lists.

### Option B — Model-judged classifier
Not chosen: a judge is more accurate on a single reply but costs a call per reply, moves reply text off the machine and varies between runs.

### Option C — A personal script outside the plugin
Not chosen: it fails fit, because the claim it would support is made in this repo.

### Option D — Do nothing
Not chosen: it fails fit, because the bench measures synthetic tasks and not acceptance by a user.

## Decision

Option A. The deciding factor is repeatability: with the word lists fixed, the same transcripts always give the same rate.

## Consequences

Any plugin version can be compared with the one before it at no cost. The rate is sensitive to the word lists: on a real corpus one added phrase moved it by several points, so numbers are comparable only under one unchanged list, and changing a list resets the baseline. A change that rewords how recommendations are phrased also changes which messages are sampled.

## Gaps accepted

| gap | consequence if hit | accepted? | follow-up |
|-----|--------------------|-----------|-----------|
| English word lists only | sessions in another language land in `unclear` and are not measured | yes | accepted, not planned |
| Recall is not measured: nobody has read the `unclear` class to count missed pushbacks | the rate may under-count objections phrased in words the list lacks | yes | read a sample of `--list unclear` before quoting an absolute rate |
| A pushback is counted whatever it is about (the design, the process, or missing evidence) | the rate cannot say why the user objected | yes | cause labels are added by a person reading `--list pushback` |
| Only the assistant's last message before the reply is tested | a recommendation followed by a closing "Done." message is not sampled | yes | accepted, not planned |
| Messages another agent sends as the user look typed | they are counted unless passed to `--skip-prefix` | yes | accepted, not planned |
| The sample changes with the behaviour it measures: an agent that decides instead of offering options sends fewer recommending messages | before and after rates come from different sets of replies; compare the reply counts too, not only the rate | yes | the bench cases 16-18 measure the choice itself, apart from this rate |
| Months mix plugin versions and kinds of work | a change in rate may come from different tasks, not from the plugin | yes | compare windows around one plugin change, with `--since` |
| An accept that also trims scope ("Yes, go with A. No need for docs") counts as pushback | the rate over-counts objections | yes | accepted, not planned; `--list pushback` shows them |
