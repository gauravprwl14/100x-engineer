#!/usr/bin/env bash
# Regression suite for scripts/brief_check.py: a closed question ("do not relitigate",
# "re-ask", "do not raise", "do not reopen") with no premise in its item is flagged and the
# same line with a premise is not; "do not raise an exception" and fenced code are never
# flagged; --review flags a "look for" / "check for" / "watch for" list or heading and
# passes a brief that gives the goal, diff and decisions; advisory exit 0, --strict exit 1,
# unreadable or oversized input exit 2. Fixtures: tests/fixtures/autopilot_audit/briefs/.
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
FX="$ROOT/tests/fixtures/autopilot_audit/briefs"
BC="$ROOT/scripts/brief_check.py"
OUT="$(mktemp -d)"; trap 'rm -rf "$OUT"' EXIT
PASS=0; FAIL=0
ok()   { PASS=$((PASS+1)); printf '  ok   %-72s\n' "$1"; }
bad()  { FAIL=$((FAIL+1)); printf '  FAIL %-72s\n' "$1"; cat "$OUT/c.out" "$OUT/c.err" 2>/dev/null | sed 's/^/       /' | head -12; }
rc_is(){ [ "$2" -eq "$1" ] && ok "$3" || bad "$3 (exit exp=$1 got=$2)"; }
has()  { grep -qE -- "$1" "$OUT/c.out" && ok "has: $1" || bad "missing: $1"; }
no()   { grep -qE -- "$1" "$OUT/c.out" && bad "false positive: $1" || ok "absent: $1"; }
count(){ local got; got="$(grep -c "\[$1\]" "$OUT/c.out")"; [ "$got" = "$2" ] && ok "$1 findings: $2" || bad "$1 findings exp=$2 got=$got"; }
bc()   { python3 "$BC" "$@" >"$OUT/c.out" 2>"$OUT/c.err"; }

echo "== autopilot-audit/AC-12: a closed question with no premise is flagged"
bc "$FX/closed-bad.md"; rc_is 0 $? "advisory by default: exit 0"
count closed-without-premise 5
for line in 5 7 8 9 12; do has "closed-bad.md:$line: \[closed-without-premise\]"; done
no "closed-bad.md:10:"
has "brief_check: 5 finding\(s\) in 1 input\(s\), advisory"
bc --strict "$FX/closed-bad.md"; rc_is 1 $? "--strict with findings: exit 1"

echo "== autopilot-audit/AC-12: the same lines with a premise pass"
bc --strict "$FX/closed-good.md"; rc_is 0 $? "premise in the item (also on a continuation line): exit 0"
count closed-without-premise 0
has "brief_check: 0 finding\(s\) in 1 input\(s\)$"
printf -- '- Do not reopen the cache decision.\n\nIt rests on reads being rare.\n' > "$OUT/split.md"
bc "$OUT/split.md"; count closed-without-premise 1
has "split.md:1:"
printf 'do not RELITIGATE this.\n' | python3 "$BC" - >"$OUT/c.out" 2>"$OUT/c.err"; rc_is 0 $? "stdin read"
has "^-:1: \[closed-without-premise\]"

echo "== autopilot-audit/AC-12: instructions that are not closed questions pass"
bc --strict "$FX/closed-benign.md"; rc_is 0 $? "a PR, a password, a modal, a log level and a premised list: exit 0"
count closed-without-premise 0
bc "$FX/closed-unexplained.md"; count closed-without-premise 2
has "closed-unexplained.md:3: \[closed-without-premise\]"
has "closed-unexplained.md:9: \[closed-without-premise\]"
no "closed-unexplained.md:(7|10):"

echo "== autopilot-audit/AC-13: --review flags a brief that lists findings to look for"
bc --review "$FX/review-steer.md"; rc_is 0 $? "--review advisory: exit 0"
count steers-review 3
for line in 5 9 11; do has "review-steer.md:$line: \[steers-review\]"; done
no "review-steer.md:(6|7):"
bc "$FX/review-steer.md"; count steers-review 0
bc --review --strict "$FX/review-steer.md"; rc_is 1 $? "--review --strict with findings: exit 1"

echo "== autopilot-audit/AC-13: a brief with only goal, diff and decisions passes --review"
bc --review --strict "$FX/review-clean.md"; rc_is 0 $? "clean review brief: exit 0"
count steers-review 0; count closed-without-premise 0

echo "== input errors"
bc "$OUT/missing.md"; rc_is 2 $? "an unreadable file: exit 2"
grep -q "cannot read" "$OUT/c.err" && ok "  says it cannot read it" || bad "  no read error"
python3 -c 'import sys; open(sys.argv[1],"w").write("a" * 1000001)' "$OUT/big.md"
bc "$OUT/big.md"; rc_is 2 $? "over 1,000,000 bytes: exit 2"
python3 -c 'import sys; open(sys.argv[1],"w").write("a" * 1000000)' "$OUT/limit.md"
bc --strict "$OUT/limit.md"; rc_is 0 $? "exactly 1,000,000 bytes: read"
bc "$FX/closed-good.md" "$FX/closed-bad.md"; has "in 2 input\(s\)"; count closed-without-premise 5
bc --help; rc_is 0 $? "--help exits 0"
has "--review"

echo
echo "brief_check: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]
