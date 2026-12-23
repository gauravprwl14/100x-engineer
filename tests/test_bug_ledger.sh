#!/usr/bin/env bash
# Regression suite for scripts/bug_ledger.py (issue #43):
# AC-1 `new` prints the six-line ledger and `lint` on it reports six empty lines;
# AC-2 a filled ledger passes, "not attempted because <reason>" counts as filled and a bare
#      "not attempted" does not, bullets and bold labels parse;
# AC-3 `gate` flags a cause claim while a ledger line is empty and passes a message that
#      states its gap, or any message once the ledger is filled;
# AC-4 `gate` passes a message with no cause claim ("likely to be fast") and ignores fenced
#      code and quoted lines;
# AC-5 advisory exit 0, --strict exit 1 on findings, exit 2 on unreadable or oversized input.
# Fixtures: tests/fixtures/bug_ledger/.
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
FX="$ROOT/tests/fixtures/bug_ledger"
BL="$ROOT/scripts/bug_ledger.py"
OUT="$(mktemp -d)"; trap 'rm -rf "$OUT"' EXIT
PASS=0; FAIL=0
ok()   { PASS=$((PASS+1)); printf '  ok   %-72s\n' "$1"; }
bad()  { FAIL=$((FAIL+1)); printf '  FAIL %-72s\n' "$1"; cat "$OUT/c.out" "$OUT/c.err" 2>/dev/null | sed 's/^/       /' | head -12; }
rc_is(){ [ "$2" -eq "$1" ] && ok "$3" || bad "$3 (exit exp=$1 got=$2)"; }
has()  { grep -qE -- "$1" "$OUT/c.out" && ok "has: $1" || bad "missing: $1"; }
no()   { grep -qE -- "$1" "$OUT/c.out" && bad "false positive: $1" || ok "absent: $1"; }
count(){ local got; got="$(grep -c "\[$1\]" "$OUT/c.out")"; [ "$got" = "$2" ] && ok "$1 findings: $2" || bad "$1 findings exp=$2 got=$got"; }
bl()   { python3 "$BL" "$@" >"$OUT/c.out" 2>"$OUT/c.err"; }

echo "== bug-ledger/AC-1: new prints the template, lint on it reports six empty lines"
bl new; rc_is 0 $? "new: exit 0"
python3 "$BL" new > "$OUT/new.md"
[ "$(grep -c ':' "$OUT/new.md")" -ge 6 ] && ok "template has the six labels" || bad "template is short"
cmp -s "$OUT/new.md" "$FX/ledger-empty.md" && ok "fixture matches what new prints" || bad "fixture ledger-empty.md is stale"
bl lint "$OUT/new.md"; count empty-line 6; rc_is 0 $? "advisory by default: exit 0"
has "bug_ledger: 6 finding\(s\) in 1 input\(s\), advisory"
for label in Symptom Reproduced Layers "Second signal" "Disproof tried" Confidence; do has "$label: is empty"; done

echo "== bug-ledger/AC-2: a filled ledger passes; a reason counts, a bare not-attempted does not"
bl lint --strict "$FX/ledger-filled.md"; rc_is 0 $? "filled ledger: exit 0"
has "bug_ledger: 0 finding\(s\) in 1 input\(s\)$"
bl lint --strict "$FX/ledger-reason.md"; rc_is 0 $? "bullets, bold label, 'not attempted because <reason>': exit 0"
bl lint "$FX/ledger-partial.md"
count bare-not-attempted 1; has "ledger-partial.md:2: \[bare-not-attempted\]"
count empty-line 3; has "ledger-partial.md:3: \[empty-line\] Layers"; has "ledger-partial.md:4:"; has "ledger-partial.md:5:"
count missing-line 1; has "\[missing-line\] Confidence"
printf 'Symptom: x\nReproduced: not attempted because\n' > "$OUT/dangling.md"
bl lint "$OUT/dangling.md"; count bare-not-attempted 1
printf 'Symptom: x\nReproduced: No, I ran it twice\nLayers: a\nSecond signal: b\nDisproof tried: c\nConfidence: low.\n' > "$OUT/no.md"
bl lint --strict "$OUT/no.md"; rc_is 0 $? "'No, ...' counts as an answer"

echo "== bug-ledger/AC-3: a cause claim with an empty ledger line is flagged"
bl gate --ledger "$FX/ledger-partial.md" "$FX/msg-claim.md"; rc_is 0 $? "advisory by default: exit 0"
count untested-cause-claim 1; has "msg-claim.md:3: \[untested-cause-claim\] \"likely a\""
has "Layers"; has "Confidence"
bl gate --strict --ledger "$FX/ledger-empty.md" "$FX/msg-claim.md"; rc_is 1 $? "--strict with a finding: exit 1"
echo "== bug-ledger/AC-3: a stated gap, or a filled ledger, passes"
bl gate --strict --ledger "$FX/ledger-partial.md" "$FX/msg-gap.md"; rc_is 0 $? "message states its gap: exit 0"
count untested-cause-claim 0
bl gate --strict --ledger "$FX/ledger-filled.md" "$FX/msg-claim.md"; rc_is 0 $? "filled ledger, same message: exit 0"
printf 'It is probably a config problem.\n' | python3 "$BL" gate --ledger "$FX/ledger-empty.md" - >"$OUT/c.out" 2>"$OUT/c.err"
rc_is 0 $? "stdin message"; has "^-:1: \[untested-cause-claim\]"

echo "== bug-ledger/AC-4: no cause claim, fenced code and quotes are not flagged"
bl gate --strict --ledger "$FX/ledger-empty.md" "$FX/msg-clean.md"; rc_is 0 $? "'likely to be fast' is not a cause claim: exit 0"
bl gate --strict --ledger "$FX/ledger-empty.md" "$FX/msg-fenced.md"; rc_is 0 $? "claim only in a quote and a code fence: exit 0"
for phrase in "the root cause is the cache" "this is not our bug" "it is working as designed" "caused by the proxy" "a setup problem"; do
  printf '%s\n' "$phrase" | python3 "$BL" gate --ledger "$FX/ledger-empty.md" - >"$OUT/c.out" 2>"$OUT/c.err"
  grep -q "untested-cause-claim" "$OUT/c.out" && ok "flagged: $phrase" || bad "not flagged: $phrase"
done

echo "== bug-ledger/AC-5: input errors"
bl lint "$OUT/missing.md"; rc_is 2 $? "unreadable ledger: exit 2"
grep -q "cannot read" "$OUT/c.err" && ok "  says it cannot read it" || bad "  no read error"
bl gate --ledger "$FX/ledger-empty.md" "$OUT/missing.md"; rc_is 2 $? "unreadable message: exit 2"
bl gate --ledger "$OUT/missing.md" "$FX/msg-claim.md"; rc_is 2 $? "unreadable ledger for gate: exit 2"
python3 -c 'import sys; open(sys.argv[1],"w").write("a" * 1000001)' "$OUT/big.md"
bl lint "$OUT/big.md"; rc_is 2 $? "over 1,000,000 bytes: exit 2"
python3 -c 'import sys; open(sys.argv[1],"w").write("a" * 1000000)' "$OUT/limit.md"
bl lint --strict "$OUT/limit.md"; rc_is 1 $? "exactly 1,000,000 bytes: read (and six lines missing)"
bl --help; rc_is 0 $? "--help exits 0"
bl lint; rc_is 2 $? "lint without a file: usage error, exit 2"

echo
echo "bug_ledger: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]
