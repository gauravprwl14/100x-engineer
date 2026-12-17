#!/usr/bin/env bash
# Regression suite for the closing-report Stop hook (hooks/closing_report.py).
# Run: bash tests/test_hooks_closing_report.sh   Exits non-zero on any failure.
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
HOOK="$ROOT/hooks/closing_report.py"
export HOME="$TMP/home"; mkdir -p "$HOME"
unset HUNDREDX_CLOSING_REPORT
export CLAUDE_PLUGIN_ROOT="$ROOT"

PASS=0; FAIL=0
ok()  { PASS=$((PASS+1)); printf '  ok   %s\n' "$1"; }
bad() { FAIL=$((FAIL+1)); printf '  FAIL %s\n' "$1"; }

LONG="$(python3 -c 'print("The tagging change is merged into the stack and checked. " * 20)')"
FULL="$(printf '**Done**: PR #12 raised.\n**Decided for you**: kept the 1 h cache.\n**Needs you**: none\n**Next**: QA on staging.\n%s' "$LONG")"

# fixture <name> <spec> : a transcript; spec steps are ["user", text] | ["text", text] |
# ["tool", name] (assistant tool_use + its tool_result) | ["side", name] (a subagent's call).
fixture() {
  python3 - "$TMP/$1.jsonl" "$2" <<'PY'
import json, sys
out, steps = sys.argv[1], json.loads(sys.argv[2])
rows = []
for n, s in enumerate(steps):
    if s[0] == "user":
        rows.append({"type": "user", "isSidechain": False, "message": {"role": "user", "content": s[1]}})
    elif s[0] == "text":
        rows.append({"type": "assistant", "isSidechain": False,
                     "message": {"role": "assistant", "content": [{"type": "text", "text": s[1]}]}})
    elif s[0] in ("tool", "side"):
        side = s[0] == "side"
        rows.append({"type": "assistant", "isSidechain": side, "message": {"role": "assistant",
                     "content": [{"type": "tool_use", "id": f"t{n}", "name": s[1], "input": {}}]}})
        rows.append({"type": "user", "isSidechain": side, "message": {"role": "user", "content": [
                     {"type": "tool_result", "tool_use_id": f"t{n}", "content": "ok"}]}})
with open(out, "w") as f:
    f.write("\n".join(json.dumps(r) for r in rows) + "\n")
PY
}
# decision <fixture> [active] [last_assistant_message]
decision() {
  python3 -c 'import json,sys; d={"hook_event_name":"Stop","transcript_path":sys.argv[1],"stop_hook_active":sys.argv[2]=="true"}
if len(sys.argv) > 3: d["last_assistant_message"] = sys.argv[3]
print(json.dumps(d))' "$TMP/$1.jsonl" "${2:-false}" "${@:3}" | python3 "$HOOK" \
  | python3 -c 'import json,sys; print(json.load(sys.stdin).get("decision") or "none")'
}
expect() { local got; got="$(decision "${@:3}")"; [ "$got" = "$1" ] && ok "$2" || bad "$2 (got $got)"; }
j() { python3 -c 'import json,sys; print(json.dumps(sys.argv[1:]))' "$@"; }

echo "--- blocks a long answer without the four parts, after delegating"
fixture agent "[$(j user 'build it'),$(j tool Agent),$(j text "$LONG")]"
expect block "Agent call + long shorthand answer -> block" agent
fixture t3 "[$(j user 'build it'),$(j tool mcp__t3-code__delegate_task),$(j text "$LONG")]"
expect block "a *delegate_task tool counts as delegation" t3
fixture woken "[$(j user '<task-notification><status>completed</status></task-notification>'),$(j text "$LONG")]"
expect block "a turn woken by a task notification counts" woken
reason="$(python3 -c 'import json,sys; print(json.dumps({"transcript_path":sys.argv[1]}))' "$TMP/agent.jsonl" | python3 "$HOOK")"
python3 -c 'import json,sys; r=json.loads(sys.argv[1])["reason"]; assert "Needs you" in r and "Decided for you" in r and "missing:" in r, r' "$reason" \
  && ok "reason carries the WRITING.md template and names the missing parts" || bad "reason text"

echo "--- lets the stop through"
fixture done "[$(j user 'build it'),$(j tool Agent),$(j text "$FULL")]"
expect none "all four parts present -> no block" done
fixture short "[$(j user 'build it'),$(j tool Agent),$(j text 'Three agents started; I will report when they finish.')]"
expect none "short answer -> no block" short
fixture solo "[$(j user 'explain it'),$(j tool Bash),$(j text "$LONG")]"
expect none "no delegation -> no block" solo
fixture side "[$(j user 'explain it'),$(j side Agent),$(j text "$LONG")]"
expect none "a subagent's own Agent call is not this turn's delegation" side
fixture before "[$(j user 'build it'),$(j text "$LONG"),$(j tool Agent),$(j text 'Started.')]"
expect none "text before the last tool call is not the final answer" before
fixture prev "[$(j user 'build it'),$(j tool Agent),$(j text 'ok'),$(j user 'thanks, explain X'),$(j text "$LONG")]"
expect none "an earlier turn's delegation does not count" prev
expect none "stop_hook_active -> never blocks twice" agent true
expect none "last_assistant_message with the parts wins over a lagging transcript" agent false "$FULL"
got="$(HUNDREDX_CLOSING_REPORT=off decision agent)"; [ "$got" = none ] && ok "HUNDREDX_CLOSING_REPORT=off" || bad "off switch (got $got)"

echo "--- fails open"
mkdir -p "$TMP/plug/hooks"; cp "$HOOK" "$ROOT/hooks/recheck_gate.py" "$TMP/plug/hooks/"
got="$(python3 -c 'import json,sys; print(json.dumps({"transcript_path":sys.argv[1]}))' "$TMP/agent.jsonl" \
  | CLAUDE_PLUGIN_ROOT="$TMP/plug" python3 "$TMP/plug/hooks/closing_report.py")"
[ "$got" = "{}" ] && ok "no template file -> no block" || bad "missing template (got $got)"
got="$(echo 'not json' | python3 "$HOOK")"; [ "$got" = "{}" ] && ok "malformed input -> {}" || bad "malformed (got $got)"
got="$(echo '{"transcript_path":"/no/such/file"}' | python3 "$HOOK")"; [ "$got" = "{}" ] && ok "missing transcript -> {}" || bad "missing transcript (got $got)"

echo "--- registration"
python3 - "$ROOT/hooks/hooks.json" <<'PY' && ok "Stop registers closing_report.py via CLAUDE_PLUGIN_ROOT" || bad "hook registration"
import json, sys
h = json.load(open(sys.argv[1]))["hooks"]
cmds = [x["command"] for g in h["Stop"] for x in g["hooks"]]
assert any("${CLAUDE_PLUGIN_ROOT}/hooks/closing_report.py" in c for c in cmds), cmds
PY

echo
echo "closing_report: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]
