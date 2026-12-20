#!/usr/bin/env bash
# Regression suite for scripts/facts_mine.py: `corrections` lists pushback replies typed in
# this project or one of its worktrees (not a sibling directory), newest first, truncated and
# redacted; `repeats` reports a sentence typed in enough DISTINCT sessions (not one typed many
# times in one session), with a rule/skill suggestion, plus facts active in two project stores.
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TMP="$(mktemp -d)"; OUT="$(mktemp -d)"; trap 'rm -rf "$TMP" "$OUT"' EXIT
FM="$ROOT/scripts/facts_mine.py"
export HUNDREDX_FACTS_DIR="$TMP/facts"; mkdir -p "$HUNDREDX_FACTS_DIR"
PASS=0; FAIL=0
ok()   { PASS=$((PASS+1)); printf '  ok   %-70s\n' "$1"; }
bad()  { FAIL=$((FAIL+1)); printf '  FAIL %-70s\n' "$1"; [ -s "$OUT/c.out" ] && sed 's/^/       /' "$OUT/c.out" | head -10; }
rc_is(){ [ "$2" -eq "$1" ] && ok "$3" || bad "$3 (exit exp=$1 got=$2)"; }
has()  { grep -qF -- "$1" "${2:-$OUT/c.out}" && ok "has: $1" || bad "missing: $1"; }
no()   { grep -qF -- "$1" "${2:-$OUT/c.out}" && bad "false positive: $1" || ok "absent: $1"; }
# field <python expression over the parsed --json output `d`> <expected>
field(){ local got; got="$(python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(eval(sys.argv[2]))' "$OUT/c.out" "$1" 2>&1)"
         [ "$got" = "$2" ] && ok "$1 = $2" || bad "$1 (exp=$2 got=$got)"; }

# line <file> <user|assistant> <text> <timestamp> <cwd> [extra JSON object merged into the record]
line() {
  python3 - "$@" <<'PY'
import json, sys
file, typ, text, ts, cwd = sys.argv[1:6]
content = text if typ == "user" else [{"type": "text", "text": text}]
rec = {"type": typ, "message": {"role": typ, "content": content}, "cwd": cwd, "timestamp": ts}
rec.update(json.loads(sys.argv[6]) if len(sys.argv) > 6 else {})
with open(file, "a") as f:
    f.write(json.dumps(rec) + "\n")
PY
}
PROPOSE="Two options: a new table or a new column. I recommend the new column."
# reply <file> <cwd> <day> <reply>: a recommendation and the user's reply to it.
reply() { line "$1" assistant "$PROPOSE" "2026-11-$3T10:00:00Z" "$2"; line "$1" user "$4" "2026-11-$3T10:01:00Z" "$2"; }

# A real repo with a linked worktree, and a sibling directory whose path shares its prefix.
G="$TMP/proj"; WT="$TMP/proj-wt"; SIB="$TMP/proj-other"
mkdir -p "$G" "$SIB"
(cd "$G" && git init -q && git config user.email t@t && git config user.name t \
  && git commit -q --allow-empty -m init && git worktree add -q "$WT" -b wt) >/dev/null 2>&1
mkdir -p "$WT/sub"

P="$TMP/projects"; mkdir -p "$P/-proj" "$P/-proj-wt" "$P/-proj-other" "$TMP/empty"
S1="$P/-proj/11111111-0000-0000-0000-000000000001.jsonl"
S2="$P/-proj-wt/22222222-0000-0000-0000-000000000002.jsonl"
S3="$P/-proj-other/33333333-0000-0000-0000-000000000003.jsonl"
LONG="no, C-LONG $(python3 -c 'print("filler " * 80)') TAIL-CUT"
reply "$S1" "$G" 01 "$LONG"
reply "$S1" "$G" 02 "no, we use pnpm here not npm C-ROOT"
reply "$S1" "$G" 03 "no, the key is sk-ant-abcdefghijklmnop1234 so mail bob@example.com or call +81 90-1234-5678 db postgres://admin:Sup3rS3cret@10.0.3.4:5432/app pw is Tr0ub4dor3 aws wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY C-REDACT"
reply "$S1" "$G" 06 "go ahead C-ACCEPT"
reply "$S2" "$WT/sub" 04 "don't touch the generated client C-WORKTREE"
reply "$S3" "$SIB" 05 "no, use yarn C-SIBLING"

echo "== corrections: only this project and its worktrees, newest first"
python3 "$FM" corrections --project "$G" --roots "$P" --json > "$OUT/c.out" 2>&1; rc_is 0 $? "exit 0 with corrections"
field '[i["timestamp"][:10] for i in d["items"]]' "['2026-11-04', '2026-11-03', '2026-11-02', '2026-11-01']"
field '"C-WORKTREE" in d["items"][0]["reply"]' True
no C-SIBLING
no C-ACCEPT
python3 "$FM" corrections --project "$WT" --roots "$P" --json > "$OUT/c.out" 2>&1
field 'len(d["items"])' 4
no C-SIBLING
python3 "$FM" corrections --project "$G" --roots "$P" --json --limit 2 > "$OUT/c.out" 2>&1
field '[i["timestamp"][:10] for i in d["items"]]' "['2026-11-04', '2026-11-03']"
python3 "$FM" corrections --project "$G" --roots "$P" --json --since 2026-11-03 > "$OUT/c.out" 2>&1
field 'len(d["items"])' 2

echo "== corrections: truncated and redacted"
python3 "$FM" corrections --project "$G" --roots "$P" --json > "$OUT/c.out" 2>&1
field '[len(i["reply"]) for i in d["items"] if "C-LONG" in i["reply"]]' "[300]"
no TAIL-CUT
has C-REDACT
has "[REDACTED]"
no "sk-ant-abcdefghijklmnop1234"
no "bob@example.com"
no "1234-5678"
no "Sup3rS3cret"
no "Tr0ub4dor3"
no "bPxRfiCYEXAMPLEKEY"

echo "== corrections: text output carries the warning and the next step"
python3 "$FM" corrections --project "$G" --roots "$P" > "$OUT/c.out" 2>&1; rc_is 0 $? "text exit 0"
has "never copy customer data, secrets or personal data into a fact"
has 'Distil each lasting project fact into `100x facts add ... --source user`; skip one-offs and anything already in `100x facts list`.'
has C-ROOT

echo "== corrections: terminal escapes are not printed"
E="$TMP/escape/-proj"; mkdir -p "$E"
reply "$E/44444444-0000-0000-0000-000000000004.jsonl" "$G" 07 $'no, ESC-REPLY \e]52;c;cHduZWQ=\a'
python3 "$FM" corrections --project "$G" --roots "$TMP/escape" > "$OUT/c.out" 2>&1
has ESC-REPLY
if LC_ALL=C grep -q $'[\x01-\x08\x0b-\x1f\x7f]' "$OUT/c.out"; then bad "control character printed"; else ok "no control character printed"; fi

R="$TMP/repeats"; mkdir -p "$R/-work"
session() { printf '%s/-work/%08d-0000-0000-0000-000000000000.jsonl' "$R" "$1"; }
# Four sessions, small wording changes each time: one cluster of 4 sessions.
line "$(session 1)" user "Never push directly to the main branch of this repo." "2026-11-10T10:00:00Z" /work/alpha
line "$(session 2)" user "never push directly to the main branch of this repository" "2026-11-11T10:00:00Z" /work/beta
line "$(session 3)" user "Please never push directly to main branch of this repo, thanks." "2026-11-12T10:00:00Z" /work/gamma
line "$(session 4)" user "You should never push directly to the main branch in this repo." "2026-11-13T10:00:00Z" /work/alpha
for n in 1 2 3 4; do
  line "$(session $n)" user "Review the diff and then run the tests before you open the PR." "2026-11-1${n}T11:00:00Z" /work/alpha
  # Four words: under the five-word floor even in four sessions.
  line "$(session $n)" user "run tests now SHORTFOUR" "2026-11-1${n}T12:00:00Z" /work/alpha
  line "$(session $n)" user "run the unit tests FIVEWORD" "2026-11-1${n}T13:00:00Z" /work/alpha
  # Four times in ONE session is one session.
  line "$(session 5)" user "Translate every Japanese label into English beside it SAMESESSION" "2026-11-1${n}T14:00:00Z" /work/alpha
done
for n in 1 2 3; do
  line "$(session $n)" user "Keep replies short and lead with the answer THREESESSIONS" "2026-11-1${n}T15:00:00Z" /work/alpha
done
# A resumed session copies an earlier turn, timestamp and all: still three sessions.
line "$(session 6)" user "Keep replies short and lead with the answer THREESESSIONS" "2026-11-11T15:00:00Z" /work/alpha
line "$(session 6)" assistant "never push directly to the main branch of this repo, noted" "2026-11-14T10:00:00Z" /work/alpha
line "$(session 6)" user "never push directly to the main branch of this repo SIDECHAIN" "2026-11-14T10:01:00Z" /work/alpha '{"isSidechain": true}'
for n in 1 2 3 4; do
  # A host relay of another agent's message, recorded as a user turn: not the person.
  line "$(session $((6+n)))" user "[T3 Code: the agent in T3 thread \"x\" sent this message, not the user.]
Deploy the staging branch with the release script RELAYED" "2026-11-1${n}T16:00:00Z" /work/alpha
  # Four sessions spawned the same day: a batch of agent briefs, not a habit.
  line "$(session $((10+n)))" user "Apply each request file to the shared document BATCHDAY" "2026-11-15T1${n}:00:00Z" /work/alpha
  # A brief marked with a caller-named prefix.
  line "$(session $((14+n)))" user "ORCH: report each chunk status at the end clearly SKIPPED" "2026-11-1${n}T17:00:00Z" /work/alpha
done

# Fact stores: one fact active in two stores (a third copy is retired), one active in only one.
# f and g hold opposite claims on one subject: not the same fact.
printf '%s' '{"version": 1, "facts": [{"id": "F-0001", "text": "Background jobs use Redis queues", "status": "active"}]}' > "$HUNDREDX_FACTS_DIR/f.json"
printf '%s' '{"version": 1, "facts": [{"id": "F-0001", "text": "Background jobs do not use Redis queues", "status": "active"}]}' > "$HUNDREDX_FACTS_DIR/g.json"
cat > "$HUNDREDX_FACTS_DIR/a.json" <<'JSON'
{"version": 1, "project": "a", "facts": [
 {"id": "F-0001", "text": "Use pnpm, never npm, for installing packages in this repo", "status": "active"},
 {"id": "F-0002", "text": "Run migrations through the safe wrapper script RETIREDPAIR", "status": "active"}]}
JSON
cat > "$HUNDREDX_FACTS_DIR/b.json" <<'JSON'
{"version": 1, "project": "b", "facts": [
 {"id": "F-0001", "text": "use pnpm never npm for installing packages", "status": "active"},
 {"id": "F-0002", "text": "Run migrations through the safe wrapper script RETIREDPAIR", "status": "retired"}]}
JSON
cat > "$HUNDREDX_FACTS_DIR/c.json" <<'JSON'
{"version": 1, "project": "c", "facts": [
 {"id": "F-0001", "text": "Use pnpm, never npm, for installing packages in this repo", "status": "retired"},
 {"id": "F-0002", "text": "Run migrations through the safe wrapper script RETIREDPAIR", "status": "retired"}]}
JSON
printf 'not json' > "$HUNDREDX_FACTS_DIR/d.json"
printf '{"ts": "x", "action": "add"}\n' > "$HUNDREDX_FACTS_DIR/a.log.jsonl"

echo "== repeats: distinct sessions, not mentions"
python3 "$FM" repeats --roots "$R" --json > "$OUT/c.out" 2>&1; rc_is 0 $? "exit 0 with repeats"
field '[(c["sessions"], c["form"]) for c in d["repeats"] if "push directly" in c["example"]]' "[(4, 'rule')]"
field '[c["projects"] for c in d["repeats"] if "push directly" in c["example"]]' "[['alpha', 'beta', 'gamma']]"
field '[(c["sessions"], c["form"]) for c in d["repeats"] if "Review the diff" in c["example"]]' "[(4, 'skill')]"
field '[c["sessions"] for c in d["repeats"] if "FIVEWORD" in c["example"]]' "[4]"
no SAMESESSION
no THREESESSIONS
no SHORTFOUR
no SIDECHAIN
no RELAYED
no BATCHDAY
has SKIPPED
python3 "$FM" repeats --roots "$R" --json --skip-prefix "ORCH:" > "$OUT/c.out" 2>&1; no SKIPPED
python3 "$FM" repeats --roots "$R" --json --min-sessions 3 > "$OUT/c.out" 2>&1
field '[c["sessions"] for c in d["repeats"] if "THREESESSIONS" in c["example"]]' "[3]"
python3 "$FM" repeats --roots "$R" --json --limit 1 > "$OUT/c.out" 2>&1
field 'len(d["repeats"])' 1
python3 "$FM" repeats --roots "$R" --json --since 2026-11-12 > "$OUT/c.out" 2>&1
field '[c["sessions"] for c in d["repeats"] if "push directly" in c["example"]]' "[]"

echo "== repeats: global rule candidates from the fact stores"
python3 "$FM" repeats --roots "$R" --json > "$OUT/c.out" 2>&1
field '[c["stores"] for c in d["global_rule_candidates"]]' "[['a', 'b']]"
no RETIREDPAIR
python3 "$FM" repeats --roots "$R" > "$OUT/c.out" 2>&1; rc_is 0 $? "text exit 0"
has "Global rule candidates"
has "2 stores (a, b): Use pnpm, never npm"
has "Suggestions only, nothing was written"

echo "== nothing to report"
EMPTYFACTS="$TMP/nofacts"; mkdir -p "$EMPTYFACTS"
HUNDREDX_FACTS_DIR="$EMPTYFACTS" python3 "$FM" repeats --roots "$TMP/empty" > "$OUT/c.out" 2>&1; rc_is 0 $? "repeats on empty roots exits 0"
has "Nothing found"
python3 "$FM" corrections --project "$G" --roots "$TMP/empty" > "$OUT/c.out" 2>&1; rc_is 0 $? "corrections on empty roots exits 0"
has "Nothing found"
no "Distil each"
HUNDREDX_FACTS_DIR="$EMPTYFACTS" python3 "$FM" repeats --roots "$TMP/empty" --json > "$OUT/c.out" 2>&1
field 'd["repeats"] == [] and d["global_rule_candidates"] == []' True

echo "== bad input"
python3 "$FM" repeats --roots "$R" --since yesterday > "$OUT/c.out" 2>&1; rc_is 2 $? "exit 2 on a malformed --since"
python3 "$FM" repeats --roots "$R" --min-sessions 0 > "$OUT/c.out" 2>&1; rc_is 2 $? "exit 2 on --min-sessions 0"
python3 "$FM" corrections --roots "$R" --limit 0 > "$OUT/c.out" 2>&1; rc_is 2 $? "exit 2 on --limit 0"

echo
echo "passed: $PASS   failed: $FAIL"
[ "$FAIL" -eq 0 ]
