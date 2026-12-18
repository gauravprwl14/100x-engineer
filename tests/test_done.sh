#!/usr/bin/env bash
# Regression suite for scripts/done.py: checklist lookup order (--file, then
# HUNDREDX_DONE_FILE, then the nearest .100x-done.json walking up, then the built-in
# default), schema refusals, the git built-ins against a real repo with a local bare
# remote, cmd items gated by --yes, refusal of commands that ship, timeouts, and the
# 0/1/2/3 exit codes.
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
D="$ROOT/scripts/done.py"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
O="$TMP/done.out"
PASS=0; FAIL=0
ok()   { PASS=$((PASS+1)); printf '  ok   %s\n' "$1"; }
bad()  { FAIL=$((FAIL+1)); printf '  FAIL %s\n' "$1"; [ -s "$O" ] && sed 's/^/       /' "$O" | head -8; }
rc_is(){ [ "$2" -eq "$1" ] && ok "$3" || bad "$3 (exit exp=$1 got=$2)"; }
has()  { grep -qF -- "$1" "$O" && ok "reports: $1" || bad "does NOT report: $1"; }
no()   { grep -qF -- "$1" "$O" && bad "false positive: $1" || ok "absent: $1"; }
unset HUNDREDX_DONE_FILE
chk()  { python3 "$D" check "$@" >"$O" 2>&1; }
g()    { git -C "$1" -c user.email=t@t -c user.name=t "${@:2}"; }
item() { # item <file> <label> : a one-item checklist using the clean built-in
  printf '{"schema":1,"items":[{"id":"x","label":"%s","check":"clean"}]}' "$2" >"$1"; }

# a working repo whose main tracks a local bare remote
BARE="$TMP/remote.git"; git init -q --bare "$BARE"
WS="$TMP/ws"; REPO="$WS/x/repo"; mkdir -p "$REPO"
git -C "$REPO" init -q -b main
echo a >"$REPO/a.txt"; g "$REPO" add a.txt; g "$REPO" commit -q -m base
g "$REPO" remote add origin "$BARE"; g "$REPO" push -q -u origin main 2>/dev/null

# --- lookup: the default when nothing is found ---
if [ -e "$TMP/../.100x-done.json" ] || [ -e /.100x-done.json ]; then
  echo "  skip default-lookup checks: a .100x-done.json exists above $TMP"
else
  chk --cwd "$REPO"; rc_is 0 $? "default: clean, pushed repo exits 0"
  has "built-in default (no .100x-done.json"
  has "| Working tree clean | pass |"
  has "| Branch pushed | pass |"
fi

# --- lookup: walk-up finds a file two directories above --cwd, the nearest wins ---
item "$WS/.100x-done.json" from-walkup; chmod 644 "$WS/.100x-done.json"
chk --cwd "$REPO"; rc_is 0 $? "walk-up: file two directories above is used"
has "| from-walkup | pass |"; has "(nearest)"; no "built-in default"
item "$WS/x/.100x-done.json" from-nearer; chmod 644 "$WS/x/.100x-done.json"
chk --cwd "$REPO"; has "| from-nearer | pass |"; no "from-walkup"
rm "$WS/x/.100x-done.json"
# a file found by walking up, not named by the user, must not be writable by others
chmod o+w "$WS/.100x-done.json"
chk --cwd "$REPO"; rc_is 2 $? "walk-up: a world-writable checklist is refused"
has "writable by anyone"
chk --cwd "$REPO" --file "$WS/.100x-done.json"; rc_is 0 $? "the same file named with --file is used"
chmod o-w "$WS/.100x-done.json"
# on macOS every local user is in the staff group, so group-writable is as open
chmod g+w "$WS/.100x-done.json"
chk --cwd "$REPO"; rc_is 2 $? "walk-up: a group-writable checklist is refused"
has "writable by its group"
chmod g-w "$WS/.100x-done.json"
# a symlink is judged by its target, checked on the descriptor that is then read
mv "$WS/.100x-done.json" "$TMP/target.json"
ln -s "$TMP/target.json" "$WS/.100x-done.json"
chk --cwd "$REPO"; rc_is 0 $? "walk-up: a symlink to your own read-only checklist is used"
has "| from-walkup | pass |"
chmod o+w "$TMP/target.json"
chk --cwd "$REPO"; rc_is 2 $? "walk-up: a symlink to a world-writable checklist is refused"
has "writable by anyone"
chmod o-w "$TMP/target.json"; rm "$WS/.100x-done.json"; mv "$TMP/target.json" "$WS/.100x-done.json"

# --- lookup: env beats walk-up, flag beats env ---
item "$TMP/env.json" from-env
item "$TMP/flag.json" from-flag
HUNDREDX_DONE_FILE="$TMP/env.json" python3 "$D" check --cwd "$REPO" >"$O" 2>&1
has "| from-env | pass |"; has "(HUNDREDX_DONE_FILE)"; no "from-walkup"
HUNDREDX_DONE_FILE="$TMP/env.json" python3 "$D" check --cwd "$REPO" --file "$TMP/flag.json" >"$O" 2>&1
has "| from-flag | pass |"; has "(--file)"; no "from-env"
rm "$WS/.100x-done.json"

# --- schema refusals (exit 2) ---
bad_list() { # bad_list <name> <json> <expected substring>
  printf '%s' "$2" >"$TMP/$1.json"
  chk --cwd "$REPO" --file "$TMP/$1.json"; rc_is 2 $? "invalid: $1 exits 2"; has "$3"
}
bad_list topkey  '{"schema":1,"itmes":[]}' "unknown key 'itmes' -- did you mean 'items'?"
bad_list itemkey '{"items":[{"id":"t","comand":"true"}]}' "unknown key 'comand' -- did you mean 'cmd'?"
bad_list dupid   '{"items":[{"id":"a","check":"clean"},{"id":"a","check":"pushed"}]}' "item 'a': duplicate id"
bad_list both    '{"items":[{"id":"a","check":"clean","cmd":"true"}]}' "exactly one of"
bad_list neither '{"items":[{"id":"a","label":"A"}]}' "exactly one of"
bad_list check   '{"items":[{"id":"a","check":"pushd"}]}' "unknown check 'pushd' -- did you mean 'pushed'?"
bad_list schema  '{"schema":2,"items":[{"id":"a","check":"clean"}]}' '"schema": 2 is not supported'
bad_list empty   '{"items":[]}' "non-empty list"
bad_list timeout '{"items":[{"id":"a","cmd":"true","timeout":0}]}' "positive whole number"
bad_list json    '{"items": [' "not valid JSON"
bad_list pipe    '{"items":[{"id":"a","cmd":"echo a | grep a"}]}' "uses shell syntax '|'"
chk --cwd "$REPO" --file "$TMP/missing.json"; rc_is 2 $? "a --file that does not exist exits 2"
chk --cwd "$TMP/nope"; rc_is 2 $? "a --cwd that is not a directory exits 2"

# --- a checklist checks state; anything that ships is refused before anything runs ---
printf '{"items":[{"id":"t","cmd":"touch %s/ran"},{"id":"p","cmd":"git push origin main"}]}' "$TMP" >"$TMP/push.json"
chk --cwd "$REPO" --file "$TMP/push.json" --yes; rc_is 2 $? "refused: a git push cmd exits 2"
has "item 'p'"; has "gated action"
[ ! -e "$TMP/ran" ] && ok "refused checklist ran none of its commands" || bad "a command ran from a refused checklist"
printf '{"items":[{"id":"s","cmd":"sh -c '"'"'true; git commit -qm x'"'"'"}]}' >"$TMP/shcommit.json"
chk --cwd "$REPO" --file "$TMP/shcommit.json" --yes; rc_is 2 $? "refused: a commit inside sh -c exits 2"
has "gated action"
# ships the commit gate does not name: npm version commits and tags, release scripts
# publish, gh api writes with a non-GET method or a field
for c in "npm version patch" "npm run release" "yarn release" "make -j2 release" \
         "gh api -X POST repos/o/r/git/refs" "gh api repos/o/r/git/refs -f ref=refs/tags/v1" \
         "sh -c 'make test && npm version minor'"; do
  printf '{"items":[{"id":"r","cmd":"%s"}]}' "$c" >"$TMP/ship.json"
  chk --cwd "$REPO" --file "$TMP/ship.json"; rc_is 2 $? "refused: $c"
  has "gated action"
done
for c in "npm test" "make test" "npm run build" "gh api repos/o/r/pulls" "gh api -X GET search/issues -f q=x"; do
  printf '{"items":[{"id":"r","cmd":"%s"}]}' "$c" >"$TMP/ship.json"
  chk --cwd "$REPO" --file "$TMP/ship.json"; rc_is 3 $? "not refused: $c"
done

# --- clean ---
printf '{"items":[{"id":"c","label":"tree","check":"clean"}]}' >"$TMP/clean.json"
chk --cwd "$REPO" --file "$TMP/clean.json"; rc_is 0 $? "clean: a clean tree passes"
has "| tree | pass |"
echo new >"$REPO/untracked.txt"
chk --cwd "$REPO" --file "$TMP/clean.json"; rc_is 1 $? "clean: an untracked file fails"
has "| tree | fail | 1 uncommitted or untracked: untracked.txt |"
rm "$REPO/untracked.txt"; echo b >>"$REPO/a.txt"
chk --cwd "$REPO" --file "$TMP/clean.json"; rc_is 1 $? "clean: a modified tracked file fails"
has "a.txt"
g "$REPO" add a.txt
chk --cwd "$REPO" --file "$TMP/clean.json"; rc_is 1 $? "clean: a staged, uncommitted change fails"
g "$REPO" commit -q -m second

# --- pushed ---
printf '{"items":[{"id":"p","label":"pushed","check":"pushed"}]}' >"$TMP/pushed.json"
chk --cwd "$REPO" --file "$TMP/pushed.json"; rc_is 1 $? "pushed: a local commit not on the upstream fails"
has "main is 1 ahead, 0 behind origin/main"
g "$REPO" push -q origin main 2>/dev/null
chk --cwd "$REPO" --file "$TMP/pushed.json"; rc_is 0 $? "pushed: HEAD equal to its upstream passes"
has "| pushed | pass | main = origin/main |"
g "$REPO" switch -q -c feature
g "$REPO" remote set-head origin main  # origin/HEAD must never be named as the branch
chk --cwd "$REPO" --file "$TMP/pushed.json"; rc_is 0 $? "pushed: no upstream, but HEAD is on a remote branch, passes"
has "feature has no upstream set; HEAD is on origin/main"
printf 'f\n' >"$REPO/f.txt"; g "$REPO" add f.txt; g "$REPO" commit -q -m feat
chk --cwd "$REPO" --file "$TMP/pushed.json"; rc_is 1 $? "pushed: a branch with no upstream and a local-only commit fails"
has "branch feature has no upstream and HEAD is on no remote branch"
g "$REPO" push -q origin feature 2>/dev/null
chk --cwd "$REPO" --file "$TMP/pushed.json"; rc_is 0 $? "pushed: pushed without -u passes"
has "HEAD is on origin/feature"
g "$REPO" switch -q main
# a branch started from origin/main tracks origin/main, but is pushed to its own name
g "$REPO" switch -q -c tracked origin/main 2>/dev/null
[ "$(git -C "$REPO" rev-parse --abbrev-ref '@{u}')" = origin/main ] || bad "setup: tracked should track origin/main"
printf 't\n' >"$REPO/t.txt"; g "$REPO" add t.txt; g "$REPO" commit -q -m tracked
chk --cwd "$REPO" --file "$TMP/pushed.json"; rc_is 1 $? "pushed: upstream origin/main, commit not pushed anywhere, fails"
has "tracked is 1 ahead, 0 behind origin/main"
g "$REPO" push -q origin tracked 2>/dev/null
chk --cwd "$REPO" --file "$TMP/pushed.json"; rc_is 0 $? "pushed: upstream origin/main, pushed to origin/tracked, passes"
has "| pushed | pass | HEAD is on origin/tracked |"
g "$REPO" switch -q main
# behind its upstream: a teammate pushed to main, nothing here is unpushed
OTHER="$TMP/other"; git clone -q "$BARE" "$OTHER" 2>/dev/null
printf 'o\n' >"$OTHER/o.txt"; g "$OTHER" add o.txt; g "$OTHER" commit -q -m other
g "$OTHER" push -q origin main 2>/dev/null; g "$REPO" fetch -q origin
chk --cwd "$REPO" --file "$TMP/pushed.json"; rc_is 0 $? "pushed: behind the upstream with nothing unpushed passes"
has "| pushed | pass | HEAD is on origin/main |"
g "$REPO" merge -q --ff-only origin/main
# squash-merged on the remote, remote branch deleted: merged work is on no remote branch
g "$REPO" switch -q -c sq
printf 's\n' >"$REPO/s.txt"; g "$REPO" add s.txt; g "$REPO" commit -q -m sq
g "$REPO" push -q -u origin sq 2>/dev/null
g "$OTHER" fetch -q origin; g "$OTHER" merge -q origin/main
g "$OTHER" merge -q --squash origin/sq >/dev/null; g "$OTHER" commit -q -m "sq (#1)"
g "$OTHER" push -q origin main 2>/dev/null; g "$OTHER" push -q origin --delete sq 2>/dev/null
g "$REPO" fetch -q --prune origin
chk --cwd "$REPO" --file "$TMP/pushed.json"; rc_is 3 $? "pushed: squash-merged and remote branch deleted is unknown, exit 3"
has "| pushed | unknown | remote branch origin/sq was deleted; merged or not, git alone cannot tell |"
g "$REPO" switch -q main; g "$REPO" merge -q --ff-only origin/main

# --- outside a git repository: unknown, not fail ---
mkdir -p "$TMP/plain"
chk --cwd "$TMP/plain" --file "$TMP/pushed.json"; rc_is 3 $? "outside git: pushed is unknown, exit 3"
has "| pushed | unknown | not inside a git work tree |"; no "| fail |"
chk --cwd "$TMP/plain" --file "$TMP/clean.json"; rc_is 3 $? "outside git: clean is unknown, exit 3"

# --- cmd items ---
printf '{"items":[{"id":"t","label":"marker","cmd":"touch %s/marker"}]}' "$TMP" >"$TMP/touch.json"
chk --cwd "$REPO" --file "$TMP/touch.json"; rc_is 3 $? "cmd: without --yes it is not run, exit 3"
has "| marker | not run |"; has "touch $TMP/marker"
[ ! -e "$TMP/marker" ] && ok "cmd: nothing executed without --yes" || bad "cmd ran without --yes"
chk --cwd "$REPO" --file "$TMP/touch.json" --yes; rc_is 0 $? "cmd: with --yes a passing cmd exits 0"
[ -e "$TMP/marker" ] && ok "cmd: --yes executed it" || bad "cmd: --yes did not execute it"
printf '{"items":[{"id":"f","label":"boom","cmd":"sh -c '"'"'echo first; echo boom-line; exit 4'"'"'"}]}' >"$TMP/fail.json"
chk --cwd "$REPO" --file "$TMP/fail.json" --yes; rc_is 1 $? "cmd: a failing cmd exits 1"
has "exit 4: boom-line"
printf '{"items":[{"id":"w","label":"where","cmd":"sh -c '"'"'test -f a.txt'"'"'"}]}' >"$TMP/cwd.json"
chk --cwd "$REPO" --file "$TMP/cwd.json" --yes; rc_is 0 $? "cmd: runs in --cwd"
printf '{"items":[{"id":"s","label":"slow","cmd":"sleep 5","timeout":1}]}' >"$TMP/slow.json"
start=$(date +%s)
chk --cwd "$REPO" --file "$TMP/slow.json" --yes; rc_is 1 $? "cmd: a timeout is a fail"
[ $(( $(date +%s) - start )) -lt 4 ] && ok "cmd: killed at its timeout" || bad "cmd: ran past its timeout"
has "timed out after 1s"
# a child that leaves the session (setsid) keeps the output pipe open after the kill;
# the wait for its output is bounded, so the item still ends near its timeout
cat >"$TMP/setsid.json" <<'JSON'
{"items":[{"id":"bg","label":"escapee","timeout":1,"cmd":"python3 -c \"import subprocess, time; subprocess.Popen(['python3', '-c', 'import os, time; os.setsid(); time.sleep(8)']); time.sleep(30)\""}]}
JSON
start=$(date +%s)
chk --cwd "$REPO" --file "$TMP/setsid.json" --yes; rc_is 1 $? "cmd: a timeout with a setsid child is a fail"
[ $(( $(date +%s) - start )) -lt 6 ] && ok "cmd: a setsid child holding the output does not stretch the timeout" \
  || bad "cmd: a setsid child held the run past its timeout ($(( $(date +%s) - start ))s)"
has "| escapee | fail |"

# --- exit 3 is only for "nothing failed": a fail still wins over not run ---
printf '{"items":[{"id":"t","cmd":"true"},{"id":"p","check":"pushed"}]}' >"$TMP/mixed.json"
g "$REPO" switch -q -c local-only
printf 'l\n' >"$REPO/l.txt"; g "$REPO" add l.txt; g "$REPO" commit -q -m local
chk --cwd "$REPO" --file "$TMP/mixed.json"; rc_is 1 $? "fail plus not run exits 1"
g "$REPO" switch -q main
chk --cwd "$REPO" --file "$TMP/mixed.json"; rc_is 3 $? "pass plus not run exits 3"
chk --cwd "$REPO" --file "$TMP/mixed.json" --yes; rc_is 0 $? "every item passing exits 0"

# --- json output and table escaping ---
python3 "$D" check --cwd "$REPO" --file "$TMP/mixed.json" --json >"$O" 2>&1; rc_is 3 $? "--json keeps the exit code"
python3 - "$O" <<'PY' && ok "--json: items carry id, status and detail" || bad "--json shape"
import json, sys
d = json.load(open(sys.argv[1]))
st = {i["id"]: i["status"] for i in d["items"]}
sys.exit(0 if st == {"t": "not run", "p": "pass"} and d["exit"] == 3 and d["source"] == "flag" else 1)
PY
item "$TMP/pipe-label.json" 'a | b'
chk --cwd "$REPO" --file "$TMP/pipe-label.json"; has '| a \| b | pass |'

echo
echo "done: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]
