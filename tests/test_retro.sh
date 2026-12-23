#!/usr/bin/env bash
# Regression suite for scripts/retro.py: every metric comes out at the value a synthetic
# transcript set was built to give; a resumed copy of a session is counted once; a clean
# transcript set has zero corrections and no verdict; a change event is judged worked only
# when its target improved and no guard worsened, "not yet" when it did not and "too early"
# when the weeks are not over; cohorts under 10 sessions are labelled indicative; and no
# prompt, tool result, command or subagent description ever reaches an output or a file.
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TMP="$(mktemp -d)"; OUT="$(mktemp -d)"; trap 'chmod -R u+rw "$TMP" 2>/dev/null; rm -rf "$TMP" "$OUT"' EXIT
RETRO="$ROOT/scripts/retro.py"
PASS=0; FAIL=0
ok()   { PASS=$((PASS+1)); printf '  ok   %-70s\n' "$1"; }
bad()  { FAIL=$((FAIL+1)); printf '  FAIL %-70s\n' "$1"; [ -s "$OUT/c.out" ] && sed 's/^/       /' "$OUT/c.out" | head -10; }
rc_is(){ [ "$2" -eq "$1" ] && ok "$3" || bad "$3 (exit exp=$1 got=$2)"; }
has()  { grep -qF -- "$1" "${2:-$OUT/c.out}" && ok "has: $1" || bad "missing: $1"; }
no()   { grep -qF -- "$1" "${2:-$OUT/c.out}" && bad "false positive: $1" || ok "absent: $1"; }
# field <python expression over the parsed --json output `d`> <expected>
field(){ local got; got="$(python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); v=eval(sys.argv[2]); print(", ".join(map(str, v)) if isinstance(v, tuple) else v)' "$OUT/c.out" "$1" 2>&1)"
         [ "$got" = "$2" ] && ok "$1 = $2" || bad "$1 (exp=$2 got=$got)"; }

SECRET_KEY="sk-abcdefghijklmnopqrstuvwxyz012345"
SECRET_PAT="ghp_ABCDEFGHIJKLMNOPQRSTUVWX"
PROMPT_MARK="PROMPTMARKER7731"
RESULT_MARK="RESULTMARKER5528"
DESC_MARK="DESCMARKER9904"

# The fixtures are generated, never read from real transcripts.
python3 - "$TMP" "$SECRET_KEY" "$SECRET_PAT" "$PROMPT_MARK" "$RESULT_MARK" "$DESC_MARK" <<'PY'
import json, pathlib, shutil, sys
tmp = pathlib.Path(sys.argv[1])
SECRET_KEY, SECRET_PAT, PROMPT_MARK, RESULT_MARK, DESC_MARK = sys.argv[2:7]


class Writer:
    """One session file; every row carries a timestamp built from day, minute and seconds."""

    def __init__(self, path, day, sec=0):
        self.path, self.day, self.sec, self.minute = path, day, sec, 0
        path.parent.mkdir(parents=True, exist_ok=True)
        self.rows = []

    def ts(self, day=None):
        self.minute += 1
        return f"{day or self.day}T{10 + self.minute // 60:02d}:{self.minute % 60:02d}:{self.sec:02d}Z"

    def add(self, row, day=None):
        self.rows.append({"cwd": "/repo/app", "timestamp": self.ts(day), "isSidechain": False, **row})

    def user(self, text):
        self.add({"type": "user", "message": {"role": "user", "content": text}})

    def result(self, tool_id, error=False, content="fine"):
        block = {"type": "tool_result", "tool_use_id": tool_id, "content": content}
        if error:
            block["is_error"] = True
        self.add({"type": "user", "message": {"role": "user", "content": [block]}})

    def assistant(self, mid, blocks, out=100, cache=5000, usage=True):
        message = {"role": "assistant", "id": mid, "content": blocks}
        if usage:
            message["usage"] = {"output_tokens": out, "cache_read_input_tokens": cache}
        self.add({"type": "assistant", "message": message})

    def tool(self, mid, tool_id, name, **inp):
        self.assistant(mid, [{"type": "tool_use", "id": tool_id, "name": name, "input": inp}])

    def text(self, mid, text):
        self.assistant(mid, [{"type": "text", "text": text}])

    def write(self, junk=False):
        with self.path.open("w") as fh:
            for row in self.rows:
                fh.write(json.dumps(row) + "\n")
            if junk:
                fh.write("not json at all\n{\"type\": \"user\", \"message\": {\n[1, 2]\n")


def session(i, root):
    """One session built to the counts asserted in the shell: 7 typed prompts (6 follow-ups,
    2 corrections, 1 explanation, 1 re-ask), 2 commits (1 fresh), 2 re-check lines (1 a
    change), 1 tool error, 1 compaction, and one accepted and one rejected recommendation."""
    w = Writer(root / "-repo-app" / f"{i:08d}-0000-0000-0000-000000000000.jsonl",
               f"2026-11-{2 + i % 10:02d}", sec=i)
    m = lambda n: f"m{n}-{i}"
    if i < 10:
        w.user("<command-message>flow</command-message>\n<command-name>/demo:flow</command-name>")
    w.user("build the export")
    w.assistant(m(1), [{"type": "text", "text": "Two options: I recommend approach A."}], out=10)
    w.assistant(m(1), [{"type": "text", "text": "Two options: I recommend approach A."}], out=100)
    w.user("go ahead")
    w.add({"type": "user", "isMeta": True, "message": {"role": "user", "content": "injected caveat text"}})
    blocks = [{"type": "tool_use", "id": f"e{i}", "name": "Edit", "input": {"file_path": "/x"}}]
    if i < 10:
        blocks.append({"type": "tool_use", "id": f"s{i}", "name": "Skill", "input": {"skill": "bigskill"}})
    if i < 5:
        blocks.append({"type": "tool_use", "id": f"d{i}", "name": "Skill", "input": {"skill": "demo-skill"}})
    if i == 0:
        blocks.append({"type": "tool_use", "id": "leak", "name": "Skill", "input": {"skill": f"leaky-{SECRET_PAT}"}})
    w.assistant(m(2), blocks)
    w.result(f"e{i}")
    w.tool(m(3), f"t{i}", "Bash", command="pytest -q")
    w.result(f"t{i}", error=True, content=f"{RESULT_MARK} {SECRET_KEY}")
    w.tool(m(4), f"c{i}", "Bash", command=f"git commit -m done {SECRET_PAT}")
    w.result(f"c{i}")
    w.tool(m(5), f"f{i}", "Edit", file_path="/y")
    w.tool(m(6), f"k{i}", "Bash", command="git commit -am more")
    w.tool(m(7), f"a{i}", "Agent", subagent_type="reviewer-x", prompt=RESULT_MARK)
    w.result(f"a{i}")
    w.text(m(8), "Re-check: no changes — verified x (a.py:1)")
    w.text(m(9), "Re-check: fixed the null case")
    w.user("no, revert it")
    w.user("can you explain the flow with an example")
    w.user("did you run the tests? i asked earlier")
    w.text(m(10), "Alternatively, I suggest a new table.")
    w.user("no, can't we reuse the orders table")
    w.user(f"ok thanks {PROMPT_MARK} {SECRET_KEY} someone@corp.test")
    w.add({"type": "system", "subtype": "compact_boundary", "uuid": f"compact-{i}"})
    if i < 4:
        w.add({"type": "assistant", "message": {"role": "assistant", "id": f"long{i}",
               "content": [{"type": "text", "text": "done"}]}}, day="2026-11-20")
    w.write(junk=(i == 1))
    if i < 3:
        folder = w.path.parent / w.path.stem / "subagents"
        folder.mkdir(parents=True)
        (folder / f"agent-{i}.meta.json").write_text(json.dumps(
            {"agentType": "reviewer-x", "toolUseId": f"a{i}", "description": DESC_MARK}))
        sub = Writer(folder / f"agent-{i}.jsonl", w.day, sec=i)
        sub.add({"type": "assistant", "isSidechain": True, "message": {
            "role": "assistant", "id": "sa", "usage": {"output_tokens": 40, "cache_read_input_tokens": 900},
            "content": [{"type": "tool_use", "id": "x", "name": "Bash", "input": {"command": "ls"}}]}})
        sub.add({"type": "user", "isSidechain": True, "message": {"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": "x", "is_error": True, "content": RESULT_MARK}]}})
        sub.write()


main = tmp / "main"
for i in range(20):
    session(i, main)
# A resumed copy repeats session 0 in another project folder and must add nothing.
resumed = main / "-repo-fork"
resumed.mkdir()
shutil.copy(next((main / "-repo-app").glob("00000000-*.jsonl")), resumed / "99999999-0000-0000-0000-000000000000.jsonl")
# A transcript with no usable timestamp is skipped.
untimed = Writer(main / "-repo-app" / "88888888-0000-0000-0000-000000000000.jsonl", "2026-11-05")
untimed.add({"type": "user", "message": {"role": "user", "content": "no clock here"}})
untimed.rows[0]["timestamp"] = "garbage"
untimed.write()

# A clean set: one session of plain follow-ups, nothing flagged.
clean = Writer(tmp / "clean" / "-repo-app" / "77777777-0000-0000-0000-000000000000.jsonl", "2026-11-05")
for n in range(35):
    clean.user("next step please" if n else "start the report")
    clean.assistant(f"c{n}", [{"type": "text", "text": "Done with that step."}], usage=False)
clean.write()


def weekly(root, fresh_before, fresh_after, corrections_before, corrections_after, after_commits=5):
    """One session per week; 32 prompts, the given number of corrections, 5 commits."""
    weeks = {"2026-09-29": (fresh_before, corrections_before), "2026-10-06": (fresh_before, corrections_before),
             "2026-10-20": (fresh_after, corrections_after), "2026-10-27": (fresh_after, corrections_after)}
    for n, (day, (fresh, corrections)) in enumerate(weeks.items()):
        w = Writer(root / "-repo-app" / f"{n:08d}-1111-0000-0000-000000000000.jsonl", day)
        w.user("start")
        w.assistant(f"big{n}", [{"type": "text", "text": "ok"}], out=2000, cache=100000)
        for k in range(31):
            w.user("no, revert it" if k < corrections else "ok continue")
        for k in range(5 if n < 2 else after_commits):
            if fresh:
                w.tool(f"p{n}{k}", f"p{n}{k}", "Bash", command="pytest -q")
            w.tool(f"g{n}{k}", f"g{n}{k}", "Bash", command="git commit -m x")
        w.write()
        # Two one-prompt sessions that ship, so "prompts per shipped session" has 3 sessions a week.
        for j in (1, 2):
            if n >= 2 and not after_commits:
                continue
            t = Writer(root / "-repo-app" / f"{100 + n * 10 + j:08d}-2222-0000-0000-000000000000.jsonl", day)
            t.user(f"start small shipped task number {j}")
            if fresh:
                t.tool(f"tp{n}{j}", f"tp{n}{j}", "Bash", command="pytest -q")
            t.tool(f"tg{n}{j}", f"tg{n}{j}", "Bash", command="git commit -m x")
            t.write()


weekly(tmp / "worked", True, True, 10, 4)
weekly(tmp / "guard", True, False, 10, 4)
gitadd = Writer(tmp / "gitadd" / "-repo-app" / "88888888-0000-0000-0000-000000000000.jsonl", "2026-11-05")
gitadd.user("start")
for k in range(6):
    gitadd.tool(f"a{k}", f"a{k}", "Bash", command="git add tests/test_x.sh && git commit -m x")
for k in range(6):
    gitadd.tool(f"b{k}", f"b{k}", "Bash", command="pytest -q && git commit -m y")
gitadd.write()
weekly(tmp / "thin", True, True, 10, 4, after_commits=0)
PY

CFG="$TMP/cfg"
retro() { HUNDREDX_RETRO_DIR="$CFG" python3 "$RETRO" "$@" >"$OUT/c.out" 2>"$OUT/c.err"; }
WINDOW=(--since 2026-11-01 --until 2026-11-30)

echo "--- exact values on a fixture with known answers"
retro report "${WINDOW[@]}" --roots "$TMP/main" --json; rc_is 0 $? "report --json exits 0"
cp "$OUT/c.out" "$OUT/main.json"
field "d['sessions'], d['prompts'], d['followups']" "20, 140, 120"
field "d['metrics']['O1']['value'], d['metrics']['O1']['num'], d['metrics']['O1']['den']" "50.0, 20, 40"
field "d['metrics']['O2']['value'], d['metrics']['O2']['num']" "33.3, 40"
field "d['metrics']['O3']['value'], d['metrics']['O3']['num']" "16.7, 20"
field "d['metrics']['O4']['value'], d['metrics']['O4']['num']" "16.7, 20"
field "d['metrics']['R1']['value'], d['metrics']['R1']['num'], d['metrics']['R1']['den']" "50.0, 20, 40"
field "d['metrics']['R2']['value'], d['metrics']['R2']['num'], d['metrics']['R2']['den']" "50.0, 20, 40"
field "d['metrics']['R3']['value'], d['metrics']['R3']['num'], d['metrics']['R3']['den']" "14.7, 20, 136"
field "d['metrics']['E1']['value'], d['metrics']['E1']['den']" "7.0, 20"
field "d['metrics']['E2']['value'], d['metrics']['E2']['num']" "20.0, 28"
field "d['metrics']['E3']['value'], d['metrics']['E3']['num'], d['metrics']['E3']['den']" "50.0, 1000000, 20000"
field "d['metrics']['E4']['value'], d['metrics']['E4']['num']" "14.3, 20"
field "d['metrics']['O2']['status'], d['metrics']['O2']['change'], d['metrics']['O2']['direction']" "ok, None, n/a"
field "d['previous_window']" "['2026-10-02', '2026-10-31']"

echo "--- subagent runs, cohorts and labels"
field "[r['runs'] for r in d['breakdown']['subagents'] if r['unit'] == 'reviewer-x']" "[20]"
field "[r['next_reply'] for r in d['breakdown']['subagents']]" "[{'accept': 0, 'pushback': 20, 'unclear': 0}]"
field "[(r['runs_with_transcript'], r['tool_errors_per_run'], r['output_tokens_per_run'], r['median_seconds']) for r in d['breakdown']['subagents']]" "[(3, 1.0, 40, 60)]"
field "{r['unit']: r['note'] for r in d['breakdown']['skills'] if r['unit'] in ('bigskill', 'demo-skill')}" "{'bigskill': '', 'demo-skill': 'indicative only (cohort under 10 sessions)'}"
field "[r['sessions'] for r in d['breakdown']['skills'] if r['unit'] == 'demo-skill']" "[{'used': 5, 'not used': 15}]"
field "[r['calls_per_100_prompts'] for r in d['breakdown']['skills'] if r['unit'] == 'demo-skill']" "[3.6]"
field "[(r['unit'], r['sessions']['used'], r['note']) for r in d['breakdown']['commands']]" "[('demo:flow', 10, '')]"
field "[r['note'] for r in d['breakdown']['subagents']]" "['indicative only (cohort under 10 sessions)']"

echo "--- text and Markdown views"
retro report "${WINDOW[@]}" --roots "$TMP/main"; rc_is 0 $? "report text exits 0"
cp "$OUT/c.out" "$OUT/main.txt"
has "Management view"; has "First-time acceptance (O1)"; has "Slash-command workflows"
has "next reply is attributed by adjacency"; has "indicative only"
retro report "${WINDOW[@]}" --roots "$TMP/main" --md; rc_is 0 $? "report --md exits 0"
cp "$OUT/c.out" "$OUT/main.md"
has "## Management view"; has "| id | metric |"

echo "--- privacy: nothing typed, returned or run is printed"
for secret in "$SECRET_KEY" "$SECRET_PAT" "$PROMPT_MARK" "$RESULT_MARK" "$DESC_MARK" "someone@corp.test" "git commit -m done"; do
  for f in main.json main.txt main.md; do
    grep -qF -- "$secret" "$OUT/$f" && bad "$f leaked: $secret" || ok "$f does not contain: $secret"
  done
done
has "leaky-[REDACTED]" "$OUT/main.txt"
no "ghp_" "$OUT/main.txt"
retro report "${WINDOW[@]}" --roots "$TMP/main" --out "$OUT/written.md"; rc_is 0 $? "--out writes a file"
grep -qF -- "$PROMPT_MARK" "$OUT/written.md" && bad "--out file leaked a prompt" || ok "--out file holds no prompt"
find "$TMP/main" -newer "$OUT/main.json" -type f | grep -q . && bad "report modified the transcripts" || ok "transcripts untouched"

echo "--- malformed lines, an untimed transcript and a resumed copy change nothing"
retro report "${WINDOW[@]}" --roots "$TMP/main,$TMP/nonexistent" --json; rc_is 0 $? "report exits 0 with junk lines, an untimed file and a missing root"
field "d['sessions'], d['prompts'], d['metrics']['R3']['den']" "20, 140, 136"

echo "--- a clean transcript set: zero corrections, no verdict"
retro report --since 2026-11-01 --until 2026-11-30 --roots "$TMP/clean" --json; rc_is 0 $? "clean report exits 0"
field "d['metrics']['O2']['value'], d['metrics']['O2']['num'], d['followups']" "0.0, 0, 34"
field "d['metrics']['O3']['value'], d['metrics']['O4']['value']" "0.0, 0.0"
field "d['metrics']['O1']['value'], d['metrics']['O1']['status']" "None, n too small"
field "d['metrics']['R1']['status'], d['metrics']['E3']['status']" "n too small, n too small"
field "d['marks']" "[]"
field "d['breakdown']" "{'skills': [], 'commands': [], 'subagents': []}"
retro report --since 2026-01-01 --until 2026-01-07 --roots "$TMP/clean" --json
field "d['metrics']['O2']['status'], d['metrics']['O2']['value']" "too early, None"
TODAY="$(date -u +%Y-%m-%d)"
retro mark "fresh change" --target O2 --date "$TODAY"; rc_is 0 $? "mark exits 0"
retro report --since 2026-11-01 --until 2026-11-30 --roots "$TMP/clean" --json
field "[(m['verdict'], m['target']) for m in d['marks']]" "[('too early', 'O2')]"

echo "--- change events: worked, not yet, guard worsened"
CFG="$TMP/cfg-worked"
retro mark "tightened the brief" --target O2 --date 2026-10-14; rc_is 0 $? "mark O2"
retro mark "unrelated tweak" --target O3 --date 2026-10-14; rc_is 0 $? "mark O3"
retro report --since 2026-11-01 --until 2026-11-30 --roots "$TMP/worked" --json
field "[(m['target'], m['verdict']) for m in d['marks']]" "[('O2', 'worked'), ('O3', 'not yet')]"
field "d['marks'][0]['guards_unmeasured']" "[]"
field "d['marks'][0]['target_values']" "{'before': [32.3, 32.3], 'after': [12.9, 12.9]}"
field "d['marks'][0]['guards_worsened'], d['marks'][0]['causation']" "[], associated with, not caused by"
field "d['marks'][0]['weeks']['before'][0], d['marks'][0]['weeks']['after'][1]" "['2026-09-28', '2026-10-04'], ['2026-10-26', '2026-11-01']"
retro report --since 2026-11-01 --until 2026-11-30 --roots "$TMP/worked"
has "verdict: worked"; has "verdict: not yet"; has "bench: not evaluated"
CFG="$TMP/cfg-guard"
retro mark "tightened the brief" --target O2 --date 2026-10-14
retro report --since 2026-11-01 --until 2026-11-30 --roots "$TMP/guard" --json
field "[(m['verdict'], m['guards_worsened']) for m in d['marks']]" "[('not yet', ['R1'])]"

CFG="$TMP/cfg-thin"
retro mark "tightened the brief" --target O2 --date 2026-10-14
retro report --since 2026-11-01 --until 2026-11-30 --roots "$TMP/thin" --json
field "[(m['verdict'], m['guards_unmeasured']) for m in d['marks']]" "[('inconclusive', ['E1', 'R1'])]"
echo "--- a path handed to git is not a check run; an impossible mark date is ignored"
CFG="$TMP/cfg-gitadd"
retro report --since 2026-11-01 --until 2026-11-30 --roots "$TMP/gitadd" --json
field "d['metrics']['R1']['num'], d['metrics']['R1']['den']" "6, 12"
mkdir -p "$TMP/cfg-baddate"; printf '%s\n' '{"change":"x","target":"O2","date":"2026-13-45"}' > "$TMP/cfg-baddate/marks.jsonl"
CFG="$TMP/cfg-baddate"
retro report --since 2026-11-01 --until 2026-11-30 --roots "$TMP/clean" --json; rc_is 0 $? "a mark with an impossible date does not crash the report"
field "d['marks']" "[]"

echo "--- baseline and the config home"
CFG="$TMP/cfg-base"
retro report "${WINDOW[@]}" --roots "$TMP/main" --save-baseline; rc_is 0 $? "--save-baseline exits 0"
[ -f "$CFG/baseline.json" ] && ok "baseline.json written under the config home" || bad "baseline.json missing"
retro report "${WINDOW[@]}" --roots "$TMP/main" --json
field "d['metrics']['O2']['baseline']['value'], d['baseline_window']" "33.3, ['2026-11-01', '2026-11-30']"
retro mark "the \"quoted\" change $SECRET_KEY and someone@corp.test $(python3 -c 'print("x"*300)')" --target R1 --date 2026-10-14
rc_is 0 $? "mark with a secret and a long text exits 0"
python3 - "$CFG/marks.jsonl" "$SECRET_KEY" > "$OUT/c.out" <<'PY'
import json, os, stat, sys
raw = open(sys.argv[1]).read()
entry = json.loads(raw.splitlines()[0])
print("secret kept" if sys.argv[2] in raw or "someone@corp.test" in raw else "secret redacted")
print("length", len(entry["change"]))
print("mode", oct(stat.S_IMODE(os.stat(sys.argv[1]).st_mode)))
PY
has "secret redacted"; has "length 160"; has "mode 0o600"
retro mark "no target"; rc_is 2 $? "mark without --target is refused"
retro mark "bad date" --target O1 --date 2026-13-40; rc_is 2 $? "mark with an impossible date is refused"
retro mark "bad target" --target ZZ; rc_is 2 $? "mark with an unknown metric is refused"
retro mark "   " --target O1; rc_is 2 $? "mark with an empty change is refused"
retro; rc_is 2 $? "no subcommand is refused"
retro report --since 2026-11-30 --until 2026-11-01 --roots "$TMP/main"; rc_is 2 $? "since after until is refused"
retro report --since nope --roots "$TMP/main"; rc_is 2 $? "a malformed date is refused"
retro report "${WINDOW[@]}" --roots "$TMP/nonexistent"; rc_is 2 $? "no session directory exits 2"
find "$TMP/main" "$TMP/clean" -name 'marks.jsonl' -o -name 'baseline.json' | grep -q . \
  && bad "retro wrote into a transcript directory" || ok "nothing written beside the transcripts"

echo "--- nothing is written inside a git repository"
git init -q "$TMP/repo"
retro report "${WINDOW[@]}" --roots "$TMP/main" --out "$TMP/repo/docs/report.md"; rc_is 2 $? "--out inside a repository is refused"
[ -e "$TMP/repo/docs/report.md" ] && bad "report written into the repository" || ok "no file created in the repository"
CFG="$TMP/repo/cfg"
retro mark "in a repo" --target O1 --date 2026-10-14; rc_is 2 $? "config home inside a repository is refused"
[ -e "$TMP/repo/cfg" ] && bad "config directory created in the repository" || ok "no config directory created in the repository"

echo "--- registered as a tool"
"$ROOT/bin/100x" list 2>/dev/null | grep -qx "  retro" && ok "100x list shows retro" || bad "100x list does not show retro"
"$ROOT/bin/100x" retro --help >"$OUT/c.out" 2>&1; rc_is 0 $? "100x retro --help exits 0"; has "report"

echo
echo "retro: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]
