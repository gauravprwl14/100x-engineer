# Review brief

Goal: add a field to the widget form; done when the field saves and shows.

Diff: `git diff base...head`.

Decisions: D1 keep one table, because no caller needs two.

Run the tests and check for yourself that they pass, then report each finding with its severity.

- Look for the spec at specs/x/spec.md.
- Check for yourself that the verify commands exit 0.

Verify commands (check for exit 0):
- bash tests/run.sh
