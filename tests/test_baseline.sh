#!/usr/bin/env bash
# Regression suite for baseline.py: lint catches malformed items, show filters by
# work type, load tier and risk. Asserts detection AND absence of false positives.
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
OUT="$TMP/out"
PASS=0; FAIL=0
ok()   { PASS=$((PASS+1)); printf '  ok   %-58s\n' "$1"; }
bad()  { FAIL=$((FAIL+1)); printf '  FAIL %-58s\n' "$1"; [ -s "$OUT" ] && sed 's/^/       /' "$OUT" | head -8; }
rc_is(){ [ "$2" -eq "$1" ] && ok "$3" || bad "$3 (exit exp=$1 got=$2)"; }
has()  { grep -qF -- "$1" "$OUT" && ok "reports: $1" || bad "does NOT report: $1"; }
no()   { grep -qF -- "$1" "$OUT" && bad "false positive: $1" || ok "absent: $1"; }
B="$ROOT/scripts/baseline.py"

# ---------- lint: the shipped catalogue is clean ----------
python3 "$B" lint >"$OUT" 2>&1
rc_is 0 $? "lint: shipped baseline.json passes"
has "baseline is valid"

# ---------- lint: each defect detected on its own ----------
# mutate() writes a copy of the real catalogue with ONE item changed by a python expr
mutate() {
  python3 - "$ROOT/scripts/data/baseline.json" "$TMP/b.json" "$1" <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
items = {i["id"]: i for i in d["items"]}
exec(sys.argv[3])
json.dump(d, open(sys.argv[2], "w"))
PY
}
lint_bad() {  # $1 = mutation, $2 = expected message, $3 = label
  mutate "$1"
  python3 "$B" lint --file "$TMP/b.json" >"$OUT" 2>&1
  rc_is 1 $? "lint rejects: $3"
  has "$2"
}
lint_bad 'items["api.authz-every-endpoint"]["source"] = ""' "no source" "missing source"
lint_bad 'items["api.rate-limit"]["enforced_by"] = "make sure it is fine"' "enforced_by" "prose enforced_by"
lint_bad 'items["api.rate-limit"]["enforced_by"] = "100x no_such_tool"' "is not a plugin tool" "100x tool that does not exist"
lint_bad 'd["items"].append(dict(items["api.rate-limit"]))' "duplicate id" "duplicate id"
lint_bad 'items["ask.data-residency"]["default"] = "EU"' "null default" "C item with a default"
lint_bad 'items["ask.data-residency"]["ask"] = ""' "needs an \`ask\`" "C item with no ask"
lint_bad 'items["api.rate-limit"]["owner_skill"] = "no-such-skill"' "does not exist and is not a known pending skill" "unknown owner skill"
lint_bad 'items["api.rate-limit"]["from_tier"] = "prototype"' "class B is tier-dependent" "B item on at prototype"
lint_bad 'items["api.rate-limit"]["risk"] = "extreme"' "risk must be one of" "invalid risk"
lint_bad 'items["api.rate-limit"]["blocks_ready"] = True' "only to class C" "blocks_ready on a non-C item"

lint_bad 'items["api.contract-checked-in"]["class"] = "A"' "class A is always-on, so from_tier must be 'prototype'" "class A starting after prototype"
lint_bad 'del d["version"]' '"version" must be a positive integer' "missing version"
lint_bad 'd["schema"] = 2' '"schema" must be 1' "wrong schema"
lint_bad 'd["_pending_owner_skills"] = []' "unknown top-level key '_pending_owner_skills'" "stale top-level key"
lint_bad 'items["api.rate-limit"]["since"] = 5' "since must be an integer from 1 to the catalogue version" "since beyond the version"
lint_bad 'items["api.rate-limit"]["deprecated"] = "yes"' "deprecated must be true or false" "non-boolean deprecated"
lint_bad 'items["web-ui.reflow-320"]["enforced_by"] = "100x ui_baseline_check --only fixed-width + vibes"' "'vibes' is neither" "a bad part of a compound enforced_by"

# ids are never deleted or renamed: compared with the committed catalogue. These need
# the plugin's own git history, which an archive or cache copy does not have.
if ! git -C "$ROOT" rev-parse --verify -q HEAD >/dev/null 2>&1; then
  echo "  skip committed-catalogue cases: $ROOT is not a git work tree"
  python3 "$B" lint >"$OUT" 2>&1; has "committed-catalogue check skipped"
  python3 "$B" lint --file "$TMP/b.json" --against HEAD >"$OUT" 2>&1
  rc_is 2 $? "lint --against with no history refuses instead of passing"
else
mutate 'd["items"] = [i for i in d["items"] if i["id"] != "api.rate-limit"]'
python3 "$B" lint --file "$TMP/b.json" --against HEAD >"$OUT" 2>&1
rc_is 1 $? "lint rejects: an id deleted since the committed catalogue"
has "id(s) removed since the committed catalogue: api.rate-limit"
mutate 'items["api.rate-limit"]["id"] = "api.rate-limits"'
python3 "$B" lint --file "$TMP/b.json" --against HEAD >"$OUT" 2>&1
rc_is 1 $? "lint rejects: a renamed id"
mutate 'items["api.rate-limit"]["deprecated"] = True; d["version"] = 3; d["items"].append(dict(items["api.ssrf-guard"], id="api.new-rule", since=3))'
python3 "$B" lint --file "$TMP/b.json" --against HEAD >"$OUT" 2>&1
rc_is 0 $? "lint accepts a deprecated item and a newer item with since (no false positive)"
fi
python3 - "$ROOT" <<'PY' && ok "show/applicable: deprecated items and items past a pin are filtered" || bad "applicable filtering"
import sys; sys.path.insert(0, sys.argv[1] + "/scripts")
import baseline as bl
d = bl.load()
d["version"] = 3
d["items"].append(dict(next(i for i in d["items"] if i["id"] == "api.ssrf-guard"), id="api.new-rule", since=3))
next(i for i in d["items"] if i["id"] == "api.authz-every-endpoint")["deprecated"] = True
ids = lambda **k: {i["id"] for i in bl.applicable(["api"], "small", "none", d, **k)}
assert "api.new-rule" in ids() and "api.new-rule" not in ids(upto=2)
assert "api.authz-every-endpoint" not in ids() and "api.authz-every-endpoint" in ids(deprecated=True)
PY
python3 "$B" show --work web-ui --tier prototype --json >"$OUT"
has '"version": 2'
has "100x ui_baseline_check --only fixed-width + review"
has "web-ui.ux-archetype-cardinality"

# no false positive: a pending skill and an external command are accepted
mutate 'items["api.rate-limit"]["owner_skill"] = "qa-strategy"; items["api.rate-limit"]["enforced_by"] = "npx k6 run load.js"'
python3 "$B" lint --file "$TMP/b.json" >"$OUT" 2>&1
rc_is 0 $? "lint accepts a pending owner skill and an external tool"

# ---------- show: filters ----------
ids() { python3 "$B" show "$@" --json | python3 -c 'import json,sys;print("\n".join(i["id"] for i in json.load(sys.stdin)["items"]))'; }

ids --work api,iac --tier small --risk regulated >"$OUT"
has "all.audit-trail"
has "all.privacy-impact-assessment"
has "ask.compliance-regime"
has "ask.data-residency"
no "iac.multi-region"
no "iac.multi-az"
no "api.rate-limit"
no "web-ui.reflow-320"

ids --work iac --tier scale --risk none >"$OUT"
has "iac.multi-region"
has "iac.multi-az"
no "all.audit-trail"
no "ask.data-residency"

ids --work web-ui --tier prototype --risk none >"$OUT"
has "web-ui.reflow-320"
has "all.wcag-aa-floor"
no "web-ui.core-web-vitals"
no "api.authz-every-endpoint"
no "all.pii-out-of-logs"

ids --work public-api --tier prototype --risk none >"$OUT"
has "api.authz-every-endpoint"
has "ask.api-audience"

python3 "$B" show --work web-ui --tier small >"$OUT" 2>&1
rc_is 0 $? "show: human output runs"
has "source: W3C WCAG 2.2"

python3 "$B" show --work nosuch --tier small >"$OUT" 2>&1
rc_is 2 $? "show: unknown work type rejected"
python3 "$B" show --work api --tier huge >"$OUT" 2>&1
rc_is 2 $? "show: unknown tier rejected"
python3 "$B" show --work api >"$OUT" 2>&1
rc_is 2 $? "show: tier is required"

# ---------- question scoping: when_any clauses and door ----------
lint_bad 'items["ask.rpo-rto"]["when_any"] = []' "when_any: must be a non-empty list" "empty when_any"
lint_bad 'items["ask.rpo-rto"]["when_any"] = [{"tier": "growth"}]' "unknown key 'tier'" "when_any clause with an unknown key"
lint_bad 'items["ask.rpo-rto"]["when_any"] = [{"from_tier": "huge"}]' "from_tier must be one of" "when_any clause with a bad tier"
lint_bad 'items["ask.rpo-rto"]["when_any"] = [{"kinds": ["nosuchkind"]}]' "unknown kind(s) ['nosuchkind']" "when_any clause with an unknown kind"
lint_bad 'items["ask.rpo-rto"]["when_any"] = [{"work": ["desktop"]}]' "work must be a subset" "when_any clause with an unknown work type"
lint_bad 'items["ask.rpo-rto"]["door"] = "revolving"' "door must be one of" "invalid door"
lint_bad 'items["api.rate-limit"]["door"] = "one-way"' "door applies only to class C" "door on a non-C item"
mutate 'items["ask.rpo-rto"]["when_any"] = [{"kinds": ["payment"]}, {"risk": "regulated"}]'
python3 "$B" lint --file "$TMP/b.json" >"$OUT" 2>&1
rc_is 0 $? "lint accepts a well-formed when_any (no false positive)"

python3 - "$ROOT" >"$OUT" 2>&1 <<'PY2' && ok "applies: when_any needs one matching clause; kinds scope it" || bad "when_any semantics"
import sys; sys.path.insert(0, sys.argv[1] + "/scripts")
import baseline as bl
d = bl.load()
ids = lambda w, t, r, k=None: {i["id"] for i in bl.applicable(w, t, r, d, kinds=k)}
assert "ask.rpo-rto" not in ids(["api"], "small", "none")
assert "ask.rpo-rto" in ids(["api"], "small", "elevated")
assert "ask.rpo-rto" in ids(["api"], "growth", "none")
assert "ask.rpo-rto" not in ids(["web-ui"], "growth", "elevated")   # its own work still gates
assert "ask.supported-locales" not in ids(["web-ui"], "small", "none")
assert "ask.supported-locales" in ids(["web-ui"], "growth", "none")
item = next(i for i in d["items"] if i["id"] == "ask.rpo-rto")
item["when_any"] = [{"kinds": ["payment"]}]
assert "ask.rpo-rto" not in ids(["api"], "small", "none") and "ask.rpo-rto" not in ids(["api"], "growth", "none")
assert "ask.rpo-rto" in ids(["api"], "small", "none", ["crud", "payment"])
order = [i["id"] for i in bl.ask_order(bl.applicable(["api", "web-ui"], "small", "none", bl.load()))]
assert order[0] == "ask.cost-ceiling" and order.index("ask.tenancy-isolation") < order.index("ask.unusual-targets"), order
PY2
python3 "$B" show --work api --tier small --risk none --json >"$OUT"
no '"id": "ask.rpo-rto"'
python3 "$B" show --work api --tier small --risk none --kind payment --json >"$OUT"
has '"kinds": ['
grep -q "owner decision (c)" "$ROOT/scripts/data/baseline.json" && bad "a source still reads 'owner decision (c)' (looks like class C)" \
  || ok "sources say 'owner decision, defaults bundle', not '(c)'"
grep -q "owner decision, defaults bundle" "$ROOT/scripts/data/baseline.json" && ok "the reworded source is present" \
  || bad "the reworded source is missing"

echo
echo "baseline: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]
