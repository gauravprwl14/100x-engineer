#!/usr/bin/env bash
# Regression suite for check_agents_md.py. Asserts detection of missing files,
# missing required patterns, optional gaps, duplicate CLAUDE.md, and unstructured
# long files, plus zero false positives on a clean, well-formed AGENTS.md.
# Run: bash tests/test_check_agents_md.sh
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TMP="$(mktemp -d)"; OUT="$(mktemp -d)"; trap 'rm -rf "$TMP" "$OUT"' EXIT
CK="$ROOT/scripts/check_agents_md.py"
cd "$TMP" || exit 1

PASS=0; FAIL=0
expect() { # expect <0|1> <label> [args...]
  local exp="$1" label="$2"; shift 2
  python3 "$CK" "$@" >"$OUT/ck.out" 2>&1; local got=$?
  if [ "$got" -eq "$exp" ]; then PASS=$((PASS+1)); printf '  ok   %-64s\n' "$label"
  else FAIL=$((FAIL+1)); printf '  FAIL %-64s exit exp=%s got=%s\n' "$label" "$exp" "$got"; sed 's/^/       /' "$OUT/ck.out"; fi
}
has() { grep -q -- "$1" "$OUT/ck.out" && { PASS=$((PASS+1)); printf '  ok   %-64s\n' "reported: $1"; } \
        || { FAIL=$((FAIL+1)); printf '  FAIL %-64s\n' "NOT reported: $1"; sed 's/^/       /' "$OUT/ck.out"; }; }
nothas() { grep -q -- "$1" "$OUT/ck.out" && { FAIL=$((FAIL+1)); printf '  FAIL %-64s\n' "false positive: $1"; sed 's/^/       /' "$OUT/ck.out"; } \
        || { PASS=$((PASS+1)); printf '  ok   %-64s\n' "no false positive: $1"; }; }

# =========================================================================
# 1. No AGENTS.md or CLAUDE.md present -> exit 1
# =========================================================================
mkdir -p "$TMP/empty"
expect 1 "no AGENTS.md or CLAUDE.md fails" "$TMP/empty"
has "no AGENTS.md or CLAUDE.md found"

# =========================================================================
# 2. Missing required patterns -> exit 1
# =========================================================================
mkdir -p "$TMP/missing_both"
cat > "$TMP/missing_both/AGENTS.md" <<'EOF'
# Project notes

Write good code and be helpful.
EOF
expect 1 "missing both required checks fails" "$TMP/missing_both"
has "\[MISS\] named prove-it command"
has "\[MISS\] scope discipline"
has "2 required pattern(s) missing"

mkdir -p "$TMP/missing_cmd"
cat > "$TMP/missing_cmd/AGENTS.md" <<'EOF'
# AGENTS.md

Keep each diff scoped and avoid drive-by refactors.
EOF
expect 1 "missing prove-it command fails" "$TMP/missing_cmd"
has "\[MISS\] named prove-it command"
has "ok   scope discipline"
has "1 required pattern(s) missing"

mkdir -p "$TMP/missing_scope"
cat > "$TMP/missing_scope/AGENTS.md" <<'EOF'
# AGENTS.md

Run tests before committing:

```bash
pytest -q
```
EOF
expect 1 "missing scope discipline fails" "$TMP/missing_scope"
has "ok   named prove-it command"
has "\[MISS\] scope discipline"
has "1 required pattern(s) missing"

# =========================================================================
# 3. Optional gaps reported without failing when required patterns pass
# =========================================================================
mkdir -p "$TMP/minimal_ok"
cat > "$TMP/minimal_ok/AGENTS.md" <<'EOF'
# AGENTS.md

Run `npm test` to verify changes.
Keep each change focused and scoped.
EOF
expect 0 "minimal AGENTS.md with both required checks passes" "$TMP/minimal_ok"
has "ok   named prove-it command"
has "ok   scope discipline"
has "\[gap \] prefer editing over creating"
has "\[gap \] generated-code prohibition"
has "\[gap \] dependency-addition rule"
has "\[gap \] comment discipline"
has "\[gap \] no suppression of checks"
has "\[gap \] no AI attribution / no process leakage"
has "\[gap \] numeric budget"
has "\[gap \] narrowest-check-first guidance"
has "\[gap \] nested/local override note"
has "\[gap \] defers to authoritative docs"
has "0 required pattern(s) missing"

# =========================================================================
# 4. CLAUDE.md handling: only CLAUDE.md, duplicate CLAUDE.md, pointer CLAUDE.md
# =========================================================================
mkdir -p "$TMP/claude_only"
cat > "$TMP/claude_only/CLAUDE.md" <<'EOF'
# CLAUDE.md

Run `pytest` to verify changes. Keep each diff focused.
EOF
expect 0 "CLAUDE.md without AGENTS.md warns but passes required checks" "$TMP/claude_only"
has "\[WARN\] CLAUDE.md exists but AGENTS.md does not"

mkdir -p "$TMP/claude_dup"
cat > "$TMP/claude_dup/AGENTS.md" <<'EOF'
# AGENTS.md

Run `cargo test` to check. Keep each diff scoped.
EOF
{
  echo "# CLAUDE.md"
  for i in $(seq 1 15); do echo "Rule $i: do not duplicate documentation."; done
} > "$TMP/claude_dup/CLAUDE.md"
expect 0 "duplicate full CLAUDE.md emits warning" "$TMP/claude_dup"
has "\[WARN\] CLAUDE.md is a second full document, not a pointer"

mkdir -p "$TMP/claude_ptr/.github" "$TMP/claude_ptr/.claude"
cat > "$TMP/claude_ptr/.github/AGENTS.md" <<'EOF'
# AGENTS.md

Run `go test ./...` to verify. Keep diffs scoped.
EOF
printf 'See @AGENTS.md.\n' > "$TMP/claude_ptr/.claude/CLAUDE.md"
expect 0 ".github/AGENTS.md + .claude/CLAUDE.md pointer is recognized" "$TMP/claude_ptr"
has "ok   CLAUDE.md is a pointer to AGENTS.md"
nothas "\[WARN\]"

# =========================================================================
# 5. Structure warning: >120 lines with <5 headings vs >=5 headings
# =========================================================================
mkdir -p "$TMP/unstructured"
{
  echo "# AGENTS.md"
  echo ""
  echo "## Verification"
  echo 'Run `pytest` to verify. Keep each diff scoped.'
  for i in $(seq 1 125); do echo "Extra prose line $i."; done
} > "$TMP/unstructured/AGENTS.md"
expect 0 "long unstructured file (>120 lines, <5 headings) warns" "$TMP/unstructured"
has "\[WARN\].*lines with only 1 section headings"

mkdir -p "$TMP/structured"
{
  echo "# AGENTS.md"
  echo ""
  echo "## Verification"
  echo 'Run `pytest` to verify. Keep each diff scoped.'
  for s in 1 2 3 4 5; do
    echo ""
    echo "## Section $s"
    for i in $(seq 1 25); do echo "Structured line $s-$i."; done
  done
} > "$TMP/structured/AGENTS.md"
expect 0 "long structured file (>120 lines, >=5 headings) does not warn" "$TMP/structured"
nothas "\[WARN\]"

# =========================================================================
# 6. Clean, well-formed AGENTS.md: zero warnings, zero gaps, exit 0
# =========================================================================
mkdir -p "$TMP/clean"
cat > "$TMP/clean/AGENTS.md" <<'EOF'
# AGENTS.md

This file summarises but does not replace `CONTRIBUTING.md`.

## Prove-it command

Run the narrowest check first before broadening:

```bash
pnpm test
```

## Scope and files

- Keep diffs scoped; no drive-by refactors or unrelated formatting.
- Prefer editing existing files over creating new ones.
- Never hand-edit generated files.
- Check for an existing alternative before adding a new dependency.

## Code style and checks

- Comments explain why, never what.
- Never suppress checks (no `@ts-ignore`, `# type: ignore`, or `eslint-disable`).
- Never include AI attribution or leak conversation or tool usage into commits.
- Keep individual files under 300 lines.

## Overrides

If a subdirectory has its own `AGENTS.md`, the closest applicable file wins.
EOF
printf '@AGENTS.md\n' > "$TMP/clean/CLAUDE.md"

expect 0 "clean, well-formed AGENTS.md passes with exit 0" "$TMP/clean"
has "ok   CLAUDE.md is a pointer to AGENTS.md"
has "ok   named prove-it command"
has "ok   scope discipline"
has "ok   prefer editing over creating"
has "ok   generated-code prohibition"
has "ok   dependency-addition rule"
has "ok   comment discipline"
has "ok   no suppression of checks"
has "ok   no AI attribution / no process leakage"
has "ok   numeric budget"
has "ok   narrowest-check-first guidance"
has "ok   nested/local override note"
has "ok   defers to authoritative docs"
has "0 required pattern(s) missing"
nothas "\[MISS\]"
nothas "\[gap \]"
nothas "\[WARN\]"

echo
echo "check_agents_md: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]
