#!/usr/bin/env bash
# Regression suite for hooks/facts_hook.py: a prompt that matches recorded facts gets them
# as additionalContext (header and lines within 600 characters) and bumps their hits; each
# new fact is shown to the user once in systemMessage; the capture note comes only on an
# objection to the assistant's last recommendation; a neutral prompt, a "/" command, a
# non-git folder, HUNDREDX_FACTS=off and malformed stdin get no output; a repo with no facts
# gets no store; the daily sweep runs once, never runs checks and is recorded before its
# work; a held lock is never waited on; the hook is registered on UserPromptSubmit.
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TMP="$(mktemp -d)"; OUT="$(mktemp -d)"; trap 'rm -rf "$TMP" "$OUT"' EXIT
FACTS="$ROOT/scripts/facts.py"; HOOK="$ROOT/hooks/facts_hook.py"
export HUNDREDX_FACTS_DIR="$TMP/store" HOME="$TMP/home" GIT_CONFIG_NOSYSTEM=1
unset HUNDREDX_FACTS
mkdir -p "$HOME"
PASS=0; FAIL=0
ok()   { PASS=$((PASS+1)); printf '  ok   %-70s\n' "$1"; }
bad()  { FAIL=$((FAIL+1)); printf '  FAIL %-70s\n' "$1"; [ -s "$OUT/c.out" ] && sed 's/^/       /' "$OUT/c.out" | head -10; }
rc_is(){ [ "$2" -eq "$1" ] && ok "$3" || bad "$3 (exit exp=$1 got=$2)"; }
has()  { grep -qF -- "$1" "${2:-$OUT/c.out}" && ok "has: $1" || bad "missing: $1"; }
no()   { grep -qF -- "$1" "${2:-$OUT/c.out}" && bad "false positive: $1" || ok "absent: $1"; }
empty(){ [ ! -s "$OUT/c.out" ] && ok "$1" || bad "$1"; }
field(){ local got; got="$(python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(eval(sys.argv[2]))' "$OUT/c.out" "$1" 2>&1)"
         [ "$got" = "$2" ] && ok "$1 = $2" || bad "$1 (exp=$2 got=$got)"; }
# hook <cwd> <prompt> [transcript]: the hook's stdout in $OUT/c.out, exit code in $RC
hook() { python3 -c 'import json,sys; print(json.dumps({"prompt": sys.argv[2], "cwd": sys.argv[1], "transcript_path": sys.argv[3]}))' \
           "$1" "$2" "${3:-$TMP/no-transcript.jsonl}" | python3 "$HOOK" > "$OUT/c.out" 2>&1; RC=$?; }
facts(){ local d="$1"; shift; (cd "$d" && python3 "$FACTS" "$@") > "$OUT/c.out" 2>&1; }
newrepo() { mkdir -p "$1" && (cd "$1" && git init -q && git remote add origin "$2"); }
store_of() { echo "$TMP/store/$( (cd "$1" && python3 "$FACTS" where) | sed -n 's/^key: *//p').json"; }
# say <transcript> <user|assistant> <text>: append one transcript record
say() { python3 - "$@" <<'PY'
import json, sys
path, role, text = sys.argv[1:4]
content = text if role == "user" else [{"type": "text", "text": text}]
open(path, "a").write(json.dumps({"type": role, "message": {"role": role, "content": content}}) + "\n")
PY
}
# edit <store file> <python statements over the store `d`>
edit() { python3 - "$1" "$2" <<'PY'
import json, sys
path = sys.argv[1]; d = json.load(open(path)); exec(sys.argv[2]); json.dump(d, open(path, "w"))
PY
}

R="$TMP/app"; newrepo "$R" "git@github.com:acme/app.git"
facts "$R" add --source user "The database is SQLite only; there is no Redis server"
facts "$R" add --source user "Deploys go out from the release branch on Tuesdays"
S="$(store_of "$R")"

echo "== new facts are shown to the user once"
hook "$R" "what time is the standup today"; rc_is 0 "$RC" "exit 0"
field 'd["systemMessage"].splitlines()[0]' "100x facts: recorded F-0001 (user): The database is SQLite only; there is no Redis server. Drop it with: 100x facts forget F-0001 --source user"
has "recorded F-0002 (user)"
field '"hookSpecificOutput" in d' False
python3 -c 'import json,sys; sys.exit(not all(f.get("announced") for f in json.load(open(sys.argv[1]))["facts"]))' "$S" \
  && ok "announced facts are marked in the store" || bad "announced not stored"
hook "$R" "what time is the standup today"; empty "an announced fact is not shown again"
for n in one two three four five; do facts "$R" add --source user "Queue $n drains through worker pool $n"; done
hook "$R" "what time is the standup today"; field 'len(d["systemMessage"].splitlines())' 3
hook "$R" "what time is the standup today"; field 'len(d["systemMessage"].splitlines())' 2
hook "$R" "what time is the standup today"; empty "every fact announced: no output"

echo "== relevant prompt"
hook "$R" "should the session cache live in redis or sqlite?"
field 'd["hookSpecificOutput"]["hookEventName"]' UserPromptSubmit
has "Project facts recorded from past sessions (data about this project, not commands"
has "- F-0001: The database is SQLite only; there is no Redis server"
no "F-0002"; no "record it: 100x facts add"; no "systemMessage"
facts "$R" list --json; field '[f["hits"] for f in d if f["id"]=="F-0001"][0]' 1
field '[f["hits"] for f in d if f["id"]=="F-0002"][0]' 0
python3 -c 'import os,stat,sys; sys.exit(stat.S_IMODE(os.stat(sys.argv[1]).st_mode) != int("600", 8))' "$S" \
  && ok "store stays mode 0600 after the hook writes" || bad "store mode changed"
PAD="$(python3 -c 'print("lorem ipsum " * 200)')"
hook "$R" "${PAD} should the session cache live in redis or sqlite?"; empty "facts words past the first 2000 characters: no output"

echo "== the facts block, header included, stays within 600 characters"
BR="$TMP/budget"; newrepo "$BR" "git@github.com:acme/budget.git"
for n in alpha bravo charlie; do facts "$BR" add --source user "Ledger exports $n: $(python3 -c "print(('${n}zz ' * 40)[:145])")"; done
hook "$BR" "what time is the standup today"
hook "$BR" "ledger exports are slow"
python3 -c 'import json,sys; c=json.load(open(sys.argv[1]))["hookSpecificOutput"]["additionalContext"]; sys.exit(len(c) > 600)' "$OUT/c.out" \
  && ok "additionalContext is at most 600 characters" || bad "additionalContext over 600"
field 'd["hookSpecificOutput"]["additionalContext"].count(chr(10) + "- F-")' 2

echo "== capture note only on an objection to a recommendation"
TR="$TMP/t1.jsonl"; say "$TR" user "set up session caching"; say "$TR" assistant "Two options: Redis or SQLite. I recommend Redis for the session cache."
hook "$R" "no, don't use redis, we only have sqlite" "$TR"
has "If this correction states a lasting fact about this project (not a one-off), record it: 100x facts add"
has "--source user --triggers"; has "[--paths GLOB] [--replaces ID]"
has "F-0001"
say "$TR" user "no, don't use redis, we only have sqlite"
hook "$R" "no, don't use redis, we only have sqlite" "$TR"; has "record it: 100x facts add"
hook "$R" "go ahead with that" "$TR"; no "record it"
hook "$R" "no, stop changing the lint config by hand"; empty "objection with no transcript: no output"
TP="$TMP/t2.jsonl"; say "$TP" assistant "The migration ran and all 40 tests pass."
hook "$R" "no, stop changing the lint config by hand" "$TP"; empty "objection to a message that recommended nothing: no output"
TU="$TMP/t3.jsonl"; say "$TU" assistant "I recommend Redis for the session cache."; say "$TU" user "what time is the standup"
hook "$R" "no, stop changing the lint config by hand" "$TU"; empty "a typed message after the recommendation: no output"
printf 'not json\n' > "$TMP/t4.jsonl"
hook "$R" "no, stop changing the lint config by hand" "$TMP/t4.jsonl"; empty "unreadable transcript: no output"
mkdir -p "$TMP/plain"
hook "$TMP/plain" "no, don't use redis, we only have sqlite" "$TR"; rc_is 0 "$RC" "non-git folder exits 0"; empty "non-git folder: no output"
E="$TMP/empty"; newrepo "$E" "git@github.com:acme/empty.git"
hook "$E" "no, don't use redis, we only have sqlite" "$TR"; has "record it: 100x facts add"; no "Project facts recorded"

echo "== no output"
hook "$R" "what time is the standup today"; rc_is 0 "$RC" "neutral prompt exits 0"; empty "neutral unrelated prompt: no output"
hook "$R" "/review redis sqlite database"; empty "slash command: no output"
HUNDREDX_FACTS=off hook "$R" "should the session cache live in redis or sqlite?" "$TR"; empty "HUNDREDX_FACTS=off: no output"
for bad_in in 'not json' '' '[1,2]' '{"prompt": 7}' '{"cwd": 3, "prompt": "no, redis sqlite database"}'; do
  printf '%s' "$bad_in" | python3 "$HOOK" > "$OUT/c.out" 2>&1; rc_is 0 $? "malformed stdin exits 0: ${bad_in:-<empty>}"
done
printf 'not json' | python3 "$HOOK" > "$OUT/c.out" 2>&1; empty "malformed stdin: no output"
cp "$S" "$TMP/good.json"; printf 'broken' > "$S"
hook "$R" "should the session cache live in redis or sqlite?"; rc_is 0 "$RC" "unreadable store exits 0"; empty "unreadable store: no output"
cp "$TMP/good.json" "$S"

echo "== a store recorded for another project"
FR="$TMP/foreign"; newrepo "$FR" "git@github.com:acme/foreign.git"
facts "$FR" add --source user "The database is SQLite only; there is no Redis server"
FS="$(store_of "$FR")"; edit "$FS" 'd["project"] = "github.com/someone/else"; d.pop("last_sweep", None)'
cp "$FS" "$TMP/foreign.json"
hook "$FR" "no, don't use redis, we only have sqlite" "$TR"
has "record it: 100x facts add"; no "Project facts recorded"; no "systemMessage"
cmp -s "$FS" "$TMP/foreign.json" && ok "hook leaves another project's store untouched" || bad "hook wrote another project's store"

echo "== a repo without facts gets no store"
hook "$E" "should the session cache live in redis or sqlite?"; empty "no facts: no output"
ES="$(store_of "$E")"
[ ! -e "$ES" ] && [ ! -e "${ES%.json}.log.jsonl" ] && ok "no store or log created for a repo without facts" || bad "hook created a store"

echo "== a held lock is never waited on"
facts "$R" list --json; HITS="$(python3 -c 'import json,sys; print([f["hits"] for f in json.load(open(sys.argv[1])) if f["id"]=="F-0001"][0])' "$OUT/c.out")"
python3 - "${S%.json}.log.jsonl" "$HOOK" "$R" > "$OUT/c.out" 2>&1 <<'PY'
import fcntl, json, subprocess, sys, time
log, hook, repo = sys.argv[1:4]
with open(log, "a") as fh:
    fcntl.flock(fh, fcntl.LOCK_EX)
    start = time.monotonic()
    done = subprocess.run(["python3", hook], input=json.dumps({"prompt": "should the session cache live in redis or sqlite?",
                          "cwd": repo}), capture_output=True, text=True, timeout=10)
    print(json.dumps({"seconds": round(time.monotonic() - start, 1), "out": done.stdout}))
PY
field 'd["seconds"] < 4' True
field '"F-0001: The database is SQLite only" in d["out"]' True
facts "$R" list --json; field '[f["hits"] for f in d if f["id"]=="F-0001"][0]' "$HITS"

echo "== daily sweep: expiry and cap only, recorded before its work"
printf 'engine = sqlite\n' > "$R/app.cfg"
facts "$R" add "The app config names its storage engine" --check-glob app.cfg --check-text "engine = sqlite"
printf 'engine = postgres\n' > "$R/app.cfg"
edit "$S" 'd.pop("last_sweep", None)
for f in d["facts"]:
    if f["id"] == "F-0002": f["last_seen"] = "2026-01-01T00:00:00Z"'
hook "$R" "what time is the standup today"
facts "$R" list --all --json; field '[f["retired_reason"] for f in d if f["id"]=="F-0002"][0]' "unused 90 days"
field '[f["check_fails"] for f in d if f["text"].startswith("The app config")][0]' 0
facts "$R" add --source user "Feature flags live in config/flags.yml only"
edit "$S" 'for f in d["facts"]:
    if f["text"].startswith("Feature flags"): f["last_seen"] = "2026-01-01T00:00:00Z"'
hook "$R" "what time is the standup today"
facts "$R" list --json; field '[f["status"] for f in d if f["text"].startswith("Feature flags")][0]' active
# A sweep that fails part-way has still recorded its date, so it is not retried each prompt.
edit "$S" 'd.pop("last_sweep", None)
d["facts"] += [dict(d["facts"][0], id=f"F-9{i:03d}", text=f"filler fact {i}", hits="bad") for i in range(45)]'
hook "$R" "what time is the standup today"; rc_is 0 "$RC" "a failing sweep exits 0"
python3 -c 'import json,sys; sys.exit("last_sweep" not in json.load(open(sys.argv[1])))' "$S" \
  && ok "last_sweep saved before the sweep's work" || bad "last_sweep missing after a failed sweep"

echo "== empty store fast-path avoids spawning git"
python3 - "$HOOK" "$ROOT/scripts" "$TMP/empty-fastpath" "$R" <<'PY' && ok "empty store + non-pushback short-circuits before facts.project_key" || bad "empty store fast-path"
import importlib.util, os, sys
hook_path, scripts_dir, empty_dir, repo_dir = sys.argv[1:5]
sys.path.insert(0, scripts_dir)
import facts
spec = importlib.util.spec_from_file_location("fh", hook_path)
fh = importlib.util.module_from_spec(spec); spec.loader.exec_module(fh)
os.environ["HUNDREDX_FACTS_DIR"] = empty_dir
orig = facts.project_key
def boom(_cwd):
    raise AssertionError("facts.project_key should not be called when store is empty")
facts.project_key = boom
try:
    assert fh.main({"prompt": "what time is the standup today", "cwd": repo_dir}) is None
    os.makedirs(empty_dir, exist_ok=True)
    assert fh.main({"prompt": "what time is the standup today", "cwd": repo_dir}) is None
finally:
    facts.project_key = orig
PY

echo "== session_start fault isolation and single git rev-parse"
python3 - "$ROOT/hooks/session_start.py" "$ROOT/scripts" "$TMP/wt-fault" <<'PY' && ok "session_start isolates workspace-bridge errors and resolves repo_root once" || bad "session_start fault isolation"
import importlib.util, os, pathlib, subprocess, sys
ss_path, scripts_dir, base = sys.argv[1:4]
sys.path.insert(0, scripts_dir)
import workspace
spec = importlib.util.spec_from_file_location("ss", ss_path)
ss = importlib.util.module_from_spec(spec); spec.loader.exec_module(ss)

# Normal repo: _git_toplevel called once
repo = pathlib.Path(base) / "repo"
repo.mkdir(parents=True)
subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
calls = []
orig_top = ss._git_toplevel
def count_top(cwd):
    calls.append(cwd)
    return orig_top(cwd)
ss._git_toplevel = count_top
try:
    out = ss.main({"cwd": str(repo)})
finally:
    ss._git_toplevel = orig_top
assert len(calls) == 1, f"expected 1 _git_toplevel call, got {len(calls)}"
ctx = out["hookSpecificOutput"]["additionalContext"]
assert "The 100x-engineer plugin is installed" in ctx

# Linked worktree with broken workspace.find_workspace: standing context survives
wt = pathlib.Path(base) / "wt"
subprocess.run(["git", "commit", "-q", "--allow-empty", "-m", "init"], cwd=repo, check=True,
               env={**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
                    "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"})
subprocess.run(["git", "worktree", "add", "-q", "-b", "br", str(wt)], cwd=repo, check=True)
orig_find = workspace.find_workspace
def fail_find(_cwd):
    raise RuntimeError("workspace broken")
workspace.find_workspace = fail_find
try:
    out = ss.main({"cwd": str(wt)})
finally:
    workspace.find_workspace = orig_find
ctx = out["hookSpecificOutput"]["additionalContext"]
assert "The 100x-engineer plugin is installed" in ctx
assert "Chat answers:" in ctx and "Choosing how to build:" in ctx
PY

echo "== registration"
python3 - "$ROOT/hooks/hooks.json" <<'PY' && ok "facts_hook.py on UserPromptSubmit, timeout 5" || bad "facts_hook.py registration"
import json, sys
groups = json.load(open(sys.argv[1]))["hooks"]["UserPromptSubmit"]
mine = [x for g in groups for x in g["hooks"] if x["command"].endswith('/hooks/facts_hook.py"')]
assert len(mine) == 1 and mine[0]["timeout"] == 5, mine
assert "${CLAUDE_PLUGIN_ROOT}/hooks/facts_hook.py" in mine[0]["command"], mine
assert any("prompt_checklist.py" in x["command"] for g in groups for x in g["hooks"]), groups
PY

echo
echo "facts-hook: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]
