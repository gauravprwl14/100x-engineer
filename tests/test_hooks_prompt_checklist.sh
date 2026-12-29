#!/usr/bin/env bash
# Regression suite for the multi-request prompt hook (hooks/prompt_checklist.py).
# Run: bash tests/test_hooks_prompt_checklist.sh   Exits non-zero on any failure.
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
HOOK="$ROOT/hooks/prompt_checklist.py"
unset HUNDREDX_PROMPT_CHECKLIST

PASS=0; FAIL=0
ok()  { PASS=$((PASS+1)); printf '  ok   %s\n' "$1"; }
bad() { FAIL=$((FAIL+1)); printf '  FAIL %s\n' "$1"; }

# send <prompt> : the hook's stdout for a UserPromptSubmit payload
send() { python3 -c 'import json,sys; print(json.dumps({"hook_event_name":"UserPromptSubmit","prompt":sys.argv[1]}))' "$1" | python3 "$HOOK"; }
# adds <yes|no> <label> <prompt>
adds() { local out; out="$(send "$3")"; case "$out" in *additionalContext*) [ "$1" = yes ] && ok "$2" || bad "$2 (added context)";; *) [ "$1" = no ] && ok "$2" || bad "$2 (nothing added)";; esac; }

MULTI='go ahead and push and raise the PR.
Also the hover icon is still an arrow on the people list, can you fix it in the respective PR?
why are we limiting the people page to only 60 users? it should be infinite scroll like other places.
I don'"'"'t understand what the follow-up on the sort label means, explain it with an example.
what are the other things which are pending, and is everything pushed to the branch for review?'
ONE='I want you to update the PR description of every open PR in this feature, because the current bodies do not give the exact picture of what each PR does and how. Take the recently closed PRs for tagging, comments and reactions as the pattern, keep their headings and the issue links, and write each body the same way so a reviewer can follow the stack in order without opening the code first, and so the stack order is obvious from the bodies alone.'

echo "--- adds the checklist note"
adds yes "long prompt with five requests -> note" "$MULTI"
out="$(send "$MULTI")"
python3 -c 'import json,sys; o=json.loads(sys.argv[1])["hookSpecificOutput"]; assert o["hookEventName"]=="UserPromptSubmit"; assert "numbered" in o["additionalContext"] and "about 5" in o["additionalContext"], o' "$out" \
  && ok "note is UserPromptSubmit additionalContext and counts the requests" || bad "output shape: $out"

echo "--- stays quiet"
adds no "short question -> nothing" "what is the status ??"
[ "$(python3 -c 'import sys; print(len(sys.argv[1]) >= 400)' "$ONE")" = True ] && ok "single-request sample is long enough to test the ask count" || bad "single-request sample under 400 chars"
adds no "long single request -> nothing" "$ONE"
adds no "slash command -> nothing" "/100x:pr-review https://example.com/pull/1 ? $MULTI"
FENCED="$(printf 'Look at this log, nothing else needed here.\n```\n%s\n```' "$MULTI")"
adds no "requests inside a code fence are not counted" "$FENCED"
PASTED="$(printf 'Please review the pasted thread below for context only.\n<pasted_content id="a">\n%s\n</pasted_content id="a">' "$MULTI")"
adds no "requests inside a pasted block are not counted" "$PASTED"
out="$(HUNDREDX_PROMPT_CHECKLIST=off send "$MULTI")"; [ -z "$out" ] && ok "HUNDREDX_PROMPT_CHECKLIST=off" || bad "off switch"
NPMLOG='why does the build fail after the upgrade?
npm WARN deprecated inflight@1.0.6: This module is not supported, and leaks memory.
npm WARN deprecated glob@7.2.3: Glob versions prior to v9 are no longer supported

added 1423 packages, and audited 1424 packages in 34s

213 packages are looking for funding
  run `npm fund` for details

8 vulnerabilities (2 moderate, 6 high)

To address all issues (including breaking changes), run:
  npm audit fix --force

Run `npm audit` for details.'
adds no "one question plus an unfenced npm log -> nothing" "$NPMLOG"
TRACE='TypeError: Cannot read properties of undefined (reading '"'"'id'"'"')
    at Object.load (/app/src/load.js:12:5)
    at process.processTicksAndRejections (node:internal/process/task_queues:95:5)
2026-12-18T10:00:01Z is the cache warm: no
[ERROR] Is the queue up? no, retrying in 5s
Traceback (most recent call last):
  File "/app/run.py", line 3, in <module>'
out="$(send "$MULTI
$NPMLOG
$TRACE")"
python3 -c 'import json,sys; c=json.loads(sys.argv[1])["hookSpecificOutput"]["additionalContext"]; assert "about 6" in c, c' "$out" \
  && ok "five requests plus a question and pasted logs -> counted 6, log lines add none" || bad "log lines counted: $out"

echo "--- short follow-ups: an also-cue introduces a further ask (under 400 chars)"
adds yes "approval, then 'also share the query' -> note" "Yes go ahead. Also share the query."
adds yes "approval joined by ', and also' in one sentence -> note" "yes go ahead, and also share the query"
adds yes "approval, then a re-ask ('also I asked for the mock, is it done') -> note" "Looks good, push it. Also I asked for the mock, is it done?"
adds yes "question, then 'also' question -> note" "Can you fix the header? Also is the footer ok?"
for cue in "And also" "Plus" "One more thing:" "Additionally," "As well as asking,"; do
  adds yes "cue '$cue' introducing a request -> note" "Fix the header. $cue share the query."
done
adds no "statement that starts with 'yes', then also-ask -> one ask, no note" "Yes, that's the bug. Also, fix the typo."
adds no "statement that starts with 'sure', then also-ask -> one ask, no note" "Sure the header looks fine now. Also check the footer."
python3 - "$HOOK" <<'PY' && ok "a long run of spaces is handled in well under a second" || bad "a long run of spaces is slow"
import importlib.util, sys, time
spec = importlib.util.spec_from_file_location("pc", sys.argv[1]); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
t = time.time(); m.asks("fix the header" + " " * 19000 + "x"); sys.exit(0 if time.time() - t < 0.5 else 1)
PY
python3 - "$HOOK" <<'PY' && ok "12KB unclosed '<a ' (and '<a>', '<aaa...') completes in <50ms" || bad "tag stripping is slow"
import importlib.util, sys, time
spec = importlib.util.spec_from_file_location("pc", sys.argv[1]); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
for payload in ("<a " * 4000, "<a>" * 4000, "<" + "a" * 12000):
    t = time.perf_counter()
    m.asks(payload)
    assert (time.perf_counter() - t) * 1000 < 50, f"too slow on {payload[:6]!r}"
assert m._strip_tags('before <system-reminder id="1">Also share the query?</system-reminder> after') == "before  after"
PY
THREE="Fix the header. Also share the query. And also run the tests."
adds yes "three asks, the later two led by also -> note" "$THREE"
out="$(send "$THREE")"
python3 -c 'import json,sys; c=json.loads(sys.argv[1])["hookSpecificOutput"]["additionalContext"]; assert "about 3" in c and "numbered" in c, c' "$out" \
  && ok "follow-up note counts the asks and keeps the checklist wording" || bad "follow-up note: $out"
[ "$(python3 -c 'import sys; print(len(sys.argv[1]) < 400)' "$THREE")" = True ] && ok "follow-up samples are under MIN_CHARS" || bad "follow-up sample is not short"
adds yes "follow-up just under the MAX_CHARS paste limit still gets the note" "$(python3 -c 'print("Fix the header. Also share the query.\n" + "x" * 19900)')"

echo "--- short follow-ups: no also-ask, no note"
adds no "one ask, 'also' as an adverb mid-sentence" "I also think the header is blue, can you fix it?"
adds no "one ask, 'also known as'" "Can you fix the masthead, also known as the header?"
adds no "one ask, then an also-statement" "Can you fix the header? Also the footer looks fine now."
adds no "one ask led by also" "Also the header is blue, can you fix it?"
adds no "bare approval" "yes go ahead"
adds no "two plain asks, no also-cue" "Fix the header. Share the query."
adds no "approval, then an ask with no also-cue" "Yes go ahead. Can you share the query?"
adds no "approval, then an also-statement" "Yes. Also the header is blue."
adds no "also-ask with no other ask" "Also share the query."
adds no "slash command with an also-ask" "/100x:recheck yes go ahead. Also share the query."
adds no "also-ask inside a quoted line" "$(printf 'Fix the header.\n> Also share the query.')"
adds no "also-ask inside a code fence" "$(printf 'Fix the header.\n```\nAlso share the query.\n```')"
adds no "also-ask inside a pasted block" "$(printf 'Fix the header.\n<pasted_content id="a">\nAlso share the query.\n</pasted_content id="a">')"
adds no "also-ask after a paste over MAX_CHARS" "$(python3 -c 'print("Fix the header. Also share the query.\n" + "x" * 20100)')"
adds no "non-English follow-up" "はい、進めてください。また、クエリも共有してください。"
out="$(HUNDREDX_PROMPT_CHECKLIST=off send "Yes go ahead. Also share the query.")"; [ -z "$out" ] && ok "HUNDREDX_PROMPT_CHECKLIST=off silences a follow-up" || bad "off switch on a follow-up"

echo "--- stays fast on a large paste (hooks.json timeout is 5 s)"
BIG="$(python3 -c 'print("can you fix the types below? also add a test.\n" + "  const items: Array<string> = await load(id) as Promise<void>; // fix this\n" * 2700)')"
start=$(python3 -c 'import time; print(time.time())')
out="$(send "$BIG")"
secs=$(python3 -c "import time; print(round(time.time() - $start, 2))")
[ -z "$out" ] && python3 -c "import sys; sys.exit(0 if $secs < 1 else 1)" \
  && ok "~200 KB unfenced paste -> nothing, in ${secs}s (< 1 s)" || bad "200 KB paste: ${secs}s, out: ${out:0:80}"
FENCEDBIG="$(printf '%s\n```\n%s\n```' "$MULTI" "$BIG")"
adds yes "requests above a ~200 KB fenced paste still get the note" "$FENCEDBIG"

echo "--- fails open"
out="$(echo 'not json' | python3 "$HOOK")"; rc=$?
[ -z "$out" ] && [ "$rc" = 0 ] && ok "malformed input -> nothing, exit 0" || bad "malformed (rc $rc, out $out)"
out="$(echo '{"prompt": 12}' | python3 "$HOOK")"; [ -z "$out" ] && ok "non-text prompt -> nothing" || bad "non-text prompt"

echo "--- registration"
python3 - "$ROOT/hooks/hooks.json" <<'PY' && ok "UserPromptSubmit registers prompt_checklist.py via CLAUDE_PLUGIN_ROOT" || bad "hook registration"
import json, sys
h = json.load(open(sys.argv[1]))["hooks"]
cmds = [x["command"] for g in h["UserPromptSubmit"] for x in g["hooks"]]
assert any("${CLAUDE_PLUGIN_ROOT}/hooks/prompt_checklist.py" in c for c in cmds), cmds
PY

echo
echo "prompt_checklist: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]
