#!/usr/bin/env bash
# Regression suite for the PreToolUse artifact hook (hooks/artifact_gate.py): adds
# context on a page with defects, stays silent otherwise, never blocks, fails open.
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
HOOK="$ROOT/hooks/artifact_gate.py"
PASS=0; FAIL=0
ok()  { PASS=$((PASS+1)); printf '  ok   %s\n' "$1"; }
bad() { FAIL=$((FAIL+1)); printf '  FAIL %s\n' "$1"; }

GOOD='<title>T</title><h1>Refunds</h1><p>Refunds are late because one queue has one worker.</p>'
BAD='<h2>Heading</h2><p>A line of text</p>'
printf '%s' "$GOOD" > "$TMP/good.html"; printf '%s' "$BAD" > "$TMP/bad.html"
printf '%s' "$BAD" > "$TMP/notes.txt"

# ctx <tool> <tool_input json> : the additionalContext, "" for {}; asserts no decision, exit 0
ctx() {
  python3 -c 'import json,sys; print(json.dumps({"hook_event_name":"PreToolUse","tool_name":sys.argv[1],"tool_input":json.loads(sys.argv[2]),"cwd":sys.argv[3]}))' \
    "mcp__claude-artifacts__$1" "$2" "$TMP" | python3 "$HOOK" > "$TMP/o" || { echo "NONZERO EXIT"; return; }
  python3 -c '
import json, sys
d = json.load(open(sys.argv[1]))
if d:
    assert set(d) == {"hookSpecificOutput"}, d
    h = d["hookSpecificOutput"]
    assert set(h) == {"hookEventName", "additionalContext"}, h
    assert h["hookEventName"] == "PreToolUse"
    print(h["additionalContext"])' "$TMP/o" || echo "BAD SHAPE"
}
j() { python3 -c 'import json,sys; print(json.dumps(sys.argv[1]))' "$1"; }
warns()  { local got; got="$(ctx "$2" "$3")"; printf '%s' "$got" | grep -q -- "$4" && ok "$1" || bad "$1 (got: $got)"; }
silent() { local got; got="$(ctx "$2" "$3")"; [ -z "$got" ] && ok "$1" || bad "$1 (got: $got)"; }

warns  "publish_version: defects add context" publish_version "{\"content\": $(j "$BAD")}" "template-text"
silent "publish_version: clean page is silent" publish_version "{\"content\": $(j "$GOOD")}"
silent "publish_version: title given as a parameter" publish_version "{\"title\":\"T\",\"content\": $(j "${GOOD#<title>T</title>}")}"
silent "publish_version: a republish keeps the live title" publish_version "{\"slug\":\"s\",\"content\": $(j "${GOOD#<title>T</title>}")}"
warns  "publish_files: reads the html path" publish_files "{\"files\":[{\"as\":\"index.html\",\"path\":\"$TMP/bad.html\"}]}" "bad.html"
warns  "publish_files: relative path uses cwd" publish_files '{"files":[{"as":"index.html","path":"bad.html"}]}' "template-text"
silent "publish_files: clean file is silent" publish_files "{\"files\":[{\"as\":\"index.html\",\"path\":\"$TMP/good.html\"}]}"
silent "publish_files: non-html is not read" publish_files "{\"files\":[{\"as\":\"a.txt\",\"path\":\"$TMP/notes.txt\"}]}"
silent "publish_files: missing file" publish_files "{\"files\":[{\"as\":\"index.html\",\"path\":\"$TMP/none.html\"}]}"
warns  "edit_version: template text in new_text" edit_version '{"edits":[{"old_text":"x","new_text":"<h2>Heading</h2>"}]}' "template-text"
silent "edit_version: fragment is not asked for h1 or title" edit_version '{"edits":[{"old_text":"x","new_text":"<p>Done.</p>"}]}'
warns  "context says it did not block" publish_version "{\"content\": $(j "$BAD")}" "not blocked"

for input in 'garbage' '' '[]' '{"tool_name":"mcp__a__publish_files","tool_input":{"files":[1,{"path":7}]}}' \
             '{"tool_name":"mcp__a__publish_version","tool_input":null}' '{"tool_name":"Bash","tool_input":{"content":"<h2>Heading</h2>"}}'; do
  out="$(printf '%s' "$input" | python3 "$HOOK" 2>&1)"; rc=$?
  [ "$rc" -eq 0 ] && [ "$out" = "{}" ] && ok "bad or unrelated input -> {} exit 0 ($input)" || bad "$input -> rc=$rc out=$out"
done

python3 - "$ROOT/hooks/hooks.json" <<'PY' && ok "registered: matcher covers the three tools only" || bad "hook registration"
import json, re, sys
groups = json.load(open(sys.argv[1]))["hooks"]["PreToolUse"]
g = [g for g in groups for x in g["hooks"] if "${CLAUDE_PLUGIN_ROOT}/hooks/artifact_gate.py" in x["command"]]
assert len(g) == 1, g
rx = re.compile(g[0]["matcher"])
for t in ("publish_version", "publish_files", "edit_version"):
    assert rx.search("mcp__claude-artifacts__" + t), t
    assert rx.search("mcp__plugin_x_y__" + t), t
for t in ("Bash", "Edit", "mcp__claude-artifacts__read_artifact", "mcp__a__publish_version_notes"):
    assert not rx.search(t), t
PY

echo
echo "hooks-artifact-gate: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]
