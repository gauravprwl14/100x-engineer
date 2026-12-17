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
