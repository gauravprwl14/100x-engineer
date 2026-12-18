#!/usr/bin/env bash
# Regression suite for scripts/agent_report.py: every row of the OPERATING-MODEL §3
# rejection table is detected, valid reports pass, extract takes the LAST json block,
# lint --graph checks the worktree's real changes and the declared verify commands,
# replay runs only declared verify commands (never a gated action) and nothing without --yes.
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
EX="$ROOT/examples/orchestration"
M="$EX/messages"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
A="$ROOT/scripts/agent_report.py"
P="$ROOT/scripts/plan_dag.py"
# The shipped plan.json is stamped against examples/orchestration/spec.md; a copy used
# in a temp repo drops the stamp, whose spec path and base commit exist only here.
EXP="$TMP/plan-unstamped.json"
python3 - "$EX/plan.json" "$EXP" <<'PYS'
import json, sys
d = json.load(open(sys.argv[1]))
for k in ("spec", "spec_sha256", "base"):
    d.pop(k, None)
json.dump(d, open(sys.argv[2], "w"), indent=1)
PYS
O="$TMP/ar.out"
PASS=0; FAIL=0
ok()   { PASS=$((PASS+1)); printf '  ok   %s\n' "$1"; }
bad()  { FAIL=$((FAIL+1)); printf '  FAIL %s\n' "$1"; [ -s "$O" ] && sed 's/^/       /' "$O" | head -8; }
rc_is(){ [ "$2" -eq "$1" ] && ok "$3" || bad "$3 (exit exp=$1 got=$2)"; }
has()  { grep -qF -- "$1" "$O" && ok "reports: $1" || bad "does NOT report: $1"; }
no()   { grep -qF -- "$1" "$O" && bad "false positive: $1" || ok "absent: $1"; }

# --- extract: the LAST fenced json block, not the earlier draft ---
python3 "$A" extract "$M/done-valid.md" -o "$TMP/r.json" >"$O" 2>&1; rc_is 0 $? "extract: writes the report"
python3 -c "import json,sys; d=json.load(open('$TMP/r.json')); sys.exit(0 if d['status']=='done' and 'evidence' in d else 1)" \
  && ok "extract: picked the LAST json block (status done, not the needs-decision draft)" \
  || bad "extract: picked an earlier block"
python3 "$A" extract - < "$M/needs-decision.md" >"$O" 2>&1; rc_is 0 $? "extract: reads stdin"
has '"status": "needs-decision"'
printf 'no report here\n```python\nx = 1\n```\n' > "$TMP/none.md"
python3 "$A" extract "$TMP/none.md" >"$O" 2>&1; rc_is 2 $? "extract: no json block is exit 2"
has "no fenced"

# the fence finder is one linear pass: 80KB of unclosed ```json fences is not a hang
python3 -c "print('\`\`\`json\n{' * 13000)" > "$TMP/fences.md"
python3 - "$A" "$TMP/fences.md" <<'PY'
import subprocess, sys, time
t = time.time()
subprocess.run([sys.executable, sys.argv[1], "extract", sys.argv[2]], capture_output=True)
sys.exit(0 if time.time() - t < 1.0 else 1)
PY
rc_is 0 $? "extract: 80KB of unclosed fences parses in under a second"

# --- lint: valid reports pass, as message or as bare JSON ---
for f in done-valid needs-decision needs-decision-frontend; do
  python3 "$A" lint "$M/$f.md" >"$O" 2>&1; rc_is 0 $? "lint: $f passes"
done
python3 "$A" lint "$TMP/r.json" >"$O" 2>&1; rc_is 0 $? "lint: accepts an extracted bare JSON report"
no "WARN"
# schema: a missing field is read as 1 with a warning; an unknown version is an error
python3 - "$TMP" <<'PY'
import json, sys
r = json.load(open(sys.argv[1] + "/r.json"))
del r["schema"]; json.dump(r, open(sys.argv[1] + "/noschema.json", "w"))
r["schema"] = 2; json.dump(r, open(sys.argv[1] + "/schema2.json", "w"))
PY
python3 "$A" lint "$TMP/noschema.json" >"$O" 2>&1; rc_is 0 $? "lint: a report without schema still lints"
has 'WARN  no "schema" field — read as schema 1'
python3 "$A" lint "$TMP/schema2.json" >"$O" 2>&1; rc_is 1 $? "lint: schema 2 is rejected"
has '"schema": 2 is not supported'

# --- lint: each §3 rejection row ---
lint_fails() { # lint_fails <message> <expected substring> [extra args]
  local f="$1" msg="$2"; shift 2
  python3 "$A" lint "$M/$f.md" "$@" >"$O" 2>&1
  rc_is 1 $? "lint: $f exits 1"; has "$msg"
}
lint_fails done-no-evidence          "status done with no evidence"
lint_fails done-nonzero-evidence     "evidence 'test -f missing-file.txt' exited 1"
lint_fails one-way-decision          "decision D2 is a one-way door"
lint_fails needs-decision-unblocked  "needs-decision with no blocking question, plan issue or finding"
lint_fails done-with-blocking        "status done while blocking item(s) P1"
lint_fails class-c-assumption        "assumption A2 is class C"
lint_fails bad-schema                "status 'finished' is not one of"
has "missing required key \"understanding\""
has "evidence[0]: \"exit_code\" must be an integer"

# --- lint --graph: the worktree, not the report, says what changed ---
python3 "$A" lint "$M/done-valid.md" --graph "$EXP" >"$O" 2>&1
rc_is 2 $? "lint --graph without --cwd is a usage error"
has "--graph needs --cwd"
WT="$TMP/wt"; mkdir -p "$WT"; cp "$EXP" "$WT/plan.json"
( cd "$WT" && git init -q && git config user.email e@e && git config user.name e \
  && git add -A && git commit -qm base )
BASE="$(git -C "$WT" rev-parse HEAD)"
lintg() { python3 "$A" lint "$1" --graph "$EXP" --cwd "$WT" "${@:2}" >"$O" 2>&1; }

# a hollow report: done, files claimed, nothing actually changed
lintg "$M/done-valid.md"; rc_is 1 $? "lint --graph: claimed changes that do not exist are rejected"
has "'backend/src/tagging/services/tag.service.ts' is claimed but the worktree has no change"
for f in needs-decision; do lintg "$M/$f.md"; rc_is 0 $? "lint --graph: $f on a clean worktree passes"; done

mkdir -p "$WT/backend/src/tagging/services"
echo 'export class TagService {}' > "$WT/backend/src/tagging/services/tag.service.ts"
echo 'export class TaggingModule {}' > "$WT/backend/src/tagging/tagging.module.ts"
lintg "$M/done-valid.md"; rc_is 0 $? "lint --graph: real changes inside owned files pass"
no "outside"; no "claimed but"
lintg "$M/needs-decision-frontend.md"; rc_is 1 $? "lint --graph: T1's files in T2's worktree are rejected"
has "the worktree changed 'backend/src/tagging/services/tag.service.ts', outside T2's owned files"

# an unreported edit outside the owned files is caught although the report omits it
mkdir -p "$WT/backend/src/tagging/dto"; echo x > "$WT/backend/src/tagging/dto/create-tag.dto.ts"
lintg "$M/done-valid.md"; rc_is 1 $? "lint --graph: an unreported change outside owned files"
has "the worktree changed 'backend/src/tagging/dto/create-tag.dto.ts', outside T1's owned files"
lintg "$M/change-outside-files.md"; rc_is 1 $? "lint --graph: a reported change outside owned files"
has "change 'backend/src/tagging/dto/create-tag.dto.ts' is outside T1's owned files"
rm -r "$WT/backend/src/tagging/dto"

# committed work: invisible against HEAD, seen against the task's base
( cd "$WT" && git add -A && git commit -qm work )
lintg "$M/done-valid.md"; rc_is 1 $? "lint --graph: committed work is not seen against HEAD"
has "did the agent commit? pass --base <fork point>"
lintg "$M/done-valid.md" --base "$BASE"; rc_is 0 $? "lint --graph --base: committed work since the base passes"
lintg "$M/done-valid.md" --base nope; rc_is 2 $? "lint --graph: an unknown --base is exit 2"
python3 "$A" lint "$M/done-valid.md" --graph "$EXP" --cwd "$TMP/none" >"$O" 2>&1
rc_is 2 $? "lint --graph: --cwd outside a git work tree is exit 2"

# done must carry every declared verify command, verbatim, with exit 0
python3 - "$TMP" <<'PY'
import json, sys
r = json.load(open(sys.argv[1] + "/r.json"))
r["evidence"] = [{"cmd": "true", "exit_code": 0, "output_tail": "all green"}]
json.dump(r, open(sys.argv[1] + "/hollow.json", "w"))
r["evidence"] = [{"cmd": "test -f plan.json", "exit_code": 0, "output_tail": ""}]
json.dump(r, open(sys.argv[1] + "/half.json", "w"))
PY
lintg "$TMP/hollow.json" --base "$BASE"; rc_is 1 $? "lint --graph: evidence that never ran the verify commands"
has "declared verify command 'test -f plan.json' is not in the evidence with exit 0"
lintg "$TMP/half.json" --base "$BASE"; rc_is 1 $? "lint --graph: one of two verify commands missing"
has "declared verify command 'python3 -c"
no "'test -f plan.json' is not in the evidence"

sed 's/"task_id": "T1"/"task_id": "T42"/' "$M/done-valid.md" > "$TMP/t42.md"
lintg "$TMP/t42.md"; rc_is 1 $? "lint: task id missing from the graph"
has "'T42' is not a task in the supplied plan"
# the saved report itself, inside the worktree, is not a change
cp "$TMP/r.json" "$WT/T1.json"
python3 "$A" lint "$WT/T1.json" --graph "$EXP" --cwd "$WT" --base "$BASE" >"$O" 2>&1
rc_is 0 $? "lint --graph: a report saved inside the worktree is not counted as a change"
rm "$WT/T1.json"
cp "$EXP" "$WT/plan-copy.json"
python3 "$A" lint "$M/done-valid.md" --graph "$WT/plan-copy.json" --cwd "$WT" --base "$BASE" >"$O" 2>&1
rc_is 0 $? "lint --graph: the plan file itself, inside the worktree, is not counted as a change"
rm "$WT/plan-copy.json"

# committed work with plan.json's "base": no --base needed, and the base is named
python3 - "$EXP" "$TMP/plan-base.json" "$BASE" <<'PY'
import json, sys
p = json.load(open(sys.argv[1])); p["base"] = sys.argv[3]; json.dump(p, open(sys.argv[2], "w"))
PY
python3 "$A" lint "$M/done-valid.md" --graph "$TMP/plan-base.json" --cwd "$WT" >"$O" 2>&1
rc_is 0 $? "lint --graph: committed work passes against plan.json's \"base\""
has "NOTE  base $BASE — from plan.json \"base\""
no "did the agent commit"
# a missing claim against a real base carries no commit hint (it would mislead)
python3 - "$TMP" <<'PY'
import json, sys
r = json.load(open(sys.argv[1] + "/r.json"))
r["changes"].append({"path": "backend/src/tagging/services/ghost.ts", "summary": "x"})
json.dump(r, open(sys.argv[1] + "/ghost.json", "w"))
PY
python3 "$A" lint "$TMP/ghost.json" --graph "$TMP/plan-base.json" --cwd "$WT" >"$O" 2>&1
rc_is 1 $? "lint --graph: a claimed file absent since the plan base is rejected"
has "'backend/src/tagging/services/ghost.ts' is claimed but"
no "did the agent commit"

# a linked worktree with no base anywhere: its fork point from the main checkout
MAIN="$TMP/main"; mkdir -p "$MAIN"; cp "$EXP" "$MAIN/plan.json"
( cd "$MAIN" && git init -q && git config user.email e@e && git config user.name e \
  && git add -A && git commit -qm base && git worktree add -q -b wt-T1 "$TMP/wt-linked" )
FORK="$(git -C "$MAIN" rev-parse HEAD)"
mkdir -p "$TMP/wt-linked/backend/src/tagging/services"
echo 'export class TagService {}' > "$TMP/wt-linked/backend/src/tagging/services/tag.service.ts"
echo 'export class TaggingModule {}' > "$TMP/wt-linked/backend/src/tagging/tagging.module.ts"
( cd "$TMP/wt-linked" && git add -A && git commit -qm work )
( cd "$MAIN" && echo y > later && git add later && git commit -qm "main moves on" )
python3 "$A" lint "$M/done-valid.md" --graph "$EXP" --cwd "$TMP/wt-linked" >"$O" 2>&1
rc_is 0 $? "lint --graph: a linked worktree's committed work is seen from its fork point"
has "NOTE  base $FORK — from the worktree's fork point"
no "'later'"

# --- read-only roles, owners, findings, expect_exit, unknown keys ---
python3 "$A" lint "$M/review-findings.md" >"$O" 2>&1
rc_is 0 $? "lint: a reviewer's done report with findings and expect_exit 1 evidence passes"
no "WARN"; no "unknown key"
lintg "$M/review-findings.md" --base "$BASE"
rc_is 0 $? "lint --graph: a reviewer whose task_id is not a plan task passes"
has "NOTE  task_id 'R-T3' is not a plan task and code-reviewer is a read-only role"
no "is not a task in the supplied plan"
python3 "$A" lint "$M/review-blocking.md" >"$O" 2>&1
rc_is 0 $? "lint: needs-decision unblocked only by a blocking finding passes"
lintg "$M/writer-unknown-task.md"; rc_is 1 $? "lint --graph: a writer with a task not in the plan"
has "task_id 'T9' is not a task in the supplied plan — backend-engineer writes files"
no "read-only role"
lintg "$M/agent-not-owner.md" --base "$BASE"; rc_is 1 $? "lint --graph: agent is not the task's owner"
has "agent 'frontend-engineer' is not T1's owner 'backend-engineer'"
lintg "$M/done-valid.md" --base "$BASE"; no "owner"
sed 's/"agent": "backend-engineer"/"agent": "code-reviewer"/' "$M/done-valid.md" > "$TMP/ro-owner.md"
lintg "$TMP/ro-owner.md" --base "$BASE"; rc_is 1 $? "lint --graph: a read-only role reporting on a real task must still own it"
has "agent 'code-reviewer' is not T1's owner"
python3 "$A" lint "$M/unknown-key.md" >"$O" 2>&1; rc_is 1 $? "lint: an unknown top-level key"
has 'unknown key "evidance" — did you mean "evidence"?'
for f in done-valid needs-decision review-findings review-blocking; do
  python3 "$A" lint "$M/$f.md" >"$O" 2>&1; no "unknown key"
done

python3 - "$M" "$TMP" <<'PY'
import json, re, sys
text = open(sys.argv[1] + "/review-findings.md").read()
r = json.loads(re.findall(r"```json\n(.*?)\n```", text, re.S)[-1])
out = sys.argv[2]
def dump(name, rep): json.dump(rep, open(f"{out}/{name}.json", "w"))
x = json.loads(json.dumps(r)); del x["evidence"][0]["expect_exit"]; dump("no-expect", x)
x = json.loads(json.dumps(r)); x["evidence"][0]["expect_exit"] = "1"; dump("str-expect", x)
x = json.loads(json.dumps(r)); x["findings"][0]["blocking"] = True; dump("done-blocking-finding", x)
x = json.loads(json.dumps(r)); x["findings"][0].update(severity="high", confidence="sure")
del x["findings"][1]["blocking"]; x["findings"][1]["fix"] = ""; dump("bad-findings", x)
x = json.loads(json.dumps(r)); x["findings"] = {"F1": "x"}; dump("findings-not-list", x)
PY
python3 "$A" lint "$TMP/no-expect.json" >"$O" 2>&1; rc_is 1 $? "lint: done with exit 1 and no expect_exit"
has "evidence 'test -f backend/test/tagging.e2e-spec.ts' exited 1 — fix it"
python3 "$A" lint "$TMP/str-expect.json" >"$O" 2>&1; rc_is 1 $? "lint: a non-integer expect_exit"
has 'evidence[0]: "expect_exit" must be an integer'
python3 "$A" lint "$TMP/done-blocking-finding.json" >"$O" 2>&1; rc_is 1 $? "lint: done with a blocking finding"
has "status done while blocking item(s) F1"
python3 "$A" lint "$TMP/bad-findings.json" >"$O" 2>&1; rc_is 1 $? "lint: malformed findings"
has "findings[0]: \"severity\" 'high' is not one of critical, major, minor, trivial"
has "findings[0]: \"confidence\" 'sure' is not one of definite, probable, possible"
has 'findings[1]: "blocking" must be true or false'
has 'findings[1]: "fix" must be a non-empty string'
python3 "$A" lint "$TMP/findings-not-list.json" >"$O" 2>&1; rc_is 1 $? "lint: findings that are not a list"
has '"findings" must be a list'

# the roles allowed to report on no task are exactly §1's "writes code? no" rows
python3 - "$ROOT" >"$O" 2>&1 <<'PY'
import pathlib, re, sys
sys.path.insert(0, sys.argv[1] + "/scripts")
import agent_report
doc = pathlib.Path(sys.argv[1], "docs/OPERATING-MODEL.md").read_text()
rows = re.findall(r"^\| ([a-z-]+) \| [^|]+ \| ([^|]+) \|", doc, re.M)
no = sorted(n for n, w in rows if w.strip() == "no")
assert len(no) >= 3 and no == sorted(agent_report.READ_ONLY_ROLES), (no, agent_report.READ_ONLY_ROLES)
PY
rc_is 0 $? "READ_ONLY_ROLES matches the read-only rows of OPERATING-MODEL §1"

# evidence run through `100x verified --name X --`, or spaced differently, is the declared command
lintg "$M/done-verified-wrapper.md" --base "$BASE"
rc_is 0 $? "lint --graph: wrapped and re-spaced verify evidence counts as the declared command"
no "declared verify command"
python3 - "$TMP" <<'PY'
import json, sys
r = json.load(open(sys.argv[1] + "/r.json"))
r["evidence"][0]["cmd"] = "100x verified --name x -- test -f other.json"
json.dump(r, open(sys.argv[1] + "/wrap-other.json", "w"))
r["evidence"][0]["cmd"] = "100x verified --force -- test -f plan.json"
json.dump(r, open(sys.argv[1] + "/wrap-bad.json", "w"))
PY
lintg "$TMP/wrap-other.json" --base "$BASE"; rc_is 1 $? "lint --graph: a wrapper around a different command does not count"
has "declared verify command 'test -f plan.json' is not in the evidence"
lintg "$TMP/wrap-bad.json" --base "$BASE"; rc_is 1 $? "lint --graph: an unrecognised wrapper flag does not count"
has "declared verify command 'test -f plan.json' is not in the evidence"

# --- replay: only the plan's declared verify commands ever run ---
python3 "$A" replay "$M/done-valid.md" --cwd "$WT" --yes >"$O" 2>&1; rc_is 2 $? "replay: --graph is required"
has "--graph plan.json is required"
python3 "$A" replay "$M/done-valid.md" --graph "$EXP" --cwd "$WT" --yes >"$O" 2>&1
rc_is 0 $? "replay: a truthful report passes"
has "2/2 reproduced"
python3 "$A" replay "$M/lying.md" --graph "$EXP" --cwd "$EX" --yes >"$O" 2>&1
rc_is 1 $? "replay: claimed-0-actual-1 fails"
has "MISMATCH  \$ test -f backend/test/tagging.e2e-spec.ts"; has "claimed exit 0, actual 1"; has "actual output tail:"
python3 "$A" replay "$M/done-verified-wrapper.md" --graph "$EXP" --cwd "$WT" --yes >"$O" 2>&1
rc_is 0 $? "replay: wrapped evidence replays the plain declared command"
has "2/2 reproduced"; has "runs the plan's form: test -f plan.json"

# a task-local plan for the remaining replay cases
mkplan() { # mkplan <verify command>...
  python3 - "$TMP/p.json" "$@" <<'PY'
import json, sys
json.dump({"schema": 1, "feature": "f", "tasks": [{"id": "T1", "owner": "backend-engineer",
  "files": ["src/**"], "acceptance": ["AC-1"], "verify": sys.argv[2:]}]}, open(sys.argv[1], "w"))
PY
}
mkrep() { # mkrep <status> <json evidence list>
  printf '{"schema":1,"agent":"x","task_id":"T1","status":"%s","understanding":"u","inputs_read":[],"assumptions":[],"questions":[],"plan_issues":[],"decisions":[],"changes":[],"follow_ups":[],"evidence":%s}' "$1" "$2" > "$TMP/rep.json"
}
RP="$TMP/run"; mkdir -p "$RP"; ( cd "$RP" && git init -q && git config user.email e@e && git config user.name e && echo x > f && git add -A && git commit -qm i )
replay() { python3 "$A" replay "$TMP/rep.json" --graph "$TMP/p.json" --cwd "$RP" "$@" >"$O" 2>&1; }

# an undeclared command is listed, never run
mkplan "test -f f"
mkrep done '[{"cmd":"test -f f","exit_code":0},{"cmd":"touch pwned","exit_code":0}]'
replay --yes; rc_is 3 $? "replay: an undeclared evidence command makes it exit 3"
has "not replayed (undeclared)  \$ touch pwned"; has "1/1 reproduced"
[ ! -e "$RP/pwned" ] && ok "replay: the undeclared command did not run" || bad "replay: ran an undeclared command"

# the reviewers' repro: subagent-authored shell that commits and plants a file
mkrep done '[{"cmd":"test -f f","exit_code":0},{"cmd":"git commit -qam x --allow-empty && touch pwned","exit_code":0}]'
replay --yes; rc_is 3 $? "replay: an undeclared commit is not run"
[ ! -e "$RP/pwned" ] && [ "$(git -C "$RP" rev-list --count HEAD)" = 1 ] \
  && ok "replay: no commit made, no file planted" || bad "replay: the undeclared shell ran"
# even when a plan (unlinted) declares it, a gated action is refused
mkplan "git commit -q --allow-empty -m x" "sh -c 'git commit -q --allow-empty -m y; touch pwned'"
mkrep done '[{"cmd":"git commit -q --allow-empty -m x","exit_code":0},{"cmd":"sh -c '"'"'git commit -q --allow-empty -m y; touch pwned'"'"'","exit_code":0}]'
replay --yes; rc_is 3 $? "replay: a declared gated action is refused"
has "refused   \$ git commit -q --allow-empty -m x  — performs a gated action (git commit)"
has "refused   \$ sh -c"
[ ! -e "$RP/pwned" ] && [ "$(git -C "$RP" rev-list --count HEAD)" = 1 ] \
  && ok "replay: refused commands did not run" || bad "replay: a gated command ran"
python3 "$P" lint "$TMP/p.json" >"$O" 2>&1; rc_is 1 $? "plan_dag lint rejects the same gated verify commands"
has "performs a gated action (git commit)"

# the argv replay runs is screened, not the comment-stripped text plan_dag linted
mkplan "env A=1#x git tag -a v9 -m shipped"
mkrep done '[{"cmd":"env A=1#x git tag -a v9 -m shipped","exit_code":0}]'
replay --yes; rc_is 3 $? "replay: a gated action hidden behind a mid-word # is refused"
has "refused   \$ env A=1#x git tag -a v9 -m shipped"; has "gated action (git tag)"
[ -z "$(git -C "$RP" tag -l)" ] && ok "replay: no tag was created" || bad "replay: created a tag"
mkplan "sh -c 'env A=1#x git tag v8'"
mkrep done '[{"cmd":"sh -c '"'"'env A=1#x git tag v8'"'"'","exit_code":0}]'
replay --yes; rc_is 3 $? "replay: the same inside sh -c is refused"
[ -z "$(git -C "$RP" tag -l)" ] && ok "replay: no tag was created by the sh -c script" || bad "replay: sh -c created a tag"
mkplan "sh -c 'echo a#b; echo c # trailing comment'"
mkrep done '[{"cmd":"sh -c '"'"'echo a#b; echo c # trailing comment'"'"'","exit_code":0}]'
replay --yes; rc_is 0 $? "replay: a harmless # in a declared script still runs"
has "1/1 reproduced"

# a declared command that needs a shell but is not wrapped is refused, not mis-run
mkplan "test -f f && touch pwned"
mkrep done '[{"cmd":"test -f f && touch pwned","exit_code":0}]'
replay --yes; rc_is 3 $? "replay: unwrapped shell syntax is refused"
has "uses shell syntax '&&'"
[ ! -e "$RP/pwned" ] && ok "replay: the unwrapped command did not run" || bad "replay: ran unwrapped shell"

# sh -c is allowed when the plan declares it, and is shown before it runs
mkplan "sh -c 'echo boom; exit 1'"
mkrep failed '[{"cmd":"sh -c '"'"'echo boom; exit 1'"'"'","exit_code":1,"output_tail":"boom"}]'
replay; rc_is 3 $? "replay: without --yes exits 3"
has "runs a shell script: echo boom; exit 1"; has "Nothing has been run"
replay --yes; rc_is 0 $? "replay: an honest non-zero claim reproduces"

# a declared verify command with no evidence entry is a failure
mkplan "test -f f" "test -d ."
mkrep done '[{"cmd":"test -f f","exit_code":0}]'
replay --yes; rc_is 1 $? "replay: a declared command missing from the evidence fails"
has "MISSING   \$ test -d ."

# a timeout kills the whole process group, not just the shell
mkplan "sh -c '(sleep 2; touch late) & sleep 30'"
mkrep done '[{"cmd":"sh -c '"'"'(sleep 2; touch late) & sleep 30'"'"'","exit_code":0}]'
replay --timeout 1 --yes; rc_is 1 $? "replay: a timeout is a mismatch"
has "actual timeout"
python3 -c "import time; time.sleep(2.5)"
[ ! -e "$RP/late" ] && ok "replay: the timed-out command's children were killed" || bad "replay: a child outlived the timeout"

# run_argv: a backgrounded child that left the session holds the pipe after the kill,
# so the wait for output is bounded; output is kept from the end, capped
python3 - "$ROOT/scripts" >"$O" 2>&1 <<'PY'
import sys, time
sys.path.insert(0, sys.argv[1])
import agent_report as ar
esc = "import os, time; os.setsid(); time.sleep(8)"
t = time.monotonic()
code, _ = ar.run_argv(["python3", "-c", "import subprocess, time; subprocess.Popen(['python3', "
                       "'-c', %r]); print('started', flush=True); time.sleep(30)" % esc], ".", 1)
took = time.monotonic() - t
print("setsid", code, round(took, 1))
assert code == "timeout" and took < 1 + ar.OUTPUT_DRAIN_SECONDS + 2, (code, took)
code, out = ar.run_argv(["sh", "-c", "sleep 3 & echo bg-started"], ".", 1)
assert code == "timeout" and "bg-started" in out, (code, out)
big = "import sys; sys.stdout.write('x' * (3 << 20)); print(); print('LAST')"
code, out = ar.run_argv(["python3", "-c", big], ".", 30)
assert code == 0 and len(out) <= ar.OUTPUT_MAX_BYTES and out.rstrip().endswith("LAST"), (code, len(out))
PY
[ $? -eq 0 ] && ok "run_argv: a setsid child does not stretch a timeout; output is capped, tail kept" \
  || bad "run_argv: timeout drain or output cap"

# without --yes nothing runs; with it, the declared command runs in --cwd
mkplan "touch created-by-replay"
mkrep done '[{"cmd":"touch created-by-replay","exit_code":0}]'
replay; rc_is 3 $? "replay: without --yes exits 3"
[ ! -e "$RP/created-by-replay" ] && ok "replay: without --yes nothing ran" || bad "replay: ran a command without --yes"
has "touch created-by-replay"
replay --yes; rc_is 0 $? "replay: --yes runs it"
[ -e "$RP/created-by-replay" ] && ok "replay: --yes actually executed in --cwd" || bad "replay: --yes did not run in --cwd"

python3 "$A" replay "$M/done-no-evidence.md" --graph "$EXP" --yes >"$O" 2>&1
rc_is 1 $? "replay: done with no evidence for the declared commands fails"

# --- summary: one batch, blocking first, max five, deduplicated ---
python3 "$A" summary "$M/needs-decision.md" "$M/needs-decision-frontend.md" --json >"$O" 2>&1; rc_is 0 $? "summary: runs"
python3 - "$O" >"$TMP/sum.chk" 2>&1 <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
q = d["questions"]
assert len(q) == 5, f"batch of {len(q)}"
assert q[0]["blocking"] and q[0]["question"] == "May a tag label contain emoji?", q[0]
assert sorted(q[0]["from"]) == ["T1/backend-engineer", "T2/frontend-engineer"], q[0]["from"]
assert all(not x["blocking"] for x in q[1:])
assert len(d["deferred_questions"]) == 2
assert [p["blocking"] for p in d["plan_issues"]] == [True, False]
PY
[ $? -eq 0 ] && ok "summary: deduplicated, blocking first, capped at 5, 2 deferred, plan issues blocking-first" \
  || { bad "summary: batch shape"; cat "$TMP/sum.chk"; }
python3 "$A" summary "$M/done-valid.md" >"$O" 2>&1; rc_is 0 $? "summary: a report with nothing open"
has "Questions (0 of 0"; has "- none"; has "Findings (0"
python3 "$A" summary "$M/review-findings.md" "$M/review-blocking.md" --json >"$O" 2>&1
python3 - "$O" >"$TMP/sum.chk" 2>&1 <<'PY'
import json, sys
f = json.load(open(sys.argv[1]))["findings"]
got = [(x["from"], x["id"], x["blocking"]) for x in f]
assert got == [("SEC-T1/security-reviewer", "F1", True), ("R-T3/code-reviewer", "F1", False),
               ("R-T3/code-reviewer", "F2", False)], got
PY
[ $? -eq 0 ] && ok "summary: findings merged across reports, blocking first, then by severity" \
  || { bad "summary: findings order"; cat "$TMP/sum.chk"; }
python3 "$A" summary "$M/review-findings.md" "$M/review-blocking.md" >"$O" 2>&1
has "- [BLOCKING] SEC-T1/security-reviewer F1 critical/probable at backend/src/tagging/services/tag.service.ts:remove"

# --- advisory warnings: printed as "warning:", never change the exit code ---
mkq() { # mkq <name> <status> <agent> <changes json> <evidence json> <inputs_read json>
  printf '{"schema":1,"agent":"%s","task_id":"T1","status":"%s","understanding":"Add the endpoint.","inputs_read":%s,"assumptions":[],"questions":[],"plan_issues":[],"decisions":[],"changes":%s,"follow_ups":[],"evidence":%s}' \
    "$3" "$2" "$6" "$4" "$5" > "$TMP/$1.json"
}
lintq() { python3 "$A" lint "$TMP/$1.json" >"$O" 2>&1; }
READ='["AGENTS.md","backend/src/album/album.controller.ts"]'
API='[{"path":"backend/src/api/tags.controller.ts","summary":"x"},{"path":"backend/test/tags.e2e-spec.ts","summary":"x"}]'
UNIT='[{"cmd":"npx tsc --noEmit","exit_code":0,"kind":"build"},{"cmd":"npx jest tags","exit_code":0,"kind":"test"}]'
CURL='[{"cmd":"npx jest tags","exit_code":0,"kind":"test"},{"cmd":"curl -sf localhost:3000/api/tags","exit_code":0,"kind":"behaviour"}]'

mkq ui-nobehaviour done backend-engineer "$API" "$UNIT" "$READ"
lintq ui-nobehaviour; rc_is 0 $? "warning: an API change with only build/test evidence still exits 0"
has "warning: done on a UI or API change (backend/src/api/tags.controller.ts) with no \`kind: behaviour\` evidence"
mkq ui-tsx done frontend-engineer '[{"path":"web/src/TagList.tsx","summary":"x"},{"path":"web/src/TagList.test.tsx","summary":"x"}]' "$UNIT" "$READ"
lintq ui-tsx; rc_is 0 $? "warning: a .tsx change with no behaviour evidence exits 0"
has "warning: done on a UI or API change (web/src/TagList.tsx)"
has "warning: done on a screen change (web/src/TagList.tsx) with no screenshot, recording or live URL"
TSX='[{"path":"web/src/TagList.tsx","summary":"x"},{"path":"web/src/TagList.test.tsx","summary":"x"}]'
SCREEN_CURL='[{"cmd":"npx jest tags","exit_code":0,"kind":"test"},{"cmd":"curl -sf localhost:3000/tags","exit_code":0,"kind":"behaviour"}]'
mkq screen-curl done frontend-engineer "$TSX" "$SCREEN_CURL" "$READ"
lintq screen-curl; rc_is 0 $? "warning: a screen change proven only by curl still exits 0"
has "warning: done on a screen change (web/src/TagList.tsx)"; no "UI or API change"
mkq screen-txt done frontend-engineer "$TSX" '[{"cmd":"npx playwright test","exit_code":0,"kind":"behaviour","artifact":"notes.txt"}]' "$READ"
lintq screen-txt; has "warning: done on a screen change"
mkq screen-kt done mobile-engineer '[{"path":"app/src/main/java/ui/TagScreen.kt","summary":"x"},{"path":"app/src/test/TagScreenTest.kt","summary":"x"}]' "$SCREEN_CURL" "$READ"
lintq screen-kt; has "warning: done on a screen change (app/src/main/java/ui/TagScreen.kt)"
for v in '"artifact":"shots/tag-list.png"' '"artifact":"e2e/out/TagList.WEBP"' '"artifact":"http://localhost:3000/tags"'; do
  mkq screen-ok done frontend-engineer "$TSX" "[{\"cmd\":\"npx playwright test\",\"exit_code\":0,\"kind\":\"behaviour\",$v}]" "$READ"
  lintq screen-ok; rc_is 0 $? "screen evidence accepted: $v"
  no "screen change"
done
# only the artifact field counts: an image name in a log is not a screen someone opened
for v in '"cmd":"npx playwright test","kind":"behaviour","output_tail":"saved e2e/out/TagList.WEBP"' \
         '"cmd":"npm run build","kind":"build","output_tail":"dist/assets/hero-4f3a1b.png   45.21 kB"' \
         '"cmd":"npx playwright test --screenshot shots/tags.png","kind":"behaviour"'; do
  mkq screen-log done frontend-engineer "$TSX" "[{\"exit_code\":0,$v},{\"cmd\":\"curl -sf localhost:5173/tags\",\"exit_code\":0,\"kind\":\"behaviour\"}]" "$READ"
  lintq screen-log; has "warning: done on a screen change (web/src/TagList.tsx)"
done
# which changed files are screens: UI-framework files anywhere but api/, native files
# named for a screen, and front-end or mobile files in a screen folder
for f in src/routes/settings/+page.svelte app/routes/dashboard.tsx web/src/TagList.svelte \
         Sources/App/Views/Helpers.swift App/Profile/ProfileView.swift \
         app/src/main/java/feature/TagScreen.kt app/src/main/java/feature/SettingsActivity.java \
         app/src/main/java/feature/TagFragment.kt lib/tag_list_page.dart lib/ui/home.dart \
         src/Views/Panel.ts; do
  mkq screen-path done frontend-engineer "[{\"path\":\"$f\",\"summary\":\"x\"},{\"path\":\"tests/t.test.ts\",\"summary\":\"x\"}]" "$SCREEN_CURL" "$READ"
  lintq screen-path; has "warning: done on a screen change ($f)"
done
for f in web/pages/api/tags.ts web/pages/api/tags.tsx shop/views/tags.py src/routes/+server.ts \
         routes/users.js src/components/routes/save.ts backend/src/api/tags.controller.ts \
         Sources/App/Review.swift app/src/main/java/Order.java; do
  mkq screen-path done frontend-engineer "[{\"path\":\"$f\",\"summary\":\"x\"},{\"path\":\"tests/t.test.ts\",\"summary\":\"x\"}]" "$SCREEN_CURL" "$READ"
  lintq screen-path; no "screen change ($f)"
done
# the image-name pattern starts only at a token, so a long dotted run is linear
python3 - "$ROOT/scripts" <<'PY' && ok "VISUAL_FILE: 80k dotted characters scan in under 1 s" || bad "VISUAL_FILE is slow on long dotted text"
import sys, time
sys.path.insert(0, sys.argv[1])
import agent_report as ar
t = time.monotonic()
hit = ar.VISUAL_FILE.search("a." * 40000)
took = time.monotonic() - t
ok = [bool(ar.VISUAL_FILE.search(x)) for x in ("shots/home.png", "x/y.mp4", "nope.txt")]
sys.exit(0 if hit is None and took < 1 and ok == [True, True, False] else 1)
PY
mkq good done backend-engineer "$API" "$CURL" "$READ"
lintq good; rc_is 0 $? "warning: a done API change with behaviour evidence, a test and an analog"
no "warning:"; has "0 errors, 0 warnings"

mkq notests done backend-engineer '[{"path":"backend/src/tagging/tag.service.ts","summary":"x"}]' "$CURL" "$READ"
lintq notests; rc_is 0 $? "warning: source changed with no test change exits 0"
has "warning: done with 1 changed source file(s) and no changed test"
no "UI or API change"
mkq docsonly done backend-engineer '[{"path":"docs/tags.md","summary":"x"}]' '[{"cmd":"true","exit_code":0}]' "$READ"
lintq docsonly; no "warning:"
mkq inprogress needs-decision backend-engineer '[{"path":"backend/src/tagging/tag.service.ts","summary":"x"}]' '[]' "$READ"
python3 - "$TMP/inprogress.json" <<'PY'
import json, sys
r = json.load(open(sys.argv[1])); r["questions"] = [{"id": "Q1", "question": "q?", "blocking": True}]
json.dump(r, open(sys.argv[1], "w"))
PY
lintq inprogress; rc_is 0 $? "warning: needs-decision is not asked for tests or behaviour"
no "no changed test"; no "UI or API change"

mkq noanalog done backend-engineer "$API" "$CURL" '["spec.md#acceptance-criteria","plan.json"]'
lintq noanalog; rc_is 0 $? "warning: no convention file and no analog exits 0"
has "warning: understanding and inputs_read name no repo convention file (AGENTS.md/CLAUDE.md) and no analog path"
mkq ownfile done backend-engineer "$API" "$CURL" '["backend/src/api/tags.controller.ts"]'
lintq ownfile; has "warning: understanding and inputs_read name no repo convention file"
mkq claudeonly done backend-engineer "$API" "$CURL" '["CLAUDE.md"]'
lintq claudeonly; no "no repo convention file"
mkq analogonly done backend-engineer "$API" "$CURL" '["spec.md","backend/src/album/album.service.ts"]'
lintq analogonly; no "no repo convention file"
mkq reviewer done code-reviewer '[]' '[{"cmd":"true","exit_code":0}]' '["spec.md"]'
lintq reviewer; no "warning:"

# with --graph the warning reads git's changed files, not the report's claims
lintg "$M/done-valid.md" --base "$BASE"; rc_is 0 $? "warning: --graph lint stays exit 0 with an advisory warning"
has "warning: done with 2 changed source file(s) and no changed test"

# kind is optional; an unknown one is a warning that leaves the exit code alone
mkq badkind done backend-engineer "$API" '[{"cmd":"curl -sf localhost:3000/api/tags","exit_code":0,"kind":"manual"}]' "$READ"
lintq badkind; rc_is 0 $? "warning: an unknown evidence kind still exits 0"
has "warning: evidence[0]: \"kind\" 'manual' is not one of build, test, behaviour"

# UI/API paths: Rails app/models is neither; app/controllers and a Next.js route are
mkq railsmodel done backend-engineer '[{"path":"app/models/order.rb","summary":"x"},{"path":"spec/models/order_spec.rb","summary":"x"}]' "$UNIT" "$READ"
lintq railsmodel; no "UI or API change"
mkq androidsrc done mobile-engineer '[{"path":"app/src/main/java/Order.java","summary":"x"},{"path":"app/src/test/OrderTest.java","summary":"x"}]' "$UNIT" "$READ"
lintq androidsrc; no "UI or API change"
mkq railsctl done backend-engineer '[{"path":"app/controllers/orders_controller.rb","summary":"x"},{"path":"spec/requests/orders_spec.rb","summary":"x"}]' "$UNIT" "$READ"
lintq railsctl; has "warning: done on a UI or API change (app/controllers/orders_controller.rb)"
mkq nextroute done frontend-engineer '[{"path":"app/orders/route.ts","summary":"x"},{"path":"app/orders/route.test.ts","summary":"x"}]' "$UNIT" "$READ"
lintq nextroute; has "warning: done on a UI or API change (app/orders/route.ts)"

# --- blocked/failed must say why (§3) ---
base='"agent":"x","task_id":"T1","understanding":"u","inputs_read":[],"assumptions":[],"decisions":[],"changes":[],"follow_ups":[]'
printf '{%s,"status":"blocked","questions":[],"plan_issues":[],"evidence":[]}' "$base" >"$TMP/blk.json"
python3 "$A" lint "$TMP/blk.json" >"$O" 2>&1; [ $? -ne 0 ] && grep -q "blocked with no blocking" "$O" && ok "lint: blocked with nothing blocking is rejected" || bad "lint: blocked with nothing blocking"
printf '{%s,"status":"blocked","questions":[],"plan_issues":[{"id":"P1","issue":"i","impact":"m","proposal":"p","blocking":true}],"evidence":[]}' "$base" >"$TMP/blk2.json"
python3 "$A" lint "$TMP/blk2.json" >"$O" 2>&1; [ $? -eq 0 ] && ok "lint: blocked with a blocking plan issue passes" || bad "lint: blocked with a blocking plan issue"
printf '{%s,"status":"failed","questions":[],"plan_issues":[],"evidence":[]}' "$base" >"$TMP/fl.json"
python3 "$A" lint "$TMP/fl.json" >"$O" 2>&1; [ $? -ne 0 ] && grep -q "failed with no evidence" "$O" && ok "lint: failed without evidence is rejected" || bad "lint: failed without evidence"
printf '{%s,"status":"failed","questions":[],"plan_issues":[],"evidence":[{"cmd":"false","exit_code":1,"output_tail":""}]}' "$base" >"$TMP/fl2.json"
python3 "$A" lint "$TMP/fl2.json" >"$O" 2>&1; [ $? -eq 0 ] && ok "lint: failed with evidence passes" || bad "lint: failed with evidence"

echo
echo "agent_report: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]
