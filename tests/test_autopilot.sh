#!/usr/bin/env bash
# Regression suite for scripts/autopilot.py: runs get an AP-<date>-<time>-<hex> id; only push
# and pr can be pre-approved; decisions take a known rule id and a per-run D<n>; overrides
# need a real decision; --last prefers the current project; stats flag a rule at >=5 fires
# and >=30% overridden and propose an agent for a role missing in >=3 distinct runs; secrets,
# emails and text over 300 characters are refused with nothing written; a corrupt line is
# skipped, not fatal; the log is 0600 in a 0700 directory. Never touches the real home.
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TMP="$(mktemp -d)"; OUT="$(mktemp -d)"; trap 'rm -rf "$TMP" "$OUT"' EXIT
AP="$ROOT/scripts/autopilot.py"
RULES="$ROOT/scripts/data/autopilot_rules.json"
export HOME="$TMP/home"; mkdir -p "$HOME"
export GIT_CEILING_DIRECTORIES="$TMP"
PASS=0; FAIL=0
ok()   { PASS=$((PASS+1)); printf '  ok   %-72s\n' "$1"; }
bad()  { FAIL=$((FAIL+1)); printf '  FAIL %-72s\n' "$1"; cat "$OUT/c.out" "$OUT/c.err" 2>/dev/null | sed 's/^/       /' | head -10; }
rc_is(){ [ "$2" -eq "$1" ] && ok "$3" || bad "$3 (exit exp=$1 got=$2)"; }
has()  { grep -qF -- "$1" "${2:-$OUT/c.out}" && ok "has: $1" || bad "missing: $1"; }
no()   { grep -qF -- "$1" "${2:-$OUT/c.out}" && bad "false positive: $1" || ok "absent: $1"; }
# field <python expression over the parsed --json output `d`> <expected>
field(){ local got; got="$(python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(eval(sys.argv[2]))' "$OUT/c.out" "$1" 2>&1)"
         [ "$got" = "$2" ] && ok "$1 = $2" || bad "$1 (exp=$2 got=$got)"; }
mode() { stat -f %Lp "$1" 2>/dev/null || stat -c %a "$1"; }
sum_of(){ [ -e "$1" ] && cksum < "$1" || echo absent; }

# ap <cwd> <args...>: run the tool from a folder (the folder name is the project outside git).
ap() { local dir="$1"; shift; ( cd "$dir" && python3 "$AP" "$@" ) >"$OUT/c.out" 2>"$OUT/c.err"; }
# use <name>: a fresh log dir, so each section's stats count only its own records.
use() { export HUNDREDX_AUTOPILOT_DIR="$TMP/logs/$1"; LOG="$HUNDREDX_AUTOPILOT_DIR/log.jsonl"; }
run_id() { sed -n 's/^run: //p' "$OUT/c.out"; }
# seed <json>: append a hand-written record, for dates the clock cannot give.
seed() { mkdir -p "$HUNDREDX_AUTOPILOT_DIR"; printf '%s\n' "$1" >> "$LOG"; }
# refused <label> <cwd> <args...>: exit 2 and the log byte-identical afterwards.
refused() { local label="$1" before; shift; before="$(sum_of "$LOG")"; ap "$@"; local rc=$?
            rc_is 2 "$rc" "$label: exit 2"
            [ "$(sum_of "$LOG")" = "$before" ] && ok "$label: nothing written" || bad "$label: log changed"; }

A="$TMP/proj-a"; B="$TMP/proj-b"; Z="$TMP/elsewhere"; mkdir -p "$A" "$B" "$Z"

echo "== start: run id, project, file modes"
use main
ap "$A" start "Add tagging to albums" --allow push,pr; rc_is 0 $? "start exits 0"
RUN_A="$(run_id)"
[ "$(head -1 "$OUT/c.out")" = "run: $RUN_A" ] && ok "run id is on the first line" || bad "first line is not 'run: <id>'"
[[ "$RUN_A" =~ ^AP-[0-9]{8}-[0-9]{6}-[0-9a-f]{4}$ ]] && ok "run id matches AP-YYYYMMDD-HHMMSS-xxxx" || bad "run id format: $RUN_A"
[ "${RUN_A:3:8}" = "$(date -u +%Y%m%d)" ] && ok "run id carries today's UTC date" || bad "run id date: $RUN_A"
[ "$(mode "$LOG")" = "600" ] && ok "log file is 0600" || bad "log file mode $(mode "$LOG")"
[ "$(mode "$HUNDREDX_AUTOPILOT_DIR")" = "700" ] && ok "log dir is 0700" || bad "log dir mode $(mode "$HUNDREDX_AUTOPILOT_DIR")"
[ ! -e "$HOME/.config/100x/autopilot" ] && ok "HUNDREDX_AUTOPILOT_DIR is used instead of the home default" || bad "wrote under HOME"
python3 -c 'import json,sys; r=json.loads(open(sys.argv[1]).readline()); sys.exit(0 if r["type"]=="run" and r["ts"].endswith("Z") and r["project"]=="proj-a" and r["allow"]==["push","pr"] and "tier" not in r else 1)' "$LOG" \
  && ok "run record has ts (UTC), type, run, project, allow and no tier" || bad "run record fields: $(head -1 "$LOG")"

echo "== --allow: only push and pr"
for action in merge deploy "push,merge" send delete; do
  refused "--allow $action" "$A" start "goal" --allow "$action"
done
grep -qF "never pre-approved" "$OUT/c.err" && ok "refusal says those are never pre-approved" || bad "refusal message"
ap "$A" start "goal" --tier M; rc_is 2 $? "--tier is gone: the AP-TIER decision records the size"

echo "== log: rule ids, defaults, missing-role"
ap "$B" start "Second goal"; RUN_B="$(run_id)"
ap "$A" log --run "$RUN_A" --rule AP-DEC-2W --choice "put tags in a join table" --over "a JSON column" \
   --basis "precedent: albums module" --undo "drop the table"; rc_is 0 $? "log with a valid rule exits 0"
has "D1 AP-DEC-2W decide: put tags in a join table (over: a JSON column) basis: precedent: albums module undo: drop the table"
refused "an unknown rule id" "$A" log --run "$RUN_A" --rule AP-NOPE --choice x --basis y
has "AP-DEC-2W" "$OUT/c.err"; has "AP-DONE" "$OUT/c.err"
refused "--kind missing-role without --role" "$A" log --run "$RUN_A" --rule AP-ROLE-MISSING --kind missing-role --choice x --basis y
refused "--kind missing-role with a blank --role" "$A" log --run "$RUN_A" --rule AP-ROLE-MISSING --kind missing-role --choice x --basis y --role "  "
refused "no --run" "$A" log --rule AP-DEC-2W --choice x --basis y
refused "an unknown run id" "$A" log --run AP-20200101-000000-dead --rule AP-DEC-2W --choice x --basis y
refused "an empty --choice" "$A" log --run "$RUN_A" --rule AP-DEC-2W --choice " " --basis y
ap "$A" log --run "$RUN_A" --rule AP-DEC-2W --choice x --basis y --kind maybe; rc_is 2 $? "an unknown --kind exits 2"

echo "== D numbering is per run, across interleaved runs"
ap "$B" log --run "$RUN_B" --rule AP-TIER-S --choice "do it inline" --basis "one file"; has "D1 AP-TIER-S"
ap "$A" log --run "$RUN_A" --rule AP-ASK-DEFAULT --kind ask --choice "page size 50" --basis "default"; has "D2 AP-ASK-DEFAULT ask:"
ap "$B" log --run "$RUN_B" --rule AP-ASK-C --kind stop --choice "retention period" --basis "class C"; has "D2 AP-ASK-C stop:"
ap "$A" log --run "$RUN_A" --rule AP-ROLE-MISSING --kind missing-role --role data-engineer --choice "general agent" --basis "no fit"; has "D3 AP-ROLE-MISSING missing-role:"

echo "== override and show"
ap "$A" override --run "$RUN_A" D1 --to "a JSON column after all" --why "no cross-album queries"; rc_is 0 $? "override of a real decision exits 0"
refused "override of an unknown decision" "$A" override --run "$RUN_A" D9 --to x
refused "override of another run's decision number" "$B" override --run "$RUN_B" D3 --to x
refused "override with a malformed decision id" "$A" override --run "$RUN_A" 1 --to x
refused "override with no run" "$A" override D1 --to x
ap "$A" show --run "$RUN_A"; rc_is 0 $? "show exits 0"
has "goal: Add tagging to albums"; has "size: -  allow: push, pr"
has "D1 AP-DEC-2W decide: put tags in a join table (over: a JSON column) basis: precedent: albums module undo: drop the table OVERRIDDEN → a JSON column after all (why: no cross-album queries)"
no "D1 AP-TIER-S"
has "decisions: 3  asks: 1  stops: 0  overrides: 1"
ap "$B" show --run "$RUN_B"; has "size: AP-TIER-S"; has "decisions: 2  asks: 0  stops: 1  overrides: 0"; no "OVERRIDDEN"

echo "== --last: newest run of this project, else newest overall"
ap "$A" show --last; has "run: $RUN_A"
ap "$A" show; has "run: $RUN_A"
ap "$B" show --last; has "run: $RUN_B"
ap "$Z" show --last; has "run: $RUN_B"
refused "log --last (a write needs the run id start printed)" "$A" log --last --rule AP-REVIEW --choice x --basis y
refused "override --last" "$A" override --last D1 --to x
ap "$A" log --run "$RUN_A" --rule AP-REVIEW --choice "code-reviewer pass" --basis "ready for PR"; has "D4 AP-REVIEW"
use none; refused "show --last on an empty log" "$A" show --last; use main
G="$TMP/gitproj"; mkdir -p "$G"; git -C "$G" init -q; git -C "$G" remote add origin "https://x-access-token:abc123@github.com/Acme/Widgets.git"
ap "$G" start "git project"; has "project: github.com/acme/widgets"
no "abc123" "$LOG"
ap "$G" show --last; has "goal: git project"

echo "== --json outputs parse"
ap "$A" show --run "$RUN_A" --json; rc_is 0 $? "show --json exits 0"
field 'd["run"]["run"] == "'"$RUN_A"'"' True
field '[x["id"] for x in d["decisions"]]' "['D1', 'D2', 'D3', 'D4']"
field 'd["decisions"][0]["override"]["to"]' "a JSON column after all"
field 'd["counts"]' "{'decisions': 4, 'asks': 1, 'stops': 0, 'overrides': 1}"
ap "$A" stats --json; rc_is 0 $? "stats --json exits 0"
field 'd["runs"]' 3
field 'd["rules"]["AP-DEC-2W"]' "{'fired': 1, 'overridden': 1, 'override_rate': 1.0}"
field 'd["missing_roles"]' "{'data-engineer': 1}"

echo "== guards: secrets, emails, over-long text"
TOKEN="ghp_abcdefghijklmnopqrstuvwxyz0123"
refused "a token in --choice" "$A" log --run "$RUN_A" --rule AP-DEC-2W --choice "use $TOKEN" --basis y
grep -qF "not logged: looks like a secret or personal data" "$OUT/c.err" && ok "secret refusal message" || bad "secret refusal message"
refused "an email in --basis" "$A" log --run "$RUN_A" --rule AP-DEC-2W --choice x --basis "asked jane.doe@example.com"
grep -qF "not logged: looks like a secret or personal data" "$OUT/c.err" && ok "email refusal message" || bad "email refusal message"
refused "an AWS key in a goal" "$A" start "deploy with AKIAABCDEFGHIJKLMNOP"
refused "a password in --undo" "$A" log --run "$RUN_A" --rule AP-DEC-2W --choice x --basis y --undo "password=hunter2hunter2"
refused "an email in an override --to" "$A" override --run "$RUN_A" D2 --to "ask ops@example.org"
refused "an email in --role" "$A" log --run "$RUN_A" --rule AP-ROLE-MISSING --kind missing-role --role "me@example.com" --choice x --basis y
L300="$(printf 'a%.0s' $(seq 300))"; L301="${L300}a"
refused "a 301-character --choice" "$A" log --run "$RUN_A" --rule AP-DEC-2W --choice "$L301" --basis y
refused "a 301-character goal" "$A" start "$L301"
refused "a 301-character --why" "$A" override --run "$RUN_A" D2 --to x --why "$L301"
ap "$A" log --run "$RUN_A" --rule AP-DEC-2W --choice "$L300" --basis y; rc_is 0 $? "a 300-character --choice is logged"
ap "$A" log --run "$RUN_A" --rule AP-DEC-2W --choice "release notes" --basis "version 1.2 of the API"; rc_is 0 $? "ordinary text with dots and digits is logged"

echo "== a corrupt or torn line is skipped, never a crash"
printf 'not json at all\n{"type": "nonsense"}\n[1, 2]\n{"type":"decision","run":"%s","id":"D1' "$RUN_A" >> "$LOG"
ap "$A" show --run "$RUN_A"; rc_is 0 $? "show exits 0 over corrupt lines"
grep -q "skipped line" "$OUT/c.err" && ok "a warning on stderr" || bad "no warning for the corrupt lines"
[ "$(grep -c 'skipped line' "$OUT/c.err")" = 4 ] && ok "one warning per bad line (4)" || bad "warning count $(grep -c 'skipped line' "$OUT/c.err")"
has "decisions: 6"
ap "$A" log --run "$RUN_A" --rule AP-QA --choice "qa pass" --basis "users see it"; rc_is 0 $? "log appends after a torn last line"
has "D7 AP-QA"
python3 -c 'import json,sys; json.loads(open(sys.argv[1]).read().splitlines()[-1])' "$LOG" && ok "the new record is on its own line" || bad "new record glued to the torn line"
ap "$A" stats; rc_is 0 $? "stats exits 0 over corrupt lines"

echo "== an existing log with loose permissions is tightened on write"
use loose; seed '{"ts":"2026-06-01T00:00:00Z","type":"run","run":"AP-20260601-000000-0001","goal":"g","allow":[],"project":"proj-a"}'
chmod 644 "$LOG"
ap "$A" log --run AP-20260601-000000-0001 --rule AP-DEC-2W --choice x --basis y; rc_is 0 $? "log into a seeded run exits 0"
[ "$(mode "$LOG")" = "600" ] && ok "a 0644 log becomes 0600" || bad "log mode stayed $(mode "$LOG")"

echo "== stats: review flag at >=5 fires and >=30% overridden"
use review; ap "$A" start "review seed"; R="$(run_id)"
for i in 1 2 3 4 5; do ap "$A" log --run "$R" --rule AP-DEC-2W --choice "two-way $i" --basis b; done
for i in 1 2 3 4 5; do ap "$A" log --run "$R" --rule AP-ASK-DEFAULT --kind ask --choice "default $i" --basis b; done
for i in 1 2 3 4; do ap "$A" log --run "$R" --rule AP-TIER-M --choice "tier $i" --basis b; done
ap "$A" override --run "$R" D1 --to changed; ap "$A" override --run "$R" D2 --to changed
ap "$A" override --run "$R" D2 --to "changed twice"
ap "$A" override --run "$R" D6 --to changed
for d in D11 D12 D13 D14; do ap "$A" override --run "$R" "$d" --to changed; done
ap "$A" stats; rc_is 0 $? "stats exits 0"
has "review: AP-DEC-2W overridden 2 of 5 times"
no "review: AP-ASK-DEFAULT"
no "review: AP-TIER-M"
has "runs: 1  mean decisions per run: 14"
ap "$A" stats --json
field 'd["rules"]["AP-DEC-2W"]["override_rate"]' 0.4
field 'd["rules"]["AP-ASK-DEFAULT"]["override_rate"]' 0.2
field 'd["rules"]["AP-TIER-M"]["fired"]' 4
field 'd["review"]' "['review: AP-DEC-2W overridden 2 of 5 times']"
use boundary; ap "$A" start "boundary"; R="$(run_id)"
for i in 1 2 3 4 5 6 7 8 9 10; do ap "$A" log --run "$R" --rule AP-NEED --choice "n$i" --basis b; done
for d in D1 D2 D3; do ap "$A" override --run "$R" "$d" --to changed; done
ap "$A" stats; has "review: AP-NEED overridden 3 of 10 times"

echo "== stats: propose an agent for a role missing in >=3 distinct runs"
use roles
for n in 1 2 3; do
  ap "$A" start "roles $n"; R="$(run_id)"
  ap "$A" log --run "$R" --rule AP-ROLE-MISSING --kind missing-role --role data-engineer --choice g --basis b
  if [ "$n" -le 2 ]; then
    ap "$A" log --run "$R" --rule AP-ROLE-MISSING --kind missing-role --role sre --choice g --basis b
    ap "$A" log --run "$R" --rule AP-ROLE-MISSING --kind missing-role --role sre --choice g2 --basis b
  fi
done
ap "$A" stats
has "propose agent: data-engineer (missing in 3 runs)"
no "propose agent: sre"
has "sre (2 runs)"
ap "$A" stats --json; field 'd["missing_roles"]' "{'data-engineer': 3, 'sre': 2}"

echo "== stats --since filters by the run's start date"
use since
seed '{"ts":"2026-01-01T09:00:00Z","type":"run","run":"AP-20260101-090000-0001","goal":"old","tier":"S","allow":[],"project":"proj-a"}'
seed '{"ts":"2026-01-01T09:01:00Z","type":"decision","run":"AP-20260101-090000-0001","id":"D1","rule":"AP-TIER-S","kind":"decide","choice":"c","basis":"b"}'
seed '{"ts":"2026-05-31T23:59:59Z","type":"run","run":"AP-20260531-235959-0002","goal":"day before","tier":"S","allow":[],"project":"proj-a"}'
seed '{"ts":"2026-06-01T00:00:00Z","type":"run","run":"AP-20260601-000000-0003","goal":"on the day","tier":"S","allow":[],"project":"proj-a"}'
seed '{"ts":"2026-06-01T00:01:00Z","type":"decision","run":"AP-20260601-000000-0003","id":"D1","rule":"AP-TIER-L","kind":"decide","choice":"c","basis":"b"}'
ap "$A" stats --json; field 'd["runs"]' 3; field 'd["rules"]["AP-TIER-S"]["fired"]' 1
ap "$A" stats --since 2026-06-01 --json; rc_is 0 $? "stats --since exits 0"
field 'd["runs"]' 1
field 'd["rules"]["AP-TIER-S"]["fired"]' 0
field 'd["rules"]["AP-TIER-L"]["fired"]' 1
ap "$A" stats --since 2026-06-02 --json; field 'd["runs"]' 0; field 'd["mean_decisions_per_run"]' 0
ap "$A" stats --since 2026-6-1; rc_is 2 $? "a malformed --since exits 2"
ap "$A" stats --since 2026-02-30; rc_is 2 $? "an impossible --since date exits 2"

echo "== rules lists every id in the rule file"
ap "$A" rules; rc_is 0 $? "rules exits 0"
IDS="$(python3 -c 'import json,sys; print("\n".join(r["id"] for r in json.load(open(sys.argv[1]))["rules"]))' "$RULES")"
[ -n "$IDS" ] && ok "the rule file has ids ($(echo "$IDS" | wc -l | tr -d ' '))" || bad "no ids read from the rule file"
for id in $IDS; do grep -q "^$id  .* → " "$OUT/c.out" && ok "rules lists $id" || bad "rules is missing $id"; done
[ "$(wc -l < "$OUT/c.out" | tr -d ' ')" = "$(echo "$IDS" | wc -l | tr -d ' ')" ] && ok "one line per rule" || bad "line count differs from the rule file"

echo "== parallel writers never share a decision id (the lock)"
use race; ap "$A" start "race"; RR="$(run_id)"
for i in $(seq 1 20); do (cd "$A" && python3 "$AP" log --run "$RR" --rule AP-DEC-2W --choice "c$i" --basis b >/dev/null 2>&1) & done
wait
ids="$(python3 -c 'import json,sys; print(" ".join(sorted((json.loads(l)["id"] for l in open(sys.argv[1]) if json.loads(l)["type"]=="decision"), key=lambda x:int(x[1:]))))' "$LOG")"
[ "$ids" = "$(printf 'D%s ' $(seq 1 20) | sed 's/ $//')" ] && ok "20 parallel logs get D1..D20, no repeats" || bad "parallel ids: $ids"

echo "== the real home is untouched"
[ ! -e "$HOME/.config/100x/autopilot" ] && ok "no log under the temp HOME default either" || bad "wrote to the HOME default"

echo
echo "autopilot: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]
