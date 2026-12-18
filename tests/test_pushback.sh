#!/usr/bin/env bash
# Regression suite for scripts/pushback.py: a reply to a recommending message is classed
# accept, pushback or unclear; replies to other messages, subagent turns, injected text
# and repeated copies of one reply are not counted; the word lists match what they claim
# and not their near misses; and a transcript with no recommendation reports nothing.
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TMP="$(mktemp -d)"; OUT="$(mktemp -d)"; trap 'chmod -R u+rw "$TMP" 2>/dev/null; rm -rf "$TMP" "$OUT"' EXIT
PB="$ROOT/scripts/pushback.py"
PASS=0; FAIL=0
ok()   { PASS=$((PASS+1)); printf '  ok   %-70s\n' "$1"; }
bad()  { FAIL=$((FAIL+1)); printf '  FAIL %-70s\n' "$1"; [ -s "$OUT/c.out" ] && sed 's/^/       /' "$OUT/c.out" | head -10; }
rc_is(){ [ "$2" -eq "$1" ] && ok "$3" || bad "$3 (exit exp=$1 got=$2)"; }
has()  { grep -qF -- "$1" "${2:-$OUT/c.out}" && ok "has: $1" || bad "missing: $1"; }
no()   { grep -qF -- "$1" "${2:-$OUT/c.out}" && bad "false positive: $1" || ok "absent: $1"; }
# field <python expression over the parsed --json output `d`> <expected>
field(){ local got; got="$(python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(eval(sys.argv[2]))' "$OUT/c.out" "$1" 2>&1)"
         [ "$got" = "$2" ] && ok "$1 = $2" || bad "$1 (exp=$2 got=$got)"; }

# line <file> <user|assistant> <text> <timestamp> [extra JSON object merged into the record]
line() {
  python3 - "$@" <<'PY'
import json, sys
file, typ, text, ts = sys.argv[1:5]
content = text if typ == "user" else [{"type": "text", "text": text}]
rec = {"type": typ, "message": {"role": typ, "content": content}, "cwd": "/repo/app", "timestamp": ts}
rec.update(json.loads(sys.argv[5]) if len(sys.argv) > 5 else {})
with open(file, "a") as f:
    f.write(json.dumps(rec) + "\n")
PY
}
PROPOSE="Two options: a new table or a new column. I recommend the new column."
PLAIN="The migration ran and all 40 tests pass."
# pair <file> <assistant text> <reply> <day-of-month, counter>: one recommendation and its reply.
N=0
pair() { N=$((N+1)); local ts; ts="$(printf '2026-09-%02dT10:00' "$N")"
         line "$1" assistant "$2" "${ts}:00Z"; line "$1" user "$3" "${ts}:30Z"; }

P="$TMP/projects"; mkdir -p "$P/-repo-app" "$P/-repo-fork" "$TMP/clean/-repo-app" "$TMP/empty"
S="$P/-repo-app/11111111-0000-0000-0000-000000000001.jsonl"
F="$P/-repo-fork/22222222-0000-0000-0000-000000000002.jsonl"

line "$S" assistant "$PROPOSE" "2026-10-05T10:00:00Z"
line "$S" user "go ahead" "2026-10-05T10:01:00Z"
line "$S" assistant "$PROPOSE" "2026-10-06T10:00:00Z"
line "$S" user "can't we use the existing orders table for this" "2026-10-06T10:01:00Z"
# Only the first typed reply answers the recommendation; the next one is a new message.
line "$S" assistant "$PROPOSE" "2026-10-07T10:00:00Z"
line "$S" user "what time does the nightly job run" "2026-10-07T10:01:00Z"
line "$S" user "no, SECOND-REPLY" "2026-10-07T10:02:00Z"
# Dated exactly on the --since day used below.
line "$S" assistant "$PROPOSE" "2026-11-01T00:00:00Z"
line "$S" user "yes" "2026-11-01T00:00:30Z"
# The same words on a later day are a second reply, not a duplicate.
line "$S" assistant "$PROPOSE" "2026-11-03T10:00:00Z"
line "$S" user "go ahead" "2026-11-03T10:01:00Z"
# A reply to a message that recommended nothing is out of scope.
line "$S" assistant "$PLAIN" "2026-11-04T10:00:00Z"
line "$S" user "no, run them again" "2026-11-04T10:01:00Z"
# A tool call and its result between the recommendation and the reply do not break the pair.
line "$S" assistant "$PROPOSE" "2026-11-05T10:00:00Z"
line "$S" assistant "" "2026-11-05T10:00:20Z" '{"message": {"role": "assistant", "content": [{"type": "tool_use", "name": "Bash"}]}}'
line "$S" user "" "2026-11-05T10:00:30Z" '{"message": {"role": "user", "content": [{"type": "tool_result", "content": "ok"}]}}'
line "$S" user "looks good to me, please continue with that plan" "2026-11-05T10:01:00Z"
# Not typed by a person: none of these counts, and none ends the wait for the real reply.
line "$S" assistant "$PROPOSE" "2026-11-06T10:00:00Z"
line "$S" user "no, SIDECHAIN-TURN" "2026-11-06T10:00:10Z" '{"isSidechain": true}'
line "$S" user "no, META-TURN" "2026-11-06T10:00:20Z" '{"isMeta": true}'
line "$S" user "<system-reminder>no, INJECTED-TURN</system-reminder>" "2026-11-06T10:00:30Z"
line "$S" user "Caveat: no, CAVEAT-TURN" "2026-11-06T10:00:31Z"
line "$S" user "[Request interrupted by user] no, INTERRUPT-TURN" "2026-11-06T10:00:32Z"
line "$S" user "This session is being continued from before. no, CONTINUED-TURN" "2026-11-06T10:00:33Z"
line "$S" user "Below is a conversation log. no, SUMMARY-TURN" "2026-11-06T10:00:34Z"
line "$S" user "[Orchestrator] why not reuse it, AGENT-TURN" "2026-11-06T10:00:40Z"
# An injected block ahead of the typed one in the same record.
line "$S" assistant "$PROPOSE" "2026-11-07T10:00:00Z"
line "$S" user "" "2026-11-07T10:01:00Z" '{"message": {"role": "user", "content": [{"type": "text", "text": "<ide_opened_file>a.py</ide_opened_file>"}, {"type": "text", "text": "no, BLOCK-TYPED"}]}}'
# A timestamp that is not a string is read as undated instead of stopping the run.
line "$S" assistant "$PROPOSE" "2026-11-08T10:00:00Z"
line "$S" user "go ahead" "x" '{"timestamp": 1790000000}'
printf 'this line is not json\n[1, 2]\n' >> "$S"

# A resumed session copies an earlier pair into a new file: counted once.
line "$F" assistant "$PROPOSE" "2026-10-05T10:00:00Z"
line "$F" user "go ahead" "2026-10-05T10:01:00Z"
# Same timestamp as a reply above, different words: a different reply.
line "$F" assistant "$PROPOSE" "2026-10-06T10:00:00Z"
line "$F" user "why not a view, SAME-STAMP" "2026-10-06T10:01:00Z"
# An undated reply cannot be told from a copy, so it is kept.
line "$F" assistant "$PROPOSE" "2026-11-08T10:00:00Z"
line "$F" user "go ahead" "x" '{"timestamp": null}'
# An unreadable transcript is skipped.
U="$P/-repo-fork/33333333-0000-0000-0000-000000000003.jsonl"
line "$U" assistant "$PROPOSE" "2026-11-09T10:00:00Z"; line "$U" user "no, UNREADABLE" "2026-11-09T10:01:00Z"
chmod 000 "$U"

echo "== pairing, counts and de-duplication"
python3 "$PB" --roots "$P" --json > "$OUT/c.out" 2>&1; rc_is 0 $? "exit 0 when replies exist"
if [ -r "$U" ]; then ok "(running as a user who can read mode-000 files: totals not asserted)"; else
field 'd["replies"]' 11
field 'd["total"]["accept"]' 6
field 'd["total"]["pushback"]' 4
field 'd["total"]["unclear"]' 1
field 'd["total"]["pushback_rate"]' 0.4
field 'd["by_month"]["2026-10"]' "{'accept': 1, 'pushback': 2, 'unclear': 1, 'pushback_rate': 0.667}"
field 'd["by_month"]["2026-11"]["accept"]' 3
field 'd["by_month"][""]["accept"]' 2
field 'sorted(i["words"] for i in d["items"] if i["class"] == "accept")' "[1, 2, 2, 2, 2, 9]"
field 'd["median_words"]["accept"] == 2' True
fi
for marker in "run them again" SECOND-REPLY SIDECHAIN-TURN META-TURN INJECTED-TURN CAVEAT-TURN \
              INTERRUPT-TURN CONTINUED-TURN SUMMARY-TURN ide_opened_file; do no "$marker"; done
has AGENT-TURN
has BLOCK-TYPED
has SAME-STAMP

echo "== --skip-prefix drops a message another agent sent as the user"
python3 "$PB" --roots "$P" --json --skip-prefix "[Orchestrator]" > "$OUT/c.out" 2>&1
no AGENT-TURN
has BLOCK-TYPED

echo "== --since keeps the named day and leaves out undated replies"
chmod 600 "$U"; rm "$U"
python3 "$PB" --roots "$P" --json --since 2026-11-01 > "$OUT/c.out" 2>&1
field 'd["replies"]' 5
field 'list(d["by_month"])' "['2026-11']"
field 'd["total"]["accept"]' 3

echo "== table and --list"
python3 "$PB" --roots "$P" > "$OUT/c.out" 2>&1; rc_is 0 $? "table exits 0"
has "replies to a recommending message: 11"
has "40%"
has "undated"
has "median words typed: accept 2, pushback"
python3 "$PB" --roots "$P" --list pushback --limit 1 > "$OUT/c.out" 2>&1
has BLOCK-TYPED
no SAME-STAMP
python3 "$PB" --roots "$P" --list accept > "$OUT/c.out" 2>&1
has "looks good to me"
no "existing orders table"

echo "== which messages count as recommending"
R="$TMP/phrasing"; mkdir -p "$R/-repo-app"; RF="$R/-repo-app/44444444-0000-0000-0000-000000000004.jsonl"
pair "$RF" "I'd recommend the new column." "go ahead P-ID-RECOMMEND"
pair "$RF" "$(printf '## Recommendation\n\nUse the new column.')" "go ahead P-HEADING"
pair "$RF" "My suggestion is the new column." "go ahead P-SUGGESTION"
pair "$RF" "I propose a new column." "go ahead P-PROPOSE"
pair "$RF" "Option B is the simpler one." "go ahead P-OPTION"
pair "$RF" "There are two ways to do this." "go ahead P-TWO-WAYS"
pair "$RF" "The trade-off is write speed." "go ahead P-TRADEOFF"
pair "$RF" "An alternative is a database view." "go ahead P-ALTERNATIVE"
pair "$RF" "One way to approach a migration like this is to run it at night. It ran fine." "go ahead N-ARTICLE-APPROACH"
pair "$RF" "The flag gives the option a default value." "go ahead N-ARTICLE-OPTION"
pair "$RF" "$PLAIN" "go ahead N-PLAIN"
python3 "$PB" --roots "$R" --list accept > "$OUT/c.out" 2>&1
for marker in P-ID-RECOMMEND P-HEADING P-SUGGESTION P-PROPOSE P-OPTION P-TWO-WAYS P-TRADEOFF P-ALTERNATIVE; do has "$marker"; done
for marker in N-ARTICLE-APPROACH N-ARTICLE-OPTION N-PLAIN; do no "$marker"; done

echo "== reply word lists and their near misses"
V="$TMP/vocab"; mkdir -p "$V/-repo-app"; VF="$V/-repo-app/55555555-0000-0000-0000-000000000005.jsonl"
FILLER="$(python3 -c 'print("context " * 180)')"   # 1440 characters, past both windows
pair "$VF" "$PROPOSE" "yes A-YES"
pair "$VF" "$PROPOSE" "no problem, go ahead A-NO-PROBLEM"
pair "$VF" "$PROPOSE" "never mind, go ahead A-NEVER-MIND"
pair "$VF" "$PROPOSE" "looks good. Now tell me why nothing shows up in the admin page A-WHY-NOTHING"
pair "$VF" "$PROPOSE" "looks good, that is not what it did last week A-NOT-WHAT-IT"
pair "$VF" "$PROPOSE" "no B-NO"
pair "$VF" "$PROPOSE" "I would not go with that B-NOT-GO-WITH"
pair "$VF" "$PROPOSE" "yes, but don't add the column yet B-YES-BUT"
pair "$VF" "$PROPOSE" "I don’t understand the second option B-CURLY"
pair "$VF" "$PROPOSE" "honestly I can't follow this B-CANT-FOLLOW"
pair "$VF" "$PROPOSE" "this is over-engineered B-STEM"
pair "$VF" "$PROPOSE" "what time does the job run C-QUESTION"
pair "$VF" "$PROPOSE" "not sure which job this is C-NOT-SURE"
pair "$VF" "$PROPOSE" "$FILLER go ahead C-LATE-ACCEPT"
pair "$VF" "$PROPOSE" "$FILLER why not reuse it C-LATE-PUSHBACK"
# 600 characters: past the accept window, inside the pushback window. Markers lead, so --list shows them.
MID="$(python3 -c 'print("context " * 75)')"
pair "$VF" "$PROPOSE" "B-MID-PUSHBACK $MID why not reuse it"
pair "$VF" "$PROPOSE" "C-MID-ACCEPT $MID go ahead"
pair "$VF" "$PROPOSE" "no rush, go with option B A-NO-RUSH"
python3 "$PB" --roots "$V" --list accept > "$OUT/c.out" 2>&1
for marker in A-YES A-NO-PROBLEM A-NEVER-MIND A-WHY-NOTHING A-NOT-WHAT-IT A-NO-RUSH; do has "$marker"; done
no "B-"; no "C-"
python3 "$PB" --roots "$V" --list pushback > "$OUT/c.out" 2>&1
for marker in B-NO B-NOT-GO-WITH B-YES-BUT B-CURLY B-CANT-FOLLOW B-STEM B-MID-PUSHBACK; do has "$marker"; done
no "A-"; no "C-"
python3 "$PB" --roots "$V" --json > "$OUT/c.out" 2>&1
field 'd["total"]["unclear"]' 5

echo "== clean input reports nothing"
C="$TMP/clean/-repo-app/66666666-0000-0000-0000-000000000006.jsonl"
line "$C" assistant "$PLAIN" "2026-10-05T10:00:00Z"
line "$C" user "no, that is wrong, don't do that" "2026-10-05T10:01:00Z"
python3 "$PB" --roots "$TMP/clean" --json > "$OUT/c.out" 2>&1; rc_is 1 $? "exit 1 when no reply follows a recommendation"
field 'd["replies"]' 0
field 'd["total"]["pushback_rate"]' None
python3 "$PB" --roots "$TMP/empty" > "$OUT/c.out" 2>&1; rc_is 1 $? "exit 1 on a directory with no sessions"
has "n/a"
no "median words"
python3 "$PB" --roots "$TMP/clean" --list pushback > "$OUT/c.out" 2>&1
has "no pushback replies"

echo "== terminal escapes in transcript text are not printed"
E="$TMP/escape/-repo-app"; mkdir -p "$E"
line "$E/77777777-0000-0000-0000-000000000007.jsonl" assistant "$PROPOSE" "2026-10-05T10:00:00Z"
line "$E/77777777-0000-0000-0000-000000000007.jsonl" user $'no, ESC-REPLY \e]52;c;cHduZWQ=\a' \
  $'2026\e[2J-10-05T10:01:00Z' '{"cwd": "/repo/\u001b[31mred"}'
python3 "$PB" --roots "$TMP/escape" --list pushback > "$OUT/c.out" 2>&1
has "ESC-REPLY"
if LC_ALL=C grep -q $'[\x01-\x08\x0b-\x1f\x7f]' "$OUT/c.out"; then bad "control character printed by --list"; else ok "no control character printed by --list"; fi
python3 "$PB" --roots "$TMP/escape" > "$OUT/c.out" 2>&1
if LC_ALL=C grep -q $'[\x01-\x08\x0b-\x1f\x7f]' "$OUT/c.out"; then bad "control character printed in the month table"; else ok "no control character printed in the month table"; fi

echo "== bad input"
python3 "$PB" --roots "$TMP/does-not-exist" > "$OUT/c.out" 2>&1; rc_is 2 $? "exit 2 when no session directory exists"
python3 "$PB" --roots "$P" --since yesterday > "$OUT/c.out" 2>&1; rc_is 2 $? "exit 2 on a malformed --since"
python3 "$PB" --roots "$P" --limit -1 > "$OUT/c.out" 2>&1; rc_is 2 $? "exit 2 on a negative --limit"
python3 "$PB" --roots "$P" --skip-prefix "" > "$OUT/c.out" 2>&1; rc_is 2 $? "exit 2 on an empty --skip-prefix"

echo
echo "passed: $PASS   failed: $FAIL"
[ "$FAIL" -eq 0 ]
