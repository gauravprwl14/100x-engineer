#!/usr/bin/env bash
# Regression suite for `autopilot audit`, `skip`, `flag` and the Needs you block of `show`:
# each step the run's size requires is ok (its evidence is in the log or a Bash, Agent or
# Skill call of the run's transcripts), excused (skip), unknown (its flag never set) or
# skipped (exit 1); text, tool results and other runs' sessions never count; output never
# carries transcript text; unknown ids exit 2 and write nothing. Also the AP-DONE text and
# the drift check between the skill's steps 2, 3 and 6 and scripts/data/autopilot_steps.json.
# Fixtures: tests/fixtures/autopilot_audit/. Never touches the real home.
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
FX="$ROOT/tests/fixtures/autopilot_audit"
TMP="$(mktemp -d)"; OUT="$(mktemp -d)"; trap 'rm -rf "$TMP" "$OUT"' EXIT
AP="$ROOT/scripts/autopilot.py"
export HOME="$TMP/home"; mkdir -p "$HOME"
export GIT_CEILING_DIRECTORIES="$TMP"
PASS=0; FAIL=0
ok()   { PASS=$((PASS+1)); printf '  ok   %-72s\n' "$1"; }
bad()  { FAIL=$((FAIL+1)); printf '  FAIL %-72s\n' "$1"; cat "$OUT/c.out" "$OUT/c.err" 2>/dev/null | sed 's/^/       /' | head -12; }
rc_is(){ [ "$2" -eq "$1" ] && ok "$3" || bad "$3 (exit exp=$1 got=$2)"; }
has()  { grep -qE -- "$1" "${2:-$OUT/c.out}" && ok "has: $1" || bad "missing: $1"; }
no()   { grep -qE -- "$1" "${2:-$OUT/c.out}" && bad "false positive: $1" || ok "absent: $1"; }
sum_of(){ [ -e "$1" ] && cksum < "$1" || echo absent; }
# status <step> <status>: the audit line for the step carries that status.
status(){ has "^$2 +$1 "; }

ap() { ( cd "$TMP" && python3 "$AP" "$@" ) >"$OUT/c.out" 2>"$OUT/c.err"; }
# use <name>: a fresh copy of the fixture log, so flags and skips stay in their section.
use() { export HUNDREDX_AUTOPILOT_DIR="$TMP/logs/$1"; LOG="$HUNDREDX_AUTOPILOT_DIR/log.jsonl"
        mkdir -p "$HUNDREDX_AUTOPILOT_DIR"; cp "$FX/log.jsonl" "$LOG"; }
refused() { local label="$1" before; shift; before="$(sum_of "$LOG")"; ap "$@"; local rc=$?
            rc_is 2 "$rc" "$label: exit 2"
            [ "$(sum_of "$LOG")" = "$before" ] && ok "$label: nothing written" || bad "$label: log changed"; }

FULL=AP-20260601-090000-f001; PART=AP-20260601-090000-f002; SPLIT=AP-20260601-090000-f003
SMALL=AP-20260601-090000-f004; NOSIZE=AP-20260601-090000-f005; LARGE=AP-20260601-090000-f006
FIND=AP-20260601-090000-f007; TWOWAY=AP-20260601-090000-f008
QADECIDED=AP-20260601-090000-f009; ASKED=AP-20260601-090000-f010

echo "== autopilot-audit/AC-2: every required step ran -> all ok, exit 0"
use full
ap flag --run "$FULL" users-see; rc_is 0 $? "flag users-see exits 0"
ap flag --run "$FULL" deploy; rc_is 0 $? "flag deploy exits 0"
ap audit --run "$FULL" --transcript "$FX/full-m.jsonl"; rc_is 0 $? "audit of a complete run exits 0"
for s in decide-trace learn-relevant release-rollout size code-reviewer security-reviewer qa-engineer agent-report-lint verified decide-new; do
  status "$s" ok
done
no "^(skipped|unknown|excused) "
has "audit: 10 ok, 0 skipped, 0 excused, 0 unknown"
has "^ok +code-reviewer +\(step 3\) via Agent code-reviewer$"
has "^ok +size +\(step 3\) via log AP-TIER-M$"
no "solution-architect|plan-dag-lint|replay"
use security
ap audit --run "$PART" --transcript "$FX/partial-m.jsonl"
has "^unknown +security-reviewer +\(step 3\) flag security-surface not set$"
ap flag --run "$PART" security-surface
ap audit --run "$PART" --transcript "$FX/partial-m.jsonl"
status security-reviewer skipped

echo "== autopilot-audit/AC-1, autopilot-audit/AC-3: skipped steps, one line each, exit 1"
use part
ap flag --run "$PART" users-see; ap flag --run "$PART" deploy
ap audit --run "$PART" --transcript "$FX/partial-m.jsonl"; rc_is 1 $? "audit with skipped steps exits 1"
for s in decide-trace learn-relevant agent-report-lint decide-new; do status "$s" skipped; done
for s in release-rollout size code-reviewer qa-engineer verified; do status "$s" ok; done
[ "$(grep -cE '^(ok|skipped|excused|unknown) ' "$OUT/c.out")" = 10 ] && ok "one line per required step (10)" \
  || bad "line count $(grep -cE '^(ok|skipped|excused|unknown) ' "$OUT/c.out")"
# The fixture's decoys: commands in user text, tool results and assistant prose, a non-assistant
# record, an echo of the words, malformed lines, and a longer agent name; none counts.
no "UNIQUE-TRANSCRIPT-MARKER"
no "brief|please run|Next I would"
ap audit --run "$PART" --transcript "$FX/partial-m.jsonl" --json; rc_is 1 $? "audit --json exits 1 too"
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); s={r["id"]:r["status"] for r in d["steps"]}; sys.exit(0 if s["decide-trace"]=="skipped" and s["code-reviewer"]=="ok" and d["counts"]["skipped"]==4 and d["size"]=="AP-TIER-M" else 1)' "$OUT/c.out" \
  && ok "--json: statuses, counts and size" || bad "--json content"
no "UNIQUE-TRANSCRIPT-MARKER"

echo "== autopilot-audit/AC-4: a deliberate skip is excused, exit 0"
for s in decide-trace learn-relevant agent-report-lint decide-new; do
  ap skip --run "$PART" --step "$s" --why "covered by the earlier run"; rc_is 0 $? "skip $s exits 0"
done
ap audit --run "$PART" --transcript "$FX/partial-m.jsonl"; rc_is 0 $? "every skipped step excused: exit 0"
status decide-trace excused
has "^excused +decide-new +\(step 6\) why: covered by the earlier run$"
has "audit: 5 ok, 0 skipped, 4 excused, 1 unknown"
python3 -c 'import json,sys; r=[json.loads(l) for l in open(sys.argv[1])]; sys.exit(0 if sum(1 for x in r if x["type"]=="skip")==4 and sum(1 for x in r if x["type"]=="flag")==2 else 1)' "$LOG" \
  && ok "skip and flag records are in the run log" || bad "skip/flag records missing"

echo "== autopilot-audit/AC-5: a flag never set leaves its step unknown, exit 0"
use small
ap audit --run "$SMALL" --transcript "$FX/small.jsonl"; rc_is 0 $? "unknown only: exit 0"
has "^unknown +release-rollout +\(step 2\) flag deploy not set$"
status decide-trace ok; status size ok
no "^ok +release-rollout"
no "decide-new"
use full
ap audit --run "$FULL" --transcript "$FX/full-m.jsonl"
status qa-engineer ok
has "^ok +release-rollout"
use part
ap audit --run "$PART" --transcript "$FX/partial-m.jsonl"
status qa-engineer ok
ap flag --run "$PART" deploy; ap audit --run "$PART" --transcript "$FX/small.jsonl"
status release-rollout skipped
has "^unknown +qa-engineer +\(step 3\) flag users-see not set$"

echo "== autopilot-audit/AC-6: evidence split across two transcripts"
use split
ap flag --run "$SPLIT" users-see; ap flag --run "$SPLIT" deploy
ap audit --run "$SPLIT" --transcript "$FX/split-a.jsonl" --transcript "$FX/split-b.jsonl"; rc_is 0 $? "both files: exit 0"
has "audit: 10 ok, 0 skipped, 0 excused, 0 unknown"
ap audit --run "$SPLIT" --transcript "$FX/split-a.jsonl"; rc_is 1 $? "first file alone: exit 1"
status decide-trace ok; status code-reviewer skipped
ap audit --run "$SPLIT" --transcript "$FX/split-b.jsonl"; rc_is 1 $? "second file alone: exit 1"
status decide-trace skipped; status code-reviewer ok

echo "== transcripts are found by run id under ~/.claude and ~/.cc-1"
use find
mkdir -p "$HOME/.claude" "$HOME/.cc-1"
cp -R "$FX/home/claude/projects" "$HOME/.claude/"; cp -R "$FX/home/cc-1/projects" "$HOME/.cc-1/"
touch -t 202601010000 "$HOME/.claude/projects/proj-one/before-run.jsonl"
ap audit --run "$FIND"; rc_is 1 $? "found sessions audited (decide-new skipped)"
status decide-trace ok
status learn-relevant ok
status decide-new skipped
has "^unknown +release-rollout"
ap audit --run "$FIND" --transcript "$FX/small.jsonl"
status decide-trace ok; status learn-relevant ok
# A found session deleted or unreadable between the scan and the read: one warning each,
# the rest still audited, never exit 2.
for cmd in audit show; do
  ( cd "$TMP" && python3 - "$ROOT/scripts" "$cmd" "$FIND" "$HOME/.claude/projects/proj-one" <<'PY' ) >"$OUT/c.out" 2>"$OUT/c.err"
import os, pathlib, sys
sys.path.insert(0, sys.argv[1])
import autopilot
found = autopilot.run_transcripts
folder = pathlib.Path(sys.argv[4])
locked = folder / "locked.jsonl"
locked.write_text("{}\n")
os.chmod(locked, 0)
autopilot.run_transcripts = lambda run: found(run) + [folder / "deleted.jsonl", locked]
sys.exit(autopilot.main([sys.argv[2], "--run", sys.argv[3]]))
PY
  rc=$?
  [ "$rc" -ne 2 ] && ok "$cmd: unreadable found sessions do not exit 2 (got $rc)" || bad "$cmd: exit 2 on an unreadable session"
  [ "$(grep -c 'skipped transcript' "$OUT/c.err")" = 2 ] && ok "  one warning per unreadable session (2)" \
    || bad "  warnings: $(grep -c 'skipped transcript' "$OUT/c.err")"
  if [ "$cmd" = audit ]; then status decide-trace ok; status learn-relevant ok; fi
  rm -f "$HOME/.claude/projects/proj-one/locked.jsonl"
done
rm -rf "$HOME/.claude" "$HOME/.cc-1"
ap audit --run "$FIND"; rc_is 1 $? "no session folder: audited from the log alone"
status decide-trace skipped; status size ok

echo "== autopilot-audit/AC-7: no size logged -> size skipped, only every-size steps"
use nosize
ap audit --run "$NOSIZE" --transcript "$FX/no-size.jsonl"; rc_is 1 $? "no AP-TIER decision: exit 1"
status size skipped
has "size: none logged"
status decide-trace ok; status decide-new ok
no "code-reviewer|qa-engineer|agent-report-lint|solution-architect"

echo "== decide-new is owed for a one-way decision or an answered ask, not a two-way choice"
use decide
ap audit --run "$TWOWAY" --transcript "$FX/small.jsonl"; rc_is 0 $? "only AP-DEC-2W logged: exit 0"
no "decide-new"
ap audit --run "$SMALL" --transcript "$FX/small.jsonl"; no "decide-new"
ap audit --run "$NOSIZE" --transcript "$FX/small.jsonl"; status decide-new skipped
ap audit --run "$FIND" --transcript "$FX/small.jsonl"; status decide-new skipped
ap audit --run "$ASKED" --transcript "$FX/small.jsonl"; status decide-new skipped
has "audit: 3 ok, 1 skipped"
python3 -c 'import json,sys; r=[json.loads(l) for l in open(sys.argv[1])]; sys.exit(0 if any(x.get("run")==sys.argv[2] and x.get("rule")=="AP-DEC-1W" for x in r) and any(x.get("run")==sys.argv[3] and x.get("kind")=="ask" and x.get("rule")!="AP-DEC-1W" for x in r) else 1)' "$LOG" "$NOSIZE" "$FIND" \
  && ok "  fixtures: one run owes it by AP-DEC-1W, one by an ask" || bad "  fixture rules"

echo "== a typed slash command counts as running the skill; a mention does not"
use slash
ap flag --run "$SMALL" deploy
ap audit --run "$SMALL" --transcript "$FX/slash-plugin.jsonl"
has "^ok +release-rollout +\(step 2\) via Skill release-rollout$"
ap audit --run "$SMALL" --transcript "$FX/slash-bare.jsonl"; status release-rollout ok
ap audit --run "$SMALL" --transcript "$FX/slash-mentions.jsonl"
status release-rollout skipped
no "command-name|please run"

echo "== reading the release-rollout skill counts as running it"
use read
ap flag --run "$SMALL" deploy
ap audit --run "$SMALL" --transcript "$FX/read-skill.jsonl"
has "^ok +release-rollout +\(step 2\) via Read skills/release-rollout/SKILL.md$"
ap audit --run "$SMALL" --transcript "$FX/read-other.jsonl"
status release-rollout skipped

echo "== a Bash step counts only where the tool runs"
use commands
ap audit --run "$NOSIZE" --transcript "$FX/commands-mentioned.jsonl"; rc_is 1 $? "mentions, help and heredocs only: exit 1"
for s in decide-trace learn-relevant decide-new; do status "$s" skipped; done
ap audit --run "$NOSIZE" --transcript "$FX/commands-run.jsonl"
for s in decide-trace learn-relevant decide-new; do status "$s" ok; done
python3 - "$ROOT/scripts" <<'PY' && ok "invocations: command position, prefixes and loops" || bad "invocations"
import sys
sys.path.insert(0, sys.argv[1])
from autopilot import tool_invocations as inv
cases = {
    "100x decide trace a": ["decide trace a"],
    "for f in a; do 100x decide trace $f; done": ["decide trace $f"],
    "if true; then python3 -I scripts/learn.py relevant x; fi": ["learn relevant x"],
    'python3 "$(100x root)/scripts/decide.py" trace a': ["decide trace a", "root"],
    'echo "$t: $(command 100x verified --name t -- bash t.sh | tail -1)"': ["verified --name t -- bash t.sh"],
    'echo "it\'s $(echo "$(100x learn relevant x)")"': ["learn relevant x"],
    "echo '$(100x verified -- bash t.sh)'": [],
    'echo "\\$(100x verified -- bash t.sh)"': [],
    'echo "100x verified -- bash t.sh"': [],
    "env A=1 100x verified -- bash t.sh": ["verified -- bash t.sh"],
    "ls | grep decide.py": [],
    "100x": [],
    "echo 'unbalanced": [],
}
bad = {c: inv(c) for c, want in cases.items() if inv(c) != want}
sys.exit(f"{bad}" if bad else 0)
PY

echo "== only the run's part of a session counts"
use window
ap audit --run "$SMALL" --transcript "$FX/before-run.jsonl"
status decide-trace skipped
status learn-relevant ok
ap audit --run "$FIND" --transcript "$FX/two-runs.jsonl"
status decide-trace ok
status learn-relevant skipped
status decide-new skipped
ap audit --run "$TWOWAY" --transcript "$FX/two-runs.jsonl"
status decide-trace skipped
status learn-relevant ok
ap audit --run "$NOSIZE" --transcript "$FX/two-runs.jsonl"
status decide-trace ok
status decide-new ok

echo "== a logged AP-QA decision settles the qa-engineer step without its flag"
use qa
ap audit --run "$QADECIDED" --transcript "$FX/small.jsonl"
has "^ok +qa-engineer +\(step 3\) via log AP-QA$"
ap audit --run "$PART" --transcript "$FX/small.jsonl"
has "^unknown +qa-engineer +\(step 3\) flag users-see not set$"
ap flag --run "$QADECIDED" users-see
ap audit --run "$QADECIDED" --transcript "$FX/small.jsonl"; rc_is 1 $? "users see it: AP-QA alone no longer clears QA"
status qa-engineer skipped
ap audit --run "$QADECIDED" --transcript "$FX/full-m.jsonl"
has "^ok +qa-engineer +\(step 3\) via Agent qa-engineer$"
ap skip --run "$QADECIDED" --step qa-engineer --why "covered by a manual pass"
ap audit --run "$QADECIDED" --transcript "$FX/small.jsonl"
status qa-engineer excused

echo "== size L: plan, architect, replay; Task and script forms count"
use large
ap audit --run "$LARGE" --transcript "$FX/large.jsonl"; rc_is 0 $? "complete L run: exit 0"
for s in decide-trace learn-relevant size orchestrate plan-feature plan-dag-lint solution-architect code-reviewer agent-report-lint replay; do
  status "$s" ok
done
for s in requirements-analyst security-reviewer qa-engineer release-rollout; do status "$s" unknown; done
no "verified|decide-new"

echo "== autopilot-audit/AC-8: unknown run, step or flag exits 2 and writes nothing"
use guards
refused "audit of an unknown run" audit --run AP-20200101-000000-dead --transcript "$FX/small.jsonl"
refused "skip in an unknown run" skip --run AP-20200101-000000-dead --step size --why x
refused "flag in an unknown run" flag --run AP-20200101-000000-dead users-see
refused "skip of an unknown step" skip --run "$SMALL" --step no-such-step --why x
has "valid ids: decide-trace" "$OUT/c.err"
refused "an unknown flag" flag --run "$SMALL" no-such-flag
has "valid names: deploy" "$OUT/c.err"
refused "a missing transcript file" audit --run "$SMALL" --transcript "$TMP/nope.jsonl"
refused "skip with no --why" skip --run "$SMALL" --step size
refused "skip with a blank --why" skip --run "$SMALL" --step size --why "  "
refused "a secret in --why" skip --run "$SMALL" --step size --why "token ghp_abcdefghijklmnopqrstuvwxyz0123"
has "not logged: looks like a secret or personal data" "$OUT/c.err"
L301="$(printf 'a%.0s' $(seq 301))"
refused "a 301-character --why" skip --run "$SMALL" --step size --why "$L301"
refused "audit with no --run" audit --transcript "$FX/small.jsonl"
rm -rf "$HUNDREDX_AUTOPILOT_DIR"
ap skip --run "$SMALL" --step size --why x; rc_is 2 $? "skip with no log yet: exit 2"
[ ! -e "$HUNDREDX_AUTOPILOT_DIR" ] && ok "  and no log folder is created" || bad "  a log folder was created"

echo "== autopilot-audit/AC-9: show lists skipped and unknown steps under Needs you"
use show
ap show --run "$PART" --transcript "$FX/partial-m.jsonl"; rc_is 0 $? "show exits 0"
has "^Needs you"
for s in decide-trace learn-relevant agent-report-lint decide-new; do has "^  skipped +$s "; done
no "^  ok "
ap show --run "$PART" --transcript "$FX/small.jsonl"
for s in code-reviewer decide-new; do has "^  skipped +$s "; done
has "^  unknown +release-rollout +\(step 2\) flag deploy not set$"
has "^  unknown +qa-engineer +\(step 3\) flag users-see not set$"
no "^  (ok|skipped) +decide-trace"
ap flag --run "$FULL" users-see; ap flag --run "$FULL" deploy
ap show --run "$FULL" --transcript "$FX/full-m.jsonl"; rc_is 0 $? "show of a complete run exits 0"
no "Needs you"
has "size: AP-TIER-M"
ap show --run "$PART" --transcript "$TMP/no-such.jsonl"; rc_is 0 $? "show with an unreadable transcript still exits 0"
has "decisions: 2"; no "Needs you"
grep -q "steps not audited: cannot read transcript" "$OUT/c.err" && ok "  and warns that the steps were not audited" || bad "  no warning"
ap show --run "$PART" --transcript "$TMP/no-such.jsonl" --json; rc_is 0 $? "show --json too"
python3 -c 'import json,sys; sys.exit(0 if json.load(open(sys.argv[1]))["audit"] is None else 1)' "$OUT/c.out" && ok "  audit is null" || bad "  audit key"
ap show --run "$PART" --transcript "$FX/partial-m.jsonl" --json
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); sys.exit(0 if d["audit"]["counts"]["skipped"]==4 and d["counts"]["decisions"]==2 else 1)' "$OUT/c.out" \
  && ok "show --json carries the audit beside the existing keys" || bad "show --json audit key"

echo "== autopilot-audit/AC-10: AP-DONE needs an audit with no skipped step"
python3 - "$ROOT/scripts/data/autopilot_rules.json" <<'PY' && ok "AP-DONE names the audit" || bad "AP-DONE text"
import json, sys
rule = [r for r in json.load(open(sys.argv[1]))["rules"] if r["id"] == "AP-DONE"][0]
sys.exit(0 if "`100x autopilot audit` reports no skipped step" in rule["do"] else 1)
PY

echo "== autopilot-audit/AC-11: the skill's steps 2, 3 and 6 and the steps file cannot drift"
# drift <SKILL.md> <steps.json>: prints one line per disagreement, exit 1 when any.
drift() {
  python3 - "$ROOT" "$1" "$2" >"$OUT/c.out" 2>&1 <<'PY'
import json, pathlib, re, sys
sys.path.insert(0, sys.argv[1] + "/scripts")
from autopilot import tool_invocations
root, skill, steps_file = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), pathlib.Path(sys.argv[3])
GOVERNED = ("2", "3", "6")
proc = skill.read_text().split("## Procedure", 1)[1].split("\n## ", 1)[0]
sections, current = {}, None
for line in proc.splitlines():
    m = re.match(r"^(\d+)\. ", line)
    if m:
        current = m.group(1)
    if current:
        sections[current] = sections.get(current, "") + line + "\n"
agents = sorted(p.stem for p in (root / "agents").glob("*.md"))
skills = {p.parent.name for p in (root / "skills").glob("*/SKILL.md")}
steps = json.loads(steps_file.read_text())["steps"]
def spans(text):
    return [" ".join(span.split()) for span in re.findall(r"`([^`]+)`", text)]
def word(name, text):
    return re.search(r"(?<![\w-])" + re.escape(name) + r"(?![\w-])", text)
def names(entry, text):
    if "bash" in entry:
        return any(re.search(entry["bash"], i) for s in spans(text) for i in tool_invocations(s))
    if "agent" in entry:
        return bool(word(entry["agent"], text))
    if "skill" in entry:
        return entry["skill"] in spans(text)
    return "log_rule" in entry and entry["log_rule"] in text
errs = []
for n in GOVERNED:
    text = sections.get(n, "")
    rows = [s for s in steps if s["skill_step"] == n]
    for cmd in spans(text):
        if cmd.startswith("100x ") and not cmd.startswith("100x autopilot") and not any(
                "bash" in e and re.search(e["bash"], i) for i in tool_invocations(cmd)
                for s in rows for e in s["evidence"]):
            errs.append(f"step {n} names `{cmd}` with no row in the steps file")
    for name in agents:
        if word(name, text) and not any(e.get("agent") == name for s in rows for e in s["evidence"]):
            errs.append(f"step {n} names agent {name} with no row in the steps file")
    for span in spans(text):
        if span in skills and not any(e.get("skill") == span for s in rows for e in s["evidence"]):
            errs.append(f"step {n} names skill {span} with no row in the steps file")
for s in steps:
    text = sections.get(s["skill_step"], "") if s["skill_step"] in GOVERNED else ""
    if not any(names(e, text) for e in s["evidence"]):
        errs.append(f"row {s['id']} names a step that skill step {s['skill_step']} does not")

# Agent rows: their sizes and condition must be what the skill's size table and prose in
# step 3, and the rules that name the agent, say. A clause is (sizes, text).
CONDITIONS = {"users-see": r"\busers see\b", "vague-goal": r"\bvague goal\b",
              "security-surface": r"\bauth, input\b"}
def split_clauses(text):
    return [c for c in re.split(r";|\.\s", " ".join(text.split())) if c.strip()]
contexts, prose = [], []
for line in sections.get("3", "").splitlines():
    row = re.match(r"^\s*\| AP-TIER-([SML]) \|(.*)$", line)
    if row:
        contexts += [({row.group(1)}, c) for cell in row.group(2).split("|") for c in split_clauses(cell)]
    else:
        prose.append(line)
contexts += [(set(re.findall(r"\bat ([SML])\b", c)), c) for c in split_clauses("\n".join(prose))]
for rule in json.loads((root / "scripts/data/autopilot_rules.json").read_text())["rules"]:
    sizes = {rule["id"][-1]} if rule["id"].startswith("AP-TIER-") else set()
    for pair in re.findall(r"\b([SML])(?: or ([SML]))? tier", rule.get("when", "")):
        sizes |= {x for x in pair if x}
    contexts += [(sizes, rule.get("when", "") + " " + c) for c in split_clauses(rule.get("do", ""))]
for s in steps:
    for agent in [e["agent"] for e in s["evidence"] if "agent" in e]:
        mine = [(z, c) for z, c in contexts if word(agent, c)]
        sizes = set().union(*[z for z, _ in mine]) if mine else set()
        conds = {f for f, rx in CONDITIONS.items() for _, c in mine if re.search(rx, c)}
        if sizes != set(s["tiers"]):
            errs.append(f"row {s['id']} tiers {sorted(s['tiers'])} but the skill and rules say {sorted(sizes)}")
        want = conds.pop() if len(conds) == 1 else "always" if not conds else sorted(conds)
        if want != s["when"]:
            errs.append(f"row {s['id']} when {s['when']!r} but the skill and rules say {want!r}")
print("\n".join(errs) or "no drift")
sys.exit(1 if errs else 0)
PY
}
SK="$ROOT/skills/autopilot/SKILL.md"; ST="$ROOT/scripts/data/autopilot_steps.json"
drift "$SK" "$ST"; rc_is 0 $? "the shipped skill and steps file agree"
has "no drift"
python3 -c 'import json,sys; ids=[s["id"] for s in json.load(open(sys.argv[1]))["steps"]]; sys.exit(0 if len(ids)>=12 else 1)' "$ST" \
  && ok "the steps file is not empty (12+ rows)" || bad "steps file shrank"
M="$TMP/mut"; mkdir -p "$M"
sed 's/`100x learn relevant <path>`/`100x learn relevant <path>`, `100x repo_map <repo>`/' "$SK" > "$M/a.md"
drift "$M/a.md" "$ST"; rc_is 1 $? "a new command in step 2 with no row fails"
has "step 2 names \`100x repo_map <repo>\` with no row"
sed 's/   re-run the brief.s verify commands yourself/   ask independent-verifier, then re-run the verify commands yourself/' "$SK" > "$M/b.md"
grep -q independent-verifier "$M/b.md" && ok "  mutation b applied" || bad "  mutation b did not apply"
drift "$M/b.md" "$ST"; rc_is 1 $? "a new agent in step 6 with no row fails"
has "step 6 names agent independent-verifier"
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); d["steps"]=[s for s in d["steps"] if s["id"]!="decide-trace"]; json.dump(d,open(sys.argv[2],"w"))' "$ST" "$M/c.json"
drift "$SK" "$M/c.json"; rc_is 1 $? "a step with its row deleted fails"
has "step 2 names \`100x decide trace <path>\` with no row"
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); d["steps"].append({"id":"mapper","skill_step":"3","tiers":["L"],"when":"always","evidence":[{"agent":"comprehension-mapper"}]}); json.dump(d,open(sys.argv[2],"w"))' "$ST" "$M/d.json"
drift "$SK" "$M/d.json"; rc_is 1 $? "a row the skill does not name fails"
has "row mapper names a step that skill step 3 does not"
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); [s.update(skill_step="6") for s in d["steps"] if s["id"]=="learn-relevant"]; json.dump(d,open(sys.argv[2],"w"))' "$ST" "$M/e.json"
drift "$SK" "$M/e.json"; rc_is 1 $? "a row under the wrong skill step fails"
has "row learn-relevant names a step that skill step 6 does not"
sed 's/read the `release-rollout` skill before planning/plan/' "$SK" > "$M/f.md"
grep -q release-rollout "$M/f.md" && bad "  mutation f did not apply" || ok "  mutation f applied"
drift "$M/f.md" "$ST"; rc_is 1 $? "a step dropped from the skill fails"
has "row release-rollout names a step"
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); [s.update(tiers=["L"]) for s in d["steps"] if s["id"]=="code-reviewer"]; json.dump(d,open(sys.argv[2],"w"))' "$ST" "$M/g.json"
drift "$SK" "$M/g.json"; rc_is 1 $? "an agent row with the wrong sizes fails"
has "row code-reviewer tiers \['L'\] but the skill and rules say \['L', 'M'\]"
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); [s.update(when="always") for s in d["steps"] if s["id"]=="qa-engineer"]; json.dump(d,open(sys.argv[2],"w"))' "$ST" "$M/h.json"
drift "$SK" "$M/h.json"; rc_is 1 $? "an agent row with the wrong condition fails"
has "row qa-engineer when 'always' but the skill and rules say 'users-see'"
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); [s.update(tiers=["L"]) for s in d["steps"] if s["id"]=="security-reviewer"]; json.dump(d,open(sys.argv[2],"w"))' "$ST" "$M/i.json"
drift "$SK" "$M/i.json"; rc_is 1 $? "security-reviewer limited to L fails (AP-REVIEW names M)"
sed 's/A vague goal at L/A goal at L/' "$SK" > "$M/j.md"
grep -q "A vague goal" "$M/j.md" && bad "  mutation j did not apply" || ok "  mutation j applied"
drift "$M/j.md" "$ST"; rc_is 1 $? "a skill that drops the vague-goal condition fails"
has "row requirements-analyst when 'vague-goal' but the skill and rules say 'always'"

echo "== the steps file is checked on load"
python3 - "$ROOT/scripts" "$ST" "$M" <<'PY' && ok "malformed rows are refused, never skipped" || bad "a malformed steps file was accepted"
import json, sys
sys.path.insert(0, sys.argv[1])
import autopilot
good = json.load(open(sys.argv[2]))
autopilot.load_steps(sys.argv[2])
bad_rows = [{"tiers": ["X"]}, {"when": "nobody-set-this"}, {"evidence": []},
            {"evidence": [{"bash": "("}]}, {"evidence": [{"grep": "x"}]},
            {"evidence": [{"log_rule": "AP-QA", "unless": "no-such-flag"}]},
            {"evidence": [{"unless": "users-see"}]}]
for i, change in enumerate(bad_rows):
    doc = json.loads(json.dumps(good)); doc["steps"][0].update(change)
    path = f"{sys.argv[3]}/bad{i}.json"; json.dump(doc, open(path, "w"))
    try:
        autopilot.load_steps(path)
    except autopilot.AutopilotError:
        continue
    sys.exit(f"accepted {change}")
rules = {r["id"] for r in autopilot.load_rules()}
for step in good["steps"]:
    for entry in step["evidence"]:
        if "log_rule" in entry and entry["log_rule"] not in rules:
            sys.exit(f"{step['id']}: unknown rule {entry['log_rule']}")
PY

echo "== the real home is untouched"
[ ! -e "$HOME/.config/100x/autopilot" ] && ok "no log under the temp HOME default" || bad "wrote to the HOME default"

echo
echo "autopilot audit: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]
