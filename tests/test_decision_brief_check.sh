#!/usr/bin/env bash
# Regression suite for decision_brief_check.py. Every rule has a planted violation, and every clean
# variant must produce 0 findings: a checker that rejects a readable brief gets ignored.
# Variants are cut from evals/fixtures/brief/good.md, so each failure is one edit away from
# a passing brief. Run: bash tests/test_decision_brief_check.sh
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BC="$ROOT/scripts/decision_brief_check.py"
FX="$ROOT/evals/fixtures/brief"
OUT="$(mktemp -d)"; trap 'rm -rf "$OUT"' EXIT

PASS=0; FAIL=0
ok()  { PASS=$((PASS+1)); printf '  ok   %s\n' "$1"; }
bad() { FAIL=$((FAIL+1)); printf '  FAIL %s\n' "$1"; sed 's/^/       /' "$OUT/bc.out"; }
run() { python3 "$BC" "$@" >"$OUT/bc.out" 2>&1; echo $? >"$OUT/bc.exit"; }

# variant <name> <python that edits the text t>: good.md with one planted change.
variant() {
  python3 - "$FX/good.md" "$OUT/$1.md" "$2" <<'PY' || { echo "variant $1: edit failed"; exit 1; }
import re, sys
t = orig = open(sys.argv[1]).read()
exec(sys.argv[3])
assert t != orig, "the edit changed nothing"
open(sys.argv[2], "w").write(t)
PY
}
# only <rule> <name>: the variant fails, with that rule and no other.
only() {
  run "$OUT/$2.md"
  rules="$(grep -o '\[[a-z-]*\]' "$OUT/bc.out" | sort -u | tr -d '[]' | tr '\n' ' ')"
  [ "$(cat "$OUT/bc.exit")" = 1 ] && [ "$rules" = "$1 " ] && ok "$1: $2 flagged, nothing else" \
    || { bad "$1: $2 (rules found: ${rules:-none})"; }
}
clean() { # clean <name> [decision_brief_check args...]: 0 findings and exit 0
  local f="$OUT/$1.md"; shift
  run "$@" "$f"
  grep -q "decision_brief_check: 0 finding" "$OUT/bc.out" && [ "$(cat "$OUT/bc.exit")" = 0 ] \
    && ok "clean: ${f##*/} has 0 findings" || bad "false positive in ${f##*/}"
}

echo "--- the shipped fixtures"
run "$FX/good.md"
grep -q "decision_brief_check: 0 finding" "$OUT/bc.out" && [ "$(cat "$OUT/bc.exit")" = 0 ] \
  && ok "good.md passes, exit 0" || bad "good.md must pass"
run "$FX/bad.md"
[ "$(cat "$OUT/bc.exit")" = 1 ] && ok "bad.md fails, exit 1" || bad "bad.md must fail"
for rule in plain-first scenario recommended runner-up flip defined flow-diagram; do
  grep -q "\[$rule\]" "$OUT/bc.out" && ok "bad.md trips $rule" || bad "bad.md does not trip $rule"
done
python3 "$BC" - <"$FX/good.md" >"$OUT/bc.out" 2>&1 && ok "stdin: good brief passes" || bad "stdin good"
python3 "$BC" - <"$FX/bad.md" >"$OUT/bc.out" 2>&1; [ $? = 1 ] && ok "stdin: bad brief fails" || bad "stdin bad"
run "$OUT/does-not-exist.md"
[ "$(cat "$OUT/bc.exit")" = 2 ] && ok "unreadable input exits 2" || bad "unreadable input must exit 2"

echo "--- detection: one planted violation per rule"
variant open-two-sentences 't = t.replace("yet, so we", "yet. We")'
only plain-first open-two-sentences
variant open-bullet 't = t.replace("Customers cannot", "- Customers cannot", 1)'
only plain-first open-bullet
variant open-long 't = t.replace("so we have to choose", "so " + "very " * 40 + "we have to choose")'
only plain-first open-long
variant one-option 't = t[: t.index("### Option B")] + t[t.index("## Recommendation"):]'
run "$OUT/one-option.md"; grep -q "\[options\]" "$OUT/bc.out" && ok "options: a single option flagged" || bad "options: single option"
variant no-negative 't = re.sub(r"- Negative: a customer.s laptop is stolen, support.*\n", "", t)'
only scenario no-negative
variant no-happy-b 't = re.sub(r"- Happy: a customer signs in, the browser carries.*\n", "", t)'
only scenario no-happy-b
variant label-only-scenario 't = t.replace("- Happy: a customer signs in, the browser sends the key on every request, and the page at `/me` shows their email.", "- Happy: works.")'
only scenario label-only-scenario
variant none-recommended 't = t.replace(" (Recommended)", "")'
only recommended none-recommended
variant two-recommended 't = t.replace("(JWT)", "(JWT) (Recommended)")'
only recommended two-recommended
variant no-runner-up 't = re.sub(r"Runner-up:.*\n\n", "", t)'
only runner-up no-runner-up
variant adjective-runner-up 't = re.sub(r"(Runner-up: Option B loses because).*", r"\1 it is clunkier and less elegant.", t)'
only runner-up adjective-runner-up
variant numbered-adjective-runner-up 't = re.sub(r"(Runner-up: Option B loses because).*", r"\1 it is clunkier.", t).replace("Option A", "Option 1").replace("Option B", "Option 2")'
only runner-up numbered-adjective-runner-up
variant runner-up-names-nothing 't = re.sub(r"Runner-up: Option B", "Runner-up: the other one", t)'
only runner-up runner-up-names-nothing
variant no-flip 't = re.sub(r"What would flip this:.*\n\n", "", t)'
only flip no-flip
variant short-flip 't = re.sub(r"(What would flip this:).*", r"\1 it depends.", t)'
only flip short-flip
variant adr-in-opening 't = t.replace("Customers cannot sign in", "Per ADR-0021, customers cannot sign in")'
only defined adr-in-opening
variant acronym-in-opening 't = t.replace("Customers cannot sign in", "Customers cannot sign in with SSO")'
only defined acronym-in-opening
variant option-before-heading 't = t.replace("so we have to choose how", "so Option A is our pick and we have to choose how")'
only defined option-before-heading
variant known-terms 't = t.replace("Customers cannot sign in", "Customers cannot sign in (UTF-8 names, SHA-256 keys, a VM, YES or NO)")'
clean known-terms
variant not-the-recommended 't = t.replace("### Option B:", "(not the recommended one)\n\n### Option B:", 1) if False else re.sub(r"(### Option B:[^\n]*)", r"\1 (not the recommended one)", t, count=1)'
clean not-the-recommended
variant option-never-defined 't = t.replace("Recommended: Option A,", "Recommended: Option C,")'
only defined option-never-defined
variant no-diagram 't = t[: t.index("```mermaid")]'
only flow-diagram no-diagram
variant missing-step 't = t.replace("  Server->>Store: create session row\n", "")'
only flow-diagram missing-step
variant arrow-chain-no-diagram 't = t[: t.index("## How sign-in works")] + "Flow: browser posts the form -> server checks the password -> server sets the cookie.\n"'
only flow-diagram arrow-chain-no-diagram

echo "--- the missing step is named, with its line"
run "$OUT/missing-step.md"
grep -q "step \`The server creates a session row.\`" "$OUT/bc.out" && ok "flow-diagram names the uncovered step" \
  || bad "flow-diagram does not name the step"

echo "--- no false positives: readable briefs in other shapes stay clean"
variant defined-inline 't = t.replace("Customers cannot sign in", "Under ADR-0021 (the login decision), customers cannot sign in")'
clean defined-inline
variant acronym-defined 't = t.replace("Customers cannot sign in", "Customers cannot sign in with single sign-on (SSO) or SSO: one login for many apps")'
clean acronym-defined
variant acronym-allowed 't = t.replace("Customers cannot sign in", "Customers cannot sign in with SSO")'
clean acronym-allowed --allow SSO
variant known-acronyms 't = t.replace("a random key", "a random key sent over HTTPS as JSON by the API")'
clean known-acronyms
variant letter-headings 't = t.replace("### Option A: ", "### A. ").replace("### Option B: ", "### B. ")'
clean letter-headings
variant bold-headings 't = t.replace("### Option A: Server sessions (Recommended)", "**Option A: Server sessions (Recommended)**").replace("### Option B: Signed login passes (JWT)", "**Option B: Signed login passes (JWT)**")'
clean bold-headings
variant numbered-options 't = t.replace("Option A", "Option 1").replace("Option B", "Option 2")'
clean numbered-options
variant runner-up-by-name 't = t.replace("Runner-up: Option B", "Runner-up: signed login passes")'
clean runner-up-by-name
variant label-heading 't = t.replace("What would flip this: the portal", "### What would flip this\n\nThe portal")'
clean label-heading
variant ids-in-code 't = t.replace("so we have to choose", "so (see `ADR-0021` and `docs/ADR-0007.md`) we have to choose")'
clean ids-in-code
variant allcaps-heading 't = t.replace("## How sign-in works", "## HOW SIGN-IN WORKS")'
clean allcaps-heading
variant list-without-cue-diagramless 't = t[: t.index("```mermaid")].replace("## How sign-in works", "## Checklist")'
clean list-without-cue-diagramless
variant two-step-list 't = t[: t.index("1. The customer")] + "1. The customer posts a form.\n2. The server sets a cookie.\n"'
clean two-step-list
variant no-flow-no-diagram 't = t[: t.index("## How sign-in works")]'
clean no-flow-no-diagram
variant fenced-code-skipped 't = t + "\n```text\nSID JWT ADR-0099 Option Z\n```\n"'
clean fenced-code-skipped

echo
echo "decision_brief_check: $PASS passed, $FAIL failed"
[ "$FAIL" = 0 ]
