Symptom:        A user sees an empty list on the list screen; the ticket's repro path is Home > List.
Reproduced:     yes, a unit test at real sizes returns an empty page 1 (tests/list.repro.spec.ts, run 2026-01-05).
Layers:         client rule in traced (a short page ends the list); screen traced; server slice traced; upstream filter traced; response meta traced; client rule out traced.
Second signal:  platform request log response size, 120 bytes on every 200 for the user; cannot show the body.
Disproof tried: our own side produces the empty list with a correct upstream (the test above).
Confidence:     high. Blind spots: the upstream's own logs are not reachable.
