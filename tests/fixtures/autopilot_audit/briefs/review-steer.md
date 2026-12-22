# Review brief

Goal: add a field to the widget form. Diff: `git diff base...head`.

Look for:
- a missing ownership check
- a query inside the loop

## What to check for

- Watch out for a race between the two writes.
