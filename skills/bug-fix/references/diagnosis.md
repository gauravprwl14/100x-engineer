# Diagnosing before naming a cause

Reference for `bug-fix` rules 8 and 9 (loaded on demand). Issue #43.

**Verdict:** a cause stated before it is reproduced, traced through every layer and checked
against a second signal is a guess. Fill the ledger below while you diagnose, and run
`bug_ledger.py lint` on it before you name a cause.

## The ledger

`bug_ledger.py new` prints it. Six lines, each filled or given a reason it cannot be. Paste the filled ledger into the issue or PR thread: the tool stores nothing, it only reads the file you give it.

```
Symptom:        <who / where / exact words / the repro path from the ticket>
Reproduced:     <yes | no | not attempted because <reason>>
Layers:         <each layer from the client rule in to the client rule out: traced or not, and what it can do to the result>
Second signal:  <a signal other than the status code: what, window, result, and what it cannot show>
Disproof tried: <can our own side produce this symptom alone? what the test or check showed>
Confidence:     <high | medium | low>. Blind spots: <what the evidence cannot show>
```

## Steps

| # | Step | Why |
|---|---|---|
| 1 | Restate the symptom exactly: who, where, the words they saw, the repro path in the ticket. Read the issue body and linked tickets in full. | A paraphrase hides the detail that separates two causes. |
| 2 | Reproduce before you read the implementation, and before you conclude "not our bug". A unit test with fake data at real sizes is the minimum. | Reading first shapes the fix around a theory (`bug-fix` rule 1). |
| 3 | Trace every layer on the data path, in order, and write what each can do to the result: client rule, screen, server slice or filter, upstream filter, response metadata, client rule again. Take sizes from data, not guesses. | A path traced only to the first suspicious layer misses the one after it. |
| 4 | When the status says healthy, get a second signal that can disagree: a response size, a span count, a row count. Write what it cannot show. | A 200 says the request finished, not that the body was right. |
| 5 | Try to disprove "it is upstream or setup": can our own side produce this symptom with a correct upstream? | Evidence gathered only for the first theory can only support it. |
| 6 | State confidence and the blind spots. High needs a reproduction and a second signal that agrees. | The reader decides what to do from what you could not see. |
| 7 | A message that states a cause goes out with the ledger filled, or with its gap stated ("not reproduced; cannot see the upstream logs"). | An untested "likely X" in a team thread is read as a finding. |

## Signals table (fill one per project)

A project's own skill or docs hold the real table. The shape:

| Signal | Where | Shows | Cannot show |
|---|---|---|---|
| Application log | the service's stdout log | what the code chose to log | anything it did not log, such as the body |
| Platform request log | the host's request log | wire status, response size, latency | which user or tenant; the body; a 304's body |
| Error tracker | its project | thrown or captured errors | handled 4xx and any "successful" wrong answer |

## Bug classes

Each class needs a real case; add one only with the issue that showed it.

| Class | Looks like | Check |
|---|---|---|
| Filter after slice | A list is empty or short although matching items exist. The server takes a fixed-size slice of a larger set, an upstream filter then drops items, and the client treats any page shorter than the page size as the last one. An empty first page ends the list. | Simulate every page against the real set size. Read the client's end-of-list rule. Prefer an explicit "has more" from the server over inferring it from page length. Case: issue #43. |
| Healthy status, wrong body | Every app log line says 200 and the user sees nothing. In the session behind issue #43 (not recorded in the issue text) the app log said 200 where the platform request log showed 304 for the same calls; why was not investigated. A 304 carries no body, so the status alone cannot tell you what the user got. | Compare the response size per call with the size of a known empty response; confirm the empty size with a unit test. Case: issue #43. |
