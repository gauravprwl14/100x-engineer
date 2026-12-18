#!/usr/bin/env bash
# Regression suite for scripts/done.py: layering (built-ins < every .100x-done.json
# from / down to --cwd < HUNDREDX_DONE_FILE < --file, merged by id, `disabled`, the
# --no-inherit single source), the walk-up trust check, schema refusals, the git
# built-ins against a real repo with a local bare remote, cmd items gated by --yes,
# refusal of commands that ship, timeouts, and the 0/1/2/3 exit codes. Sections that
# test one item use --no-inherit so the built-ins do not change their exit codes.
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

# --- layering: built-ins < every .100x-done.json from / down to --cwd < env < --file ---
put()  { printf '{"schema":1,"items":[%s]}' "$2" >"$1"; chmod 644 "$1"; }
C()    { printf '{"id":"%s","label":"%s","check":"clean"}' "$1" "$2"; }  # a passing item
OFF()  { printf '{"id":"%s","disabled":true}' "$1"; }
ids()  { python3 "$D" check "$@" --json 2>/dev/null \
           | python3 -c 'import json,sys; print(" ".join(i["id"] for i in json.load(sys.stdin)["items"]))'; }
eq()   { [ "$2" = "$3" ] && ok "$1" || bad "$1 (exp='$2' got='$3')"; }
ABOVE=""; d="$(cd "$TMP" && pwd -P)"
while [ "$d" != / ]; do d="$(dirname "$d")"; [ -e "$d/.100x-done.json" ] && ABOVE="$d"; done
if [ -n "$ABOVE" ]; then
  echo "  skip layering checks: $ABOVE/.100x-done.json is above $TMP and would be a layer"
else
RWS="$(cd "$WS" && pwd -P)"; P="$RWS/.100x-done.json"; K="$RWS/x/.100x-done.json"

# nothing found: the built-ins alone, named as such
chk --cwd "$REPO"; rc_is 0 $? "default: clean, pushed repo exits 0"
has "done checklist: built-in (no .100x-done.json"
has "| Working tree clean | pass |"; has "| Branch pushed | pass |"; has "| built-in |"

# only a child file: it adds to the built-ins, it does not replace them
put "$K" "$(C c1 child-one)"
chk --cwd "$REPO"; rc_is 0 $? "child only: exits 0"
has "done checklist: built-in < $K (walked)"
eq "child only: built-ins still apply, child item appended" "clean pushed c1" "$(ids --cwd "$REPO")"
has "| child-one | pass |  | $K |"

# parent and child both apply, outermost first
put "$P" "$(C p1 parent-one),$(C p2 parent-two)"
chk --cwd "$REPO"; rc_is 0 $? "parent + child: exits 0"
has "done checklist: built-in < $P (walked) < $K (walked)"
eq "parent + child: every layer's items, in layer order" "clean pushed p1 p2 c1" "$(ids --cwd "$REPO")"

# a child item with an inherited id replaces it in place
put "$K" "$(C p1 child-p1),$(C c1 child-one),"'{"id":"pushed","label":"Pushed to my fork","check":"pushed"}'
chk --cwd "$REPO"; rc_is 0 $? "override: exits 0"
eq "override: same id keeps its earlier position" "clean pushed p1 p2 c1" "$(ids --cwd "$REPO")"
has "| child-p1 | pass |  | $K (overrides $P) |"; no "parent-one"
has "| Pushed to my fork | pass |"; has "$K (overrides built-in) |"; no "Branch pushed"

# disabled drops an inherited item, from a parent or from the built-ins
put "$K" "$(OFF p1),$(OFF pushed),$(C c1 child-one)"
chk --cwd "$REPO"; rc_is 0 $? "disabled: exits 0"
eq "disabled: the parent's p1 and the built-in pushed are gone" "clean p2 c1" "$(ids --cwd "$REPO")"
no "parent-one"; no "Branch pushed"
# disabling an id no lower layer defines is a mistake, not a no-op
put "$K" "$(OFF pushd)"
chk --cwd "$REPO"; rc_is 2 $? "disabled: an id no lower layer defines exits 2"
has "item 'pushd': disabled, but no lower layer defines it -- did you mean 'pushed'?"
put "$K" "$(OFF pushed)"
chk --no-inherit --cwd "$REPO"; rc_is 2 $? "disabled: under --no-inherit nothing is inherited to disable"

# a walked file is trust-checked and screened even when a nearer file exists
put "$K" "$(C c1 child-one)"
chmod o+w "$P"
chk --cwd "$REPO"; rc_is 2 $? "trust: a world-writable parent fails the run though the child is fine"
has "$P: found above --cwd but writable by anyone"
chmod o-w "$P"
put "$P" '{"id":"p","cmd":"git push origin main"}'
printf '{"schema":1,"items":[{"id":"t","cmd":"touch %s/ran-layer"}]}' "$TMP" >"$K"; chmod 644 "$K"
chk --cwd "$REPO" --yes; rc_is 2 $? "screen: a parent's git push cmd fails the run"
has "gated action"
[ ! -e "$TMP/ran-layer" ] && ok "screen: the child's command did not run either" || bad "a command ran from a refused layered checklist"

# env on top of the walked files, --file on top of everything
put "$P" "$(C p1 parent-one),$(C p2 parent-two)"; put "$K" "$(C c1 child-one)"
put "$TMP/env.json" "$(C c1 env-c1),$(C e1 from-env)"
put "$TMP/flag.json" "$(C e1 flag-e1),$(C f1 from-flag)"
HUNDREDX_DONE_FILE="$TMP/env.json" python3 "$D" check --cwd "$REPO" >"$O" 2>&1
rc_is 0 $? "env: exits 0"
has "done checklist: built-in < $P (walked) < $K (walked) < $TMP/env.json (HUNDREDX_DONE_FILE)"
has "| env-c1 | pass |  | $TMP/env.json (overrides $K) |"; has "| from-env | pass |"; no "child-one"
eq "env: layered on top of the walked files" "clean pushed p1 p2 c1 e1" \
   "$(HUNDREDX_DONE_FILE="$TMP/env.json" ids --cwd "$REPO")"
HUNDREDX_DONE_FILE="$TMP/env.json" python3 "$D" check --cwd "$REPO" --file "$TMP/flag.json" >"$O" 2>&1
rc_is 0 $? "flag: exits 0"
has "< $TMP/env.json (HUNDREDX_DONE_FILE) < $TMP/flag.json (--file)"
has "| flag-e1 | pass |  | $TMP/flag.json (overrides $TMP/env.json) |"; no "from-env"
eq "flag: layered on top of env and walked" "clean pushed p1 p2 c1 e1 f1" \
   "$(HUNDREDX_DONE_FILE="$TMP/env.json" ids --cwd "$REPO" --file "$TMP/flag.json")"

# --no-inherit: the single most specific source, as before layering
chk --no-inherit --cwd "$REPO"; rc_is 0 $? "--no-inherit: exits 0"
has "done checklist: $K (walked) (--no-inherit)"
eq "--no-inherit: only the nearest walked file" "c1" "$(ids --no-inherit --cwd "$REPO")"
eq "--no-inherit: env beats walked" "c1 e1" "$(HUNDREDX_DONE_FILE="$TMP/env.json" ids --no-inherit --cwd "$REPO")"
eq "--no-inherit: flag beats env" "e1 f1" \
   "$(HUNDREDX_DONE_FILE="$TMP/env.json" ids --no-inherit --cwd "$REPO" --file "$TMP/flag.json")"
rm "$K"
chk --no-inherit --cwd "$REPO"; has "done checklist: $P (walked) (--no-inherit)"; no "Working tree clean"

# the same file reached twice is one layer, at its highest-precedence position
ln -s "$P" "$K"
chk --cwd "$REPO"; rc_is 0 $? "symlink: exits 0"
has "done checklist: built-in < $K (walked)"; no "$P (walked)"; no "(overrides"
eq "symlink: the file's items once" "clean pushed p1 p2" "$(ids --cwd "$REPO")"
rm "$K"
HUNDREDX_DONE_FILE="$P" python3 "$D" check --cwd "$REPO" >"$O" 2>&1
has "done checklist: built-in < $P (HUNDREDX_DONE_FILE)"; no "(walked)"; no "(overrides"

# JSON names every layer and where each item came from
put "$K" "$(C p1 child-p1)"
HUNDREDX_DONE_FILE="$TMP/env.json" python3 "$D" check --cwd "$REPO" --file "$TMP/flag.json" --json >"$O" 2>&1
python3 - "$O" "$P" "$K" "$TMP" <<'PY' && ok "--json: layers and per-item from" || bad "--json layers/from shape"
import json, sys
d = json.load(open(sys.argv[1])); P, K, T = sys.argv[2:5]
want = [{"path": None, "source": "builtin"}, {"path": P, "source": "walked"},
        {"path": K, "source": "walked"}, {"path": f"{T}/env.json", "source": "env"},
        {"path": f"{T}/flag.json", "source": "flag"}]
fr = {i["id"]: i["from"] for i in d["items"]}
sys.exit(0 if d["layers"] == want and "checklist" not in d and "source" not in d
         and fr["clean"] == "built-in" and fr["p1"] == f"{K} (overrides {P})"
         and fr["p2"] == P and fr["e1"] == f"{T}/flag.json (overrides {T}/env.json)" else 1)
PY
rm -f "$K" "$P"

# disabled items are validated like any other
bad_off() { # bad_off <name> <items> <expected substring>
  put "$TMP/$1.json" "$2"
  chk --cwd "$REPO" --file "$TMP/$1.json"; rc_is 2 $? "invalid: $1 exits 2"; has "$3"
}
bad_off off-extra '{"id":"clean","disabled":true,"cmd":"true"}' 'a disabled item has only "id", "disabled" and optionally "label"'
bad_off off-false '{"id":"clean","disabled":false}' '"disabled" must be true'
mkdir -p "$TMP/plain2"; put "$TMP/alloff.json" "$(OFF clean),$(OFF pushed)"
chk --cwd "$TMP/plain2" --file "$TMP/alloff.json"; rc_is 2 $? "invalid: every item disabled exits 2"
has "every item is disabled"
fi

# --- trust: a file found by walking up, not named by the user, must be yours alone ---
item "$WS/.100x-done.json" from-walkup; chmod 644 "$WS/.100x-done.json"
chk --cwd "$REPO"; rc_is 0 $? "walk-up: file two directories above is used"
has "| from-walkup | pass |"; has "(walked)"
chmod o+w "$WS/.100x-done.json"
chk --cwd "$REPO"; rc_is 2 $? "walk-up: a world-writable checklist is refused"
has "writable by anyone"
# named with --file it is the same file, so one layer, the flag's, and not trust-checked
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
chmod o-w "$TMP/target.json"; rm "$WS/.100x-done.json" "$TMP/target.json"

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
chk --cwd "$REPO" --no-inherit --file "$TMP/clean.json"; rc_is 0 $? "clean: a clean tree passes"
has "| tree | pass |"
echo new >"$REPO/untracked.txt"
chk --cwd "$REPO" --no-inherit --file "$TMP/clean.json"; rc_is 1 $? "clean: an untracked file fails"
has "| tree | fail | 1 uncommitted or untracked: untracked.txt |"
rm "$REPO/untracked.txt"; echo b >>"$REPO/a.txt"
chk --cwd "$REPO" --no-inherit --file "$TMP/clean.json"; rc_is 1 $? "clean: a modified tracked file fails"
has "a.txt"
g "$REPO" add a.txt
chk --cwd "$REPO" --no-inherit --file "$TMP/clean.json"; rc_is 1 $? "clean: a staged, uncommitted change fails"
g "$REPO" commit -q -m second

# --- pushed ---
printf '{"items":[{"id":"p","label":"pushed","check":"pushed"}]}' >"$TMP/pushed.json"
chk --cwd "$REPO" --no-inherit --file "$TMP/pushed.json"; rc_is 1 $? "pushed: a local commit not on the upstream fails"
has "main is 1 ahead, 0 behind origin/main"
g "$REPO" push -q origin main 2>/dev/null
chk --cwd "$REPO" --no-inherit --file "$TMP/pushed.json"; rc_is 0 $? "pushed: HEAD equal to its upstream passes"
has "| pushed | pass | main = origin/main |"
g "$REPO" switch -q -c feature
g "$REPO" remote set-head origin main  # origin/HEAD must never be named as the branch
chk --cwd "$REPO" --no-inherit --file "$TMP/pushed.json"; rc_is 0 $? "pushed: no upstream, but HEAD is on a remote branch, passes"
has "feature has no upstream set; HEAD is on origin/main"
printf 'f\n' >"$REPO/f.txt"; g "$REPO" add f.txt; g "$REPO" commit -q -m feat
chk --cwd "$REPO" --no-inherit --file "$TMP/pushed.json"; rc_is 1 $? "pushed: a branch with no upstream and a local-only commit fails"
has "branch feature has no upstream and HEAD is on no remote branch"
g "$REPO" push -q origin feature 2>/dev/null
chk --cwd "$REPO" --no-inherit --file "$TMP/pushed.json"; rc_is 0 $? "pushed: pushed without -u passes"
has "HEAD is on origin/feature"
g "$REPO" switch -q main
# a branch started from origin/main tracks origin/main, but is pushed to its own name
g "$REPO" switch -q -c tracked origin/main 2>/dev/null
[ "$(git -C "$REPO" rev-parse --abbrev-ref '@{u}')" = origin/main ] || bad "setup: tracked should track origin/main"
printf 't\n' >"$REPO/t.txt"; g "$REPO" add t.txt; g "$REPO" commit -q -m tracked
chk --cwd "$REPO" --no-inherit --file "$TMP/pushed.json"; rc_is 1 $? "pushed: upstream origin/main, commit not pushed anywhere, fails"
has "tracked is 1 ahead, 0 behind origin/main"
g "$REPO" push -q origin tracked 2>/dev/null
chk --cwd "$REPO" --no-inherit --file "$TMP/pushed.json"; rc_is 0 $? "pushed: upstream origin/main, pushed to origin/tracked, passes"
has "| pushed | pass | HEAD is on origin/tracked |"
g "$REPO" switch -q main
# behind its upstream: a teammate pushed to main, nothing here is unpushed
OTHER="$TMP/other"; git clone -q "$BARE" "$OTHER" 2>/dev/null
printf 'o\n' >"$OTHER/o.txt"; g "$OTHER" add o.txt; g "$OTHER" commit -q -m other
g "$OTHER" push -q origin main 2>/dev/null; g "$REPO" fetch -q origin
chk --cwd "$REPO" --no-inherit --file "$TMP/pushed.json"; rc_is 0 $? "pushed: behind the upstream with nothing unpushed passes"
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
chk --cwd "$REPO" --no-inherit --file "$TMP/pushed.json"; rc_is 3 $? "pushed: squash-merged and remote branch deleted is unknown, exit 3"
has "| pushed | unknown | remote branch origin/sq was deleted; merged or not, git alone cannot tell |"
g "$REPO" switch -q main; g "$REPO" merge -q --ff-only origin/main

# --- outside a git repository: unknown, not fail ---
mkdir -p "$TMP/plain"
chk --cwd "$TMP/plain" --no-inherit --file "$TMP/pushed.json"; rc_is 3 $? "outside git: pushed is unknown, exit 3"
has "| pushed | unknown | not inside a git work tree |"; no "| fail |"
chk --cwd "$TMP/plain" --no-inherit --file "$TMP/clean.json"; rc_is 3 $? "outside git: clean is unknown, exit 3"

# --- cmd items ---
printf '{"items":[{"id":"t","label":"marker","cmd":"touch %s/marker"}]}' "$TMP" >"$TMP/touch.json"
chk --cwd "$REPO" --no-inherit --file "$TMP/touch.json"; rc_is 3 $? "cmd: without --yes it is not run, exit 3"
has "| marker | not run |"; has "touch $TMP/marker"
[ ! -e "$TMP/marker" ] && ok "cmd: nothing executed without --yes" || bad "cmd ran without --yes"
chk --cwd "$REPO" --no-inherit --file "$TMP/touch.json" --yes; rc_is 0 $? "cmd: with --yes a passing cmd exits 0"
[ -e "$TMP/marker" ] && ok "cmd: --yes executed it" || bad "cmd: --yes did not execute it"
printf '{"items":[{"id":"f","label":"boom","cmd":"sh -c '"'"'echo first; echo boom-line; exit 4'"'"'"}]}' >"$TMP/fail.json"
chk --cwd "$REPO" --no-inherit --file "$TMP/fail.json" --yes; rc_is 1 $? "cmd: a failing cmd exits 1"
has "exit 4: boom-line"
printf '{"items":[{"id":"w","label":"where","cmd":"sh -c '"'"'test -f a.txt'"'"'"}]}' >"$TMP/cwd.json"
chk --cwd "$REPO" --no-inherit --file "$TMP/cwd.json" --yes; rc_is 0 $? "cmd: runs in --cwd"
printf '{"items":[{"id":"s","label":"slow","cmd":"sleep 5","timeout":1}]}' >"$TMP/slow.json"
start=$(date +%s)
chk --cwd "$REPO" --no-inherit --file "$TMP/slow.json" --yes; rc_is 1 $? "cmd: a timeout is a fail"
[ $(( $(date +%s) - start )) -lt 4 ] && ok "cmd: killed at its timeout" || bad "cmd: ran past its timeout"
has "timed out after 1s"
# a child that leaves the session (setsid) keeps the output pipe open after the kill;
# the wait for its output is bounded, so the item still ends near its timeout
cat >"$TMP/setsid.json" <<'JSON'
{"items":[{"id":"bg","label":"escapee","timeout":1,"cmd":"python3 -c \"import subprocess, time; subprocess.Popen(['python3', '-c', 'import os, time; os.setsid(); time.sleep(8)']); time.sleep(30)\""}]}
JSON
start=$(date +%s)
chk --cwd "$REPO" --no-inherit --file "$TMP/setsid.json" --yes; rc_is 1 $? "cmd: a timeout with a setsid child is a fail"
[ $(( $(date +%s) - start )) -lt 6 ] && ok "cmd: a setsid child holding the output does not stretch the timeout" \
  || bad "cmd: a setsid child held the run past its timeout ($(( $(date +%s) - start ))s)"
has "| escapee | fail |"

# --- exit 3 is only for "nothing failed": a fail still wins over not run ---
printf '{"items":[{"id":"t","cmd":"true"},{"id":"p","check":"pushed"}]}' >"$TMP/mixed.json"
g "$REPO" switch -q -c local-only
printf 'l\n' >"$REPO/l.txt"; g "$REPO" add l.txt; g "$REPO" commit -q -m local
chk --cwd "$REPO" --no-inherit --file "$TMP/mixed.json"; rc_is 1 $? "fail plus not run exits 1"
g "$REPO" switch -q main
chk --cwd "$REPO" --no-inherit --file "$TMP/mixed.json"; rc_is 3 $? "pass plus not run exits 3"
chk --cwd "$REPO" --no-inherit --file "$TMP/mixed.json" --yes; rc_is 0 $? "every item passing exits 0"

# --- json output and table escaping ---
python3 "$D" check --cwd "$REPO" --no-inherit --file "$TMP/mixed.json" --json >"$O" 2>&1; rc_is 3 $? "--json keeps the exit code"
python3 - "$O" "$TMP/mixed.json" <<'PY' && ok "--json: items carry id, status and detail" || bad "--json shape"
import json, sys
d = json.load(open(sys.argv[1]))
st = {i["id"]: i["status"] for i in d["items"]}
sys.exit(0 if st == {"t": "not run", "p": "pass"} and d["exit"] == 3 and d["layers"] == [{"path": sys.argv[2], "source": "flag"}] else 1)
PY
item "$TMP/pipe-label.json" 'a | b'
chk --cwd "$REPO" --no-inherit --file "$TMP/pipe-label.json"; has '| a \| b | pass |'

echo
echo "done: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]
