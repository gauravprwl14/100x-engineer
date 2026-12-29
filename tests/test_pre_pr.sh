#!/usr/bin/env bash
# Regression suite for the pre-PR gate: scripts/pre_pr.py (tiers, docs drift, record,
# settings) and hooks/pre_pr_gate.py (the `gh pr create` hook).
# Run: bash tests/test_pre_pr.sh   Exits non-zero on any failure.
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
TOOL="$ROOT/scripts/pre_pr.py"
HOOK="$ROOT/hooks/pre_pr_gate.py"
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_SYSTEM=/dev/null
export HUNDREDX_HOME="$TMP/home"
unset HUNDREDX_PRE_PR

PASS=0; FAIL=0
ok()  { PASS=$((PASS+1)); printf '  ok   %s\n' "$1"; }
bad() { FAIL=$((FAIL+1)); printf '  FAIL %s\n' "$1"; }
has() { printf '%s' "$2" | grep -q -- "$3" && ok "$1" || bad "$1 (want /$3/ in: $(printf '%s' "$2" | head -c 300))"; }
lacks() { printf '%s' "$2" | grep -q -- "$3" && bad "$1 (found /$3/)" || ok "$1"; }
code() { [ "$2" = "$3" ] && ok "$1" || bad "$1 (exit $2, want $3)"; }

g() { git -c user.email=t@t -c user.name=t "$@"; }
lines() { local f="$1" n="$2" i; for i in $(seq 1 "$n"); do echo "export const v_$RANDOM$i = $i"; done >> "$f"; }

# mkrepo <dir>: a repo on branch feat that forked from main (origin/main is main's tip)
mkrepo() {
  mkdir -p "$1" && ( cd "$1" && git init -q -b main \
    && mkdir -p src docs db \
    && echo 'export const a = 1' > src/tagging_service.ts \
    && echo 'export const b = 1' > src/util.ts \
    && printf '# Tagging\nSee src/tagging_service.ts\n' > docs/tagging.md \
    && printf '# Other\nNothing relevant\n' > docs/other.md \
    && g add -A && g commit -qm base && git update-ref refs/remotes/origin/main main \
    && git checkout -qb feat )
}
cfg() { printf '%s' "$2" > "$1/.100x-pre-pr.json"; chmod 600 "$1/.100x-pre-pr.json"; }
status() { ( cd "$1" && python3 "$TOOL" status 2>&1 ); }
status_code() { ( cd "$1" && python3 "$TOOL" status >/dev/null 2>&1; echo $? ); }
hook() { # hook <cwd> <command> -> stdout
  python3 -c 'import json,sys; print(json.dumps({"tool_name":"Bash","cwd":sys.argv[1],"tool_input":{"command":sys.argv[2]}}))' "$1" "$2" | python3 "$HOOK"
}
decision() { python3 -c 'import json,sys; d=json.load(sys.stdin); print(d.get("hookSpecificOutput",{}).get("permissionDecision","none"))'; }

W="$TMP/ws"; mkdir -p "$W"
mkrepo "$W/r"
R="$W/r"

echo "--- off by default"
out="$(status "$R")"; has "no settings file: nothing required" "$out" "nothing required: off"
lines "$R/src/tagging_service.ts" 80; ( cd "$R" && g commit -qam big )
out="$(hook "$R" "gh pr create --title x")"; [ -z "$(printf '%s' "$out" | grep -o permissionDecision)" ] && ok "hook silent without a settings file" || bad "hook acted without settings: $out"

echo "--- tiers"
cfg "$W" '{"small_lines": 10, "large_lines": 200, "risky": ["**/migrations/**"]}'
out="$(status "$R")"; has "80 code lines is light" "$out" "(light: 80 changed code lines)"
has "light asks for the docs check" "$out" "docs/tagging.md"
lacks "light does not ask for a review" "$out" "diff-review"
code "status exits 1 when work is required" "$(status_code "$R")" 1
( cd "$R" && lines src/tagging_service.ts 150 && g commit -qam more )
out="$(status "$R")"; has "230 code lines is full" "$out" "full: 230 changed code lines"
has "full asks for a review" "$out" "diff-review"
has "full names --reviewed in the record command" "$out" "--reviewed"

mkrepo "$W/docsonly"; ( cd "$W/docsonly" && for i in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15; do echo "line $i" >> docs/other.md; done; g commit -qam d )
out="$(status "$W/docsonly")"; has "docs-only change is skipped" "$out" "only documentation changed"
code "docs-only exits 0" "$(status_code "$W/docsonly")" 0
mkrepo "$W/tiny"; ( cd "$W/tiny" && echo 'export const c = 2' >> src/util.ts && g commit -qam t )
out="$(status "$W/tiny")"; has "a tiny change is skipped" "$out" "small is under 10"
mkrepo "$W/risky"; ( cd "$W/risky" && mkdir -p db/migrations && echo x > db/migrations/1.sql && g add -A && g commit -qm m )
out="$(status "$W/risky")"; has "a risky path forces full even when tiny" "$out" "full: touches a risky path (db/migrations/1.sql)"
mkrepo "$W/nodiff"; out="$(status "$W/nodiff")"; has "no change is skipped" "$out" "nothing changed"

echo "--- docs drift"
out="$( cd "$R" && python3 "$TOOL" docs 2>&1 )"
has "a doc naming the changed file is a candidate" "$out" "docs/tagging.md"
lacks "an unrelated doc is not a candidate" "$out" "docs/other.md"
mkrepo "$W/stem"; ( cd "$W/stem" && printf '# Guide\nThe tagging_service handles tags.\n' > docs/guide.md && g add -A && g commit -qm g -q \
  && git update-ref refs/remotes/origin/main HEAD && lines src/tagging_service.ts 40 && g commit -qam s )
out="$( cd "$W/stem" && python3 "$TOOL" docs 2>&1 )"; has "a doc naming the file by its name is a candidate" "$out" "docs/guide.md"
mkrepo "$W/sib"; ( cd "$W/sib" && mkdir -p src/feat && echo 'x' > src/feat/a.ts && echo '# feat' > src/feat/README.md && g add -A && g commit -qm s \
  && git update-ref refs/remotes/origin/main HEAD && lines src/feat/a.ts 40 && g commit -qam s2 )
out="$( cd "$W/sib" && python3 "$TOOL" docs 2>&1 )"; has "the README beside a changed file is a candidate" "$out" "src/feat/README.md"
mkrepo "$W/touched"; ( cd "$W/touched" && lines src/tagging_service.ts 60 && echo "more" >> docs/tagging.md && g commit -qam t )
out="$( cd "$W/touched" && python3 "$TOOL" docs 2>&1 )"; lacks "a doc the PR already touched is not listed" "$out" "docs/tagging.md"
mkrepo "$W/generic"; ( cd "$W/generic" && echo 'x' > src/index.ts && printf 'index is mentioned here\n' > docs/g.md && g add -A && g commit -qm g \
  && git update-ref refs/remotes/origin/main HEAD && lines src/index.ts 40 && g commit -qam i )
out="$( cd "$W/generic" && python3 "$TOOL" docs 2>&1 )"; lacks "a short generic file name does not match a doc" "$out" "docs/g.md"

echo "--- record"
cfg "$W" '{"small_lines": 10, "large_lines": 200}'
mkrepo "$W/rec"; ( cd "$W/rec" && lines src/tagging_service.ts 80 && g commit -qam big )
out="$( cd "$W/rec" && python3 "$TOOL" record 2>&1 )"; rc=$?
has "record refuses while docs may be stale" "$out" "may be stale"; code "refusal exits 1" "$rc" 1
( cd "$W/rec" && echo dirty >> src/util.ts )
out="$( cd "$W/rec" && python3 "$TOOL" record --docs-reason ok 2>&1 )"; has "record refuses uncommitted changes" "$out" "uncommitted changes"
( cd "$W/rec" && g checkout -q src/util.ts )
out="$( cd "$W/rec" && python3 "$TOOL" record --docs-reason "docs still hold" 2>&1 )"; rc=$?
has "record succeeds with a reason" "$out" "recorded for"; code "success exits 0" "$rc" 0
out="$(status "$W/rec")"; has "after the record nothing is required" "$out" "nothing required: recorded"
out="$(hook "$W/rec" "gh pr create --base main --title x")"; [ "$(printf '%s' "$out" | decision 2>/dev/null)" = none ] && ok "hook passes after the record (and -B main = origin/main)" || bad "hook still blocks: $out"
( cd "$W/rec" && lines src/util.ts 5 && g commit -qam small )
out="$(status "$W/rec")"; has "a small follow-up commit passes" "$out" "nothing required: skip"
( cd "$W/rec" && lines src/util.ts 250 && g commit -qam large )
out="$(status "$W/rec")"; has "a large follow-up asks again" "$out" "since your last record"
has "the follow-up is sized on its own" "$out" "full: 255 changed code lines"
mkrepo "$W/rec2"; ( cd "$W/rec2" && lines src/tagging_service.ts 250 && g commit -qam big )
out="$( cd "$W/rec2" && python3 "$TOOL" record --docs-reason x 2>&1 )"; has "full tier needs --reviewed" "$out" "full-tier change"
out="$( cd "$W/rec2" && python3 "$TOOL" record --docs-reason x --reviewed "ran diff-review, fixed 2" 2>&1 )"; has "full tier records with --reviewed" "$out" "recorded for"
rec="$(cat "$W/rec2/.git/100x/pre-pr-record.json")"; has "the record keeps what was reviewed" "$rec" "ran diff-review, fixed 2"

echo "--- settings"
mkrepo "$W/s"; ( cd "$W/s" && lines src/tagging_service.ts 80 && g commit -qam big )
cfg "$W" '{"small_lines": 10, "large_lines": 200}'
cfg "$W/s" '{"mode": "off"}'
out="$(status "$W/s")"; has "a repo's mode off beats the workspace" "$out" "nothing required: off"
cfg "$W/s" '{"small_lines": 500, "large_lines": 900}'
out="$(status "$W/s")"; has "a repo overrides single keys (80 lines is now small)" "$out" "small is under 500"
rm -f "$W/s/.100x-pre-pr.json"
cfg "$W/s" '{"small_linez": 5}'
out="$(status "$W/s")"; has "an unknown key is refused with a hint" "$out" "did you mean 'small_lines'"
code "invalid settings exit 2" "$(status_code "$W/s")" 2
cfg "$W/s" '{"small_lines": 100, "large_lines": 50}'
out="$(status "$W/s")"; has "large must exceed small" "$out" "must be greater than small_lines"
cfg "$W/s" '{not json'
out="$(status "$W/s")"; has "invalid JSON is named" "$out" "not valid JSON"
cfg "$W/s" '{"mode": "maybe"}'
out="$(status "$W/s")"; has "a bad mode is refused" "$out" "mode must be one of"
cfg "$W/s" '{"small_lines": true}'
out="$(status "$W/s")"; has "a boolean is not a line count" "$out" "must be a whole number"
cfg "$W/s" '{}'; chmod 664 "$W/s/.100x-pre-pr.json"
out="$(status "$W/s")"; has "a group-writable file is not trusted" "$out" "writable by its group"
rm -f "$W/s/.100x-pre-pr.json"; ln -s "$W/.100x-pre-pr.json" "$W/s/.100x-pre-pr.json"
out="$(status "$W/s")"; has "a symlink is refused" "$out" "is a symlink"
rm -f "$W/s/.100x-pre-pr.json"

echo "--- hook"
cfg "$W" '{"small_lines": 10, "large_lines": 200}'
mkrepo "$W/h"; ( cd "$W/h" && lines src/tagging_service.ts 80 && g commit -qam big )
H="$W/h"
out="$(hook "$H" "gh pr create --title x")"; [ "$(printf '%s' "$out" | decision)" = deny ] && ok "gh pr create is denied" || bad "not denied: $out"
has "the reason lists the docs to check" "$out" "docs/tagging.md"
has "the reason gives the record command" "$out" "100x pre_pr record"
out="$(hook "$H" "cd $H && gh pr create --title x")"; [ "$(printf '%s' "$out" | decision)" = deny ] && ok "cd x && gh pr create is denied" || bad "compound not denied"
out="$(hook "$TMP" "cd $H && gh pr create --title x")"; [ "$(printf '%s' "$out" | decision)" = deny ] && ok "the repo is found from the cd, not the payload cwd" || bad "cd target ignored"
out="$(hook "$H" "env FOO=1 gh pr create --fill")"; [ "$(printf '%s' "$out" | decision)" = deny ] && ok "env-wrapped gh pr create is denied" || bad "env wrapper not denied"
out="$(hook "$H" "bash -c 'gh pr create --fill'")"; [ "$(printf '%s' "$out" | decision)" = deny ] && ok "bash -c gh pr create is denied" || bad "bash -c not denied"
out="$(hook "$H" "echo 'gh pr create --title x' | bash")"; [ "$(printf '%s' "$out" | decision)" = deny ] && ok "piped-to-bash gh pr create is denied" || bad "piped-to-bash bypass: $out"
out="$(hook "$H" '$(echo gh) pr create --title x')"; [ "$(printf '%s' "$out" | decision)" = deny ] && ok "command-substituted gh pr create is denied" || bad "cmdsub bypass: $out"
out="$(hook "$H" "bash <(echo 'gh pr create --title x')")"; [ "$(printf '%s' "$out" | decision)" = deny ] && ok "process-substituted gh pr create is denied" || bad "procsub bypass: $out"
out="$(hook "$H" "gh pr create --title x")"
python3 -c 'import json,sys; m=json.loads(sys.argv[1]).get("systemMessage",""); assert m.startswith("Pre-PR gate: blocked") and "pre-PR check required" in m and "100x pre_pr record" in m, m' "$out" \
  && ok "Pre-PR gate systemMessage carries prefix, cause, and recovery command" || bad "Pre-PR systemMessage: $out"
python3 - "$ROOT" "$H" <<'PY' && ok "Verification gate systemMessage carries prefix, cause, and recovery command" || bad "Verification gate systemMessage"
import json, pathlib, sys
root, repo = sys.argv[1], sys.argv[2]
sys.path.insert(0, str(pathlib.Path(root) / "hooks"))
import require_verification as rv
p = pathlib.Path(repo) / ".claude" / "verification-policy.json"
p.parent.mkdir(parents=True, exist_ok=True)
p.write_text('{"required_checks":{"test":"true"}}\n')
try:
    out = rv.decide("git commit -m test", repo)
finally:
    p.unlink()
msg = out.get("systemMessage", "")
assert msg.startswith("Verification gate: blocked") and "no verification receipt" in msg and "100x verified --name test" in msg, msg
PY
for c in "gh pr view 3" "gh pr list" "git commit -m x" "git push origin feat" "gh pr merge 3" "echo gh pr create" "gh issue create --title x"; do
  out="$(hook "$H" "$c")"; [ "$(printf '%s' "$out" | decision)" = none ] && ok "silent for: $c" || bad "acted on: $c => $out"
done
out="$(hook "$H" "git commit -m 'document the pr create flow'")"; [ "$(printf '%s' "$out" | decision)" = none ] && ok "a commit message that says pr create is not a PR" || bad "commit message treated as a PR: $out"
out="$(hook "$H" "git push origin feat && echo pr create later")"; [ "$(printf '%s' "$out" | decision)" = none ] && ok "a push that mentions pr create is not a PR" || bad "push treated as a PR: $out"
out="$(hook "$H" "gh pr create --title x [skip-pre-pr]")"; [ "$(printf '%s' "$out" | decision)" = ask ] && ok "[skip-pre-pr] asks a human" || bad "skip token: $out"
out="$(HUNDREDX_PRE_PR=off hook "$H" "gh pr create --title x")"; [ "$(printf '%s' "$out" | decision)" = none ] && ok "HUNDREDX_PRE_PR=off passes" || bad "env off ignored"
cfg "$W" '{"small_linez": 1}'
out="$(hook "$H" "gh pr create --title x")"
[ "$(printf '%s' "$out" | decision)" = none ] && has "invalid settings fail open with a visible message" "$out" "NOT running" || bad "invalid settings blocked or silent: $out"
cfg "$W" '{"small_lines": 10, "large_lines": 200}'
out="$(printf '{"tool_name":"Write","tool_input":{"command":"gh pr create"}}' | python3 "$HOOK")"; [ "$out" = "{}" ] && ok "a non-Bash tool is ignored" || bad "non-Bash: $out"
out="$(printf 'not json' | python3 "$HOOK")"; rc=$?; [ "$out" = "{}" ] && code "garbage input fails open" "$rc" 0 || bad "garbage: $out"
mkrepo "$W/nobase"; ( cd "$W/nobase" && git update-ref -d refs/remotes/origin/main && git branch -qm main trunk 2>/dev/null; lines src/util.ts 80; g commit -qam x )
out="$(hook "$W/nobase" "gh pr create")"; has "no base to compare is a visible note, not a block" "$out" "no base branch"

echo "--- tier edges (small 10, large 200)"
cfg "$W" '{"small_lines": 10, "large_lines": 200}'
edge() { # edge <name> <lines> <expected text>
  mkrepo "$W/edge-$1"; ( cd "$W/edge-$1" && lines src/util.ts "$2" && g commit -qam e )
  out="$(status "$W/edge-$1")"; has "$2 code lines: $3" "$out" "$3"
}
edge a 9 "nothing required: skip"
edge b 10 "(light: 10 changed code lines)"
edge c 199 "(light: 199 changed code lines)"
edge d 200 "full: 200 changed code lines"

echo "--- exclude and linked worktrees"
cfg "$W" '{"small_lines": 10, "large_lines": 200, "exclude": ["third", "company/**"]}'
mkdir -p "$W/third" "$W/company"
mkrepo "$W/third/clone"; ( cd "$W/third/clone" && lines src/tagging_service.ts 80 && g commit -qam big )
out="$(status "$W/third/clone")"; has "an excluded folder is off" "$out" "nothing required: off"
mkrepo "$W/company/albums"; ( cd "$W/company/albums" && lines src/tagging_service.ts 80 && g commit -qam big )
out="$(status "$W/company/albums")"; has "an excluded glob is off" "$out" "nothing required: off"
out="$(hook "$W/company/albums" "gh pr create")"; [ "$(printf '%s' "$out" | decision)" = none ] && ok "the hook is silent in an excluded repo" || bad "hook acted in excluded repo"
mkrepo "$W/thirdparty"; ( cd "$W/thirdparty" && lines src/tagging_service.ts 80 && g commit -qam big )
out="$(status "$W/thirdparty")"; has "exclude 'third' does not catch 'thirdparty'" "$out" "light"
mkrepo "$W/wt"; ( cd "$W/wt" && lines src/tagging_service.ts 80 && g commit -qam big && git worktree add -q -b feat2 "$TMP/outside-wt" )
out="$(status "$TMP/outside-wt")"; has "a worktree outside the workspace still finds its settings" "$out" "light: 80 changed code lines"
( cd "$TMP/outside-wt" && git config --local --get remote.origin.url >/dev/null; true )
out="$(hook "$TMP/outside-wt" "gh pr create")"; [ "$(printf '%s' "$out" | decision)" = deny ] && ok "the hook denies from an outside worktree" || bad "outside worktree not denied: $out"
( cd "$W/third/clone" && git worktree add -q -b feat3 "$TMP/outside-excl" )
out="$(status "$TMP/outside-excl")"; has "a worktree of an excluded repo is excluded" "$out" "nothing required: off"
cfg "$W" '{"small_lines": 10, "large_lines": 200}'

echo "--- a stale local main"
mkrepo "$W/stale"
( cd "$W/stale" && git checkout -q main && A="$(git rev-parse HEAD)" && lines src/util.ts 300 && g commit -qam "main moved" \
  && git update-ref refs/remotes/origin/main main && git checkout -q -b feat9 \
  && git branch -qf main "$A" && lines src/tagging_service.ts 15 && g commit -qam small )
out="$( cd "$W/stale" && python3 "$TOOL" status --base main 2>&1 )"
has "--base main means origin/main, not a stale local main" "$out" "(light: 15 changed code lines)"
out="$(hook "$W/stale" "gh pr create --base main --title x")"; has "the hook sizes the PR against origin/main" "$out" "15 changed code lines"

echo "--- review findings on this gate"
cfg "$W" '{"small_lines": 10, "large_lines": 200}'
APOS="$(printf 'gh pr create --base main --title t --body "$(cat <<'"'"'EOF'"'"'\nIt'"'"'s done\nEOF\n)"')"
out="$(hook "$H" "$APOS")"; [ "$(printf '%s' "$out" | decision)" = deny ] && ok "an apostrophe in a heredoc body does not hide gh pr create" || bad "apostrophe bypass: $out"
out="$(hook "$H" "gh pr new --title x")"; [ "$(printf '%s' "$out" | decision)" = deny ] && ok "gh pr new, gh's alias for create, is denied" || bad "gh pr new passed: $out"
out="$(hook "$H" "gh pr create --base mian --title x")"; [ "$(printf '%s' "$out" | decision)" = deny ] && ok "a base that names no branch is sized against the default base" || bad "typo base passed: $out"
out="$(hook "$H" 'gh pr create --base "$BASE" --title x')"; [ "$(printf '%s' "$out" | decision)" = deny ] && ok "an unresolved \$BASE does not switch the gate off" || bad "\$BASE passed: $out"
out="$(hook "$H" 'gh pr create --title "x -B HEAD"')"; [ "$(printf '%s' "$out" | decision)" = deny ] && ok "-B inside a quoted title is not read as a base" || bad "quoted -B read as a base: $out"
mkrepo "$W/req"; ( cd "$W/req" && for i in $(seq 1 300); do echo "pkg$i==1.0"; done > requirements.txt && g add -A && g commit -qm deps )
out="$(status "$W/req")"; lacks "a 300-line requirements.txt is not documentation" "$out" "only documentation"
mkrepo "$W/orph"; ( cd "$W/orph" && git checkout -q --orphan unrelated && git rm -rqf . && mkdir -p src && lines src/util.ts 60 && g add -A && g commit -qm orphan )
( cd "$W/orph" && python3 "$TOOL" record --base main --reviewed "read it" --docs-reason "none apply" >/dev/null 2>&1 )
out="$(status "$W/orph")"; has "a branch with no merge-base can be recorded and then passes" "$out" "nothing required: recorded"
mkdir -p "$W/co"; cfg "$W/co" '{"risky": ["**/migrations/**"], "small_lines": 10, "large_lines": 200}'
mkrepo "$W/co/own"; cfg "$W/co/own" '{"risky": ["src/payments/**"]}'
( cd "$W/co/own" && mkdir -p db/migrations && echo x > db/migrations/1.sql && g add -A && g commit -qm m )
out="$(status "$W/co/own")"; has "a repo's risky paths add to the workspace's, not replace them" "$out" "full: touches a risky path (db/migrations/1.sql)"
cfg "$W/co" '{"risky": ["**/migrations/**"], "small_lines": 10, "large_lines": 200}'; rm -f "$W/co/own/.100x-pre-pr.json"
mkdir -p "$W/wild"; mkrepo "$W/wild/r"; cfg "$W/wild" "{\"risky\": [\"$(printf '*a%.0s' 1 2 3 4 5 6 7 8 9 10)*b\"]}"
out="$(status "$W/wild/r")"; has "a pattern with many wildcards is refused, not run" "$out" "wildcards"
code "a refused pattern exits 2" "$(status_code "$W/wild/r")" 2
python3 -c "
import sys; sys.path.insert(0, '$ROOT/scripts'); sys.path.insert(0, '$ROOT/hooks')
import pre_pr
t = pre_pr._plain('a\nb\`rm -rf x\`\$(y)')
assert '\n' not in t and '\`' not in t and '\$' not in t, t
" && ok "repo-derived text loses newlines, backticks and \$ in the instructions" || bad "_plain leaves control text"

echo "--- wiring"
python3 - "$ROOT" <<'PY' && ok "hooks.json wires pre_pr_gate.py on Bash" || bad "hooks.json does not wire pre_pr_gate.py"
import json, sys
d = json.load(open(sys.argv[1] + "/hooks/hooks.json"))
bash = [g for g in d["hooks"]["PreToolUse"] if g["matcher"] == "Bash"][0]
assert any("pre_pr_gate.py" in h["command"] for h in bash["hooks"])
PY
[ -x "$ROOT/bin/100x" ] && "$ROOT/bin/100x" list --all | grep -q '^  pre_pr$' && ok "pre_pr is a listed tool" || bad "pre_pr is not listed by 100x list --all"

echo
echo "pre_pr: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]
