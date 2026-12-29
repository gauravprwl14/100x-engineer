#!/usr/bin/env bash
# Regression suite for scripts/pr_review_gate.py G5-checked diagnostic:
# - missing suggestion-checks.json entry reports `100x pr_suggest`, not `check_suggestions.py`
# - matching suggestion-checks.json entry passes G5-checked (no false positive)
# Run: bash tests/test_pr_review_gate.sh
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
FIX="$ROOT/evals/fixtures/pr-review/example-run"
PRD="PR-9999__backend-reset-rate-limit__dana"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
OUT="$TMP/out"
PASS=0; FAIL=0
ok()  { PASS=$((PASS+1)); printf '  ok   %-64s\n' "$1"; }
bad() { FAIL=$((FAIL+1)); printf '  FAIL %-64s\n' "$1"; sed 's/^/       /' "$OUT" | head -12; }

echo "pr_review_gate:"

# 1. Clean golden fixture passes (no false positive)
cp -R "$FIX" "$TMP/clean"
python3 "$ROOT/scripts/pr_review_gate.py" "$TMP/clean/$PRD" --no-render-mermaid >"$OUT" 2>&1; rc=$?
if [ "$rc" -eq 0 ]; then
  ok "golden fixture passes pr_review_gate"
else
  bad "golden fixture failed (exit $rc)"
fi

# 2. Remove suggestion-checks.json so G5-checked triggers
cp -R "$FIX" "$TMP/broken"
rm -f "$TMP/broken/$PRD/suggestion-checks.json"
python3 "$ROOT/scripts/pr_review_gate.py" "$TMP/broken/$PRD" --no-render-mermaid >"$OUT" 2>&1; rc=$?
if [ "$rc" -ne 0 ] && grep -q "100x pr_suggest" "$OUT" && ! grep -q "check_suggestions.py" "$OUT"; then
  ok "G5-checked failure points to '100x pr_suggest' (not check_suggestions.py)"
else
  bad "G5-checked message wrong or did not fail (exit $rc)"
fi

echo
echo "pr_review_gate: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]
