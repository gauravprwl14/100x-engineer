#!/usr/bin/env bash
# Regression suite for the Stop gate and the SessionStart context hook.
# Run: bash tests/test_hooks_stop_session.sh   Exits non-zero on any failure.
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
export HUNDREDX_KEY_FILE="$TMP/key/receipt.key"
STOP="$ROOT/hooks/stop_gate.py"
SESSION="$ROOT/hooks/session_start.py"
R="$TMP/repo"; OTHER="$TMP/elsewhere"; mkdir -p "$R/.claude" "$OTHER"
cd "$R" || exit 1
git init -q; git config user.email t@t; git config user.name t
echo 'print("ok")' > pass_test.py
echo 'x = 1' > app.py
printf '{"required_checks": {"test": "python3 pass_test.py"}}\n' > .claude/verification-policy.json
git add -A; git commit -qm init

PASS=0; FAIL=0
ok()  { PASS=$((PASS+1)); printf '  ok   %s\n' "$1"; }
bad() { FAIL=$((FAIL+1)); printf '  FAIL %s\n' "$1"; }

# stop <payload-cwd> <stop_hook_active> : decision (block|none). The hook process
# runs from $OTHER so every case also proves the payload cwd is what gets judged.
stop() {
  python3 -c 'import json,sys; print(json.dumps({"hook_event_name":"Stop","session_id":"s","transcript_path":"/dev/null","cwd":sys.argv[1],"stop_hook_active":sys.argv[2]=="true"}))' "$1" "$2" \
    | (cd "$OTHER" && python3 "$STOP") | python3 -c 'import json,sys; print(json.load(sys.stdin).get("decision") or "none")'
}
expect() { # expect <want> <label> [cwd] [active]
  local got; got="$(stop "${3:-$R}" "${4:-false}")"
  [ "$got" = "$1" ] && ok "$2" || bad "$2 (want=$1 got=$got)"
}
fresh() { (cd "$R" && python3 "$ROOT/scripts/verified.py" --name test >/dev/null 2>&1); }

echo "--- Stop gate"
expect none  "clean tree: nothing unverified, stop allowed"
echo 'x = 2' > app.py
expect block "uncommitted change with no receipt blocks"
reason="$(python3 -c 'import json; print(json.dumps({"cwd":"'"$R"'","stop_hook_active":False}))' | python3 "$STOP")"
printf '%s' "$reason" | grep -q '100x verified --name test' && ok "block reason names the command to run" \
  || bad "block reason names the command to run"
fresh
expect none  "fresh receipt: stop allowed"
echo 'x = 3' > app.py
expect block "edit after verification (stale) blocks"
expect none  "stop_hook_active: never loops"         "$R" true
echo new > notes.md; fresh
expect none  "verified including a new file: allowed"
git add -A; git commit -qm work
expect none  "after committing verified work: allowed"
[ -z "$(git status --porcelain --untracked-files=all)" ] && [ -f .git/100x/verification-receipt.json ] \
  && ok "receipt is in the git directory, worktree clean" || bad "receipt is in the git directory, worktree clean"
W="$TMP/linked"; git worktree add -q -b linked "$W" >/dev/null 2>&1
echo 'x = 9' > "$W/app.py"
expect block "linked worktree: unverified edit blocks" "$W"
(cd "$W" && python3 "$ROOT/scripts/verified.py" --name test >/dev/null 2>&1)
expect none  "linked worktree: verified in its own git dir, allowed" "$W"
[ -f "$(cd "$W" && git rev-parse --absolute-git-dir)/100x/verification-receipt.json" ] \
  && ok "linked worktree: receipt under .git/worktrees/<name>/" || bad "linked worktree receipt location"
echo legacy > .claude/verification-receipt.json
expect block "a legacy .claude receipt is content, not a receipt"
rm .claude/verification-receipt.json
echo 'import sys; sys.exit(1)' > pass_test.py
fresh
expect block "failing check (exit_code != 0) blocks stop"
fail_reason="$(python3 -c 'import json; print(json.dumps({"cwd":"'"$R"'","stop_hook_active":False}))' | python3 "$STOP")"
printf '%s' "$fail_reason" | grep -q 'FAILED' && ok "failing check reason surfaces FAILED" \
  || bad "failing check reason surfaces FAILED"
echo 'print("ok")' > pass_test.py
fresh
expect none  "passing check after fix allows stop"
printf '{"required_checks": {"test": "python3 pass_test.py"}, "max_age_minutes": 0.01}\n' > .claude/verification-policy.json
git commit -qam "policy: short max_age"
echo 'x = 5' > app.py
fresh
sleep 1
expect block "expired check (older than max_age_minutes) blocks stop"
exp_reason="$(python3 -c 'import json; print(json.dumps({"cwd":"'"$R"'","stop_hook_active":False}))' | python3 "$STOP")"
printf '%s' "$exp_reason" | grep -q 'older than' && ok "expired check reason surfaces age problem" \
  || bad "expired check reason surfaces age problem"
printf '{"mode": "off"}\n' > .claude/verification-policy.json; git commit -qam off
echo 'x = 4' > app.py
expect none  "mode off: never blocks"
mkdir -p "$OTHER/r2"; (cd "$OTHER/r2" && git init -q && echo a > a)
expect none  "no policy: never blocks"               "$OTHER/r2"
expect none  "not a git repository: never blocks"    "$OTHER"
printf 'garbage' | python3 "$STOP" > "$TMP/out" 2>&1; rc=$?
[ "$rc" -eq 0 ] && grep -q '^{}$' "$TMP/out" && ok "malformed input fails open" || bad "malformed input fails open"

echo "--- SessionStart"
out="$(printf '{"hook_event_name":"SessionStart","source":"startup","cwd":"%s"}' "$R" \
       | CLAUDE_PLUGIN_ROOT=/opt/plugin python3 "$SESSION")"
printf '%s' "$out" | python3 -c '
import json, sys
d = json.load(sys.stdin)
h = d["hookSpecificOutput"]
assert h["hookEventName"] == "SessionStart", h
ctx = h["additionalContext"]
assert 0 < len(ctx.splitlines()) <= 10, len(ctx.splitlines())
for need in ("/100x:100x", "100x list", "/opt/plugin/docs/OPERATING-MODEL.md", "/opt/plugin/docs/WRITING.md", "OPERATING-MODEL §9", "INDEX.md",
             "first sentence is the answer", "the main alternative you rejected"):
    assert need in ctx, need
' && ok "SessionStart emits valid, short additionalContext" || bad "SessionStart JSON shape"
ctx() { printf '{"hook_event_name":"SessionStart","source":"startup","cwd":"%s"}' "$1" \
  | python3 "$SESSION" | python3 -c 'import json,sys; print(json.load(sys.stdin)["hookSpecificOutput"]["additionalContext"])'; }
ctx "$R" | grep -q "no verification policy" && bad "repo with a policy: no warn-only line" \
  || ok "repo with a policy: no warn-only line"
mkdir -p "$OTHER/nopolicy/sub"; (cd "$OTHER/nopolicy" && git init -q)
[ "$(ctx "$OTHER/nopolicy/sub" | grep -c "no verification policy here")" = 1 ] \
  && ok "repo without a policy: one warn-only line" || bad "repo without a policy: one warn-only line"
ctx "$OTHER" | grep -q "no verification policy" && bad "not a repo: no warn-only line" \
  || ok "not a repo: no warn-only line"
ctx "$R" | grep -q "replies and comments stay short.*Pages and explanations" \
  && grep -q "^## Pages and explanations" "$ROOT/docs/WRITING.md" \
  && ok "SessionStart points at the reader-first section" \
  || bad "SessionStart points at the reader-first section"

printf 'garbage' | python3 "$SESSION" >/dev/null 2>&1 && ok "SessionStart tolerates any stdin" \
  || bad "SessionStart tolerates any stdin"

echo "--- registration"
python3 - "$ROOT/hooks/hooks.json" <<'PY' && ok "Stop and SessionStart registered via CLAUDE_PLUGIN_ROOT" || bad "hook registration"
import json, sys
h = json.load(open(sys.argv[1]))["hooks"]
cmds = {ev: [x["command"] for g in h[ev] for x in g["hooks"]] for ev in ("Stop", "SessionStart")}
assert any("${CLAUDE_PLUGIN_ROOT}/hooks/stop_gate.py" in c for c in cmds["Stop"]), cmds
assert any("${CLAUDE_PLUGIN_ROOT}/hooks/session_start.py" in c for c in cmds["SessionStart"]), cmds
PY
python3 - "$ROOT/hooks/hooks.json" <<'PY' && ok "PreToolUse routes on bare substrings (no space required after git/gh)" || bad "PreToolUse routing patterns"
import json, sys
h = json.load(open(sys.argv[1]))["hooks"]["PreToolUse"]
pats = {x.get("if") for g in h for x in g["hooks"]
        if "${CLAUDE_PLUGIN_ROOT}/hooks/require_verification.py" in x["command"]}
# `$(echo git) commit` has no "git " with a trailing space; a pattern that needs one
# never runs the script, so the parser never gets to decide.
for need in ("Bash(*git*)", "Bash(*gh*)", "Bash(*commit*)", "Bash(*push*)", "Bash(*publish*)"):
    assert need in pats, (need, pats)
assert not any(p and " " in p for p in pats), pats
PY

echo
echo "hooks-stop-session: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]
