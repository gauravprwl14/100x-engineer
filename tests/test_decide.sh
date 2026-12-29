#!/usr/bin/env bash
# Regression suite for scripts/decide.py cmd_drift edge cases:
# - non-zero git diff exit emits a diagnostic and increments stale (never silent 0 drift)
# - malformed revisit_by date emits a warning and increments stale
# - valid clean ADR reports 0 decisions needing attention (no false positive)
# Run: bash tests/test_decide.sh
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TOOL="$ROOT/scripts/decide.py"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
OUT="$TMP/out"
PASS=0; FAIL=0
ok()  { PASS=$((PASS+1)); printf '  ok   %-64s\n' "$1"; }
bad() { FAIL=$((FAIL+1)); printf '  FAIL %-64s\n' "$1"; sed 's/^/       /' "$OUT" | head -12; }

new_repo() {
  local dir="$TMP/$1"
  mkdir -p "$dir/docs/engineering/decisions" "$dir/src"
  cd "$dir" || exit 1
  git init -q -b main
  git config user.email t@t
  git config user.name t
  echo "v1" > src/app.py
  git add -A && git commit -qm init
}

write_adr() {
  local file="$1" commit="$2" revisit="$3"
  cat > "$file" <<EOF
# ADR-0001: Test decision

\`\`\`json meta
{
  "id": "ADR-0001",
  "title": "Test decision",
  "status": "accepted",
  "commit": "$commit",
  "affects": ["src/**"],
  "revisit_by": "$revisit"
}
\`\`\`
EOF
}

echo "decide drift:"

# 1. Clean ADR: valid commit, no drift, future revisit_by -> exit 0
new_repo clean
HEAD_SHA="$(git rev-parse --short HEAD)"
write_adr "docs/engineering/decisions/ADR-0001-clean.md" "$HEAD_SHA" "2099-12-31"
python3 "$TOOL" drift >"$OUT" 2>&1; rc=$?
if [ "$rc" -eq 0 ] && grep -q "0 decision(s) need attention" "$OUT"; then
  ok "clean ADR with valid commit and future revisit_by exits 0"
else
  bad "clean ADR unexpectedly failed (exit $rc)"
fi

# 2. Bad commit ref: git diff fails -> exit 1, diagnostic reported
new_repo badcommit
write_adr "docs/engineering/decisions/ADR-0001-bad-commit.md" "deadbeefdeadbeef" "2099-12-31"
python3 "$TOOL" drift >"$OUT" 2>&1; rc=$?
if [ "$rc" -eq 1 ] && grep -q "ERROR ADR-0001" "$OUT" && grep -q "git diff failed" "$OUT" && grep -q "1 decision(s) need attention" "$OUT"; then
  ok "invalid commit ref fails git diff: reports ERROR and exits 1"
else
  bad "invalid commit ref not reported (exit $rc)"
fi

# 3. Malformed revisit_by date -> exit 1, warning reported
new_repo baddate
HEAD_SHA="$(git rev-parse --short HEAD)"
write_adr "docs/engineering/decisions/ADR-0001-bad-date.md" "$HEAD_SHA" "not-a-date"
python3 "$TOOL" drift >"$OUT" 2>&1; rc=$?
if [ "$rc" -eq 1 ] && grep -q "WARN  ADR-0001" "$OUT" && grep -q "malformed revisit_by date" "$OUT" && grep -q "1 decision(s) need attention" "$OUT"; then
  ok "malformed revisit_by date reports WARN and exits 1"
else
  bad "malformed revisit_by date not reported (exit $rc)"
fi

echo
echo "decide: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]
