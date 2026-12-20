#!/usr/bin/env bash
# flow.py: the explain skill's scenario checker, reducer and build. Clean inputs must stay
# quiet (the example, the all-actions fixture, a fresh starter); each seeded bad case in
# tests/flow/bad/ must exit 1 with exactly one finding naming its defect; unreadable input
# exits 2. The golden states the JS player is tested against must match the reducer.
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
F="$ROOT/scripts/flow.py"
FIX="$ROOT/tests/flow"
EX="$ROOT/skills/explain/assets/examples/stale-writeback.json"
BULK="$ROOT/skills/explain/assets/examples/bulk-import.json"
TMP="$(cd "$(mktemp -d)" && pwd -P)"; OUT="$(mktemp -d)"; trap 'rm -rf "$TMP" "$OUT"' EXIT
PASS=0; FAIL=0
ok()  { PASS=$((PASS+1)); printf '  ok   %-64s\n' "$1"; }
bad() { FAIL=$((FAIL+1)); printf '  FAIL %-64s\n' "$1"; sed 's/^/       /' "$OUT/r.out" | head -12; }
run() {
  local exp="$1" label="$2"; shift 2
  python3 "$F" "$@" >"$OUT/r.out" 2>&1; local got=$?
  [ "$got" -eq "$exp" ] && ok "$label" || bad "$label (exit exp=$exp got=$got)"
}
has()   { grep -q -- "$1" "$OUT/r.out" && ok "  reports: $1" || bad "  NOT reported: $1"; }
hasnt() { grep -q -- "$1" "$OUT/r.out" && bad "  unexpectedly reports: $1" || ok "  does not report: $1"; }
count() { local n; n=$(grep -c "$1" "$OUT/r.out"); [ "$n" -eq "$2" ] && ok "  $2 x $1" || bad "  $n x $1, expected $2"; }

# the synthetic app the example cites, as a throwaway repo (no nested .git is committed)
export GIT_CONFIG_GLOBAL="$TMP/gitconfig" GIT_CONFIG_NOSYSTEM=1
git config --global user.email t@t; git config --global user.name t
REPO="$TMP/app"; cp -R "$FIX/fixture-app" "$REPO"
mkdir -p "$REPO/packages/@scope" && printf 'export const scoped = 1;\n' >"$REPO/packages/@scope/x.ts"
# a cited line that holds </script and <!--: the snippet must not close the page's data block
mkdir -p "$REPO/web" && printf 'const a = 1;\nconst page = "</script><!--";\n' >"$REPO/web/page.js"
git -C "$REPO" init -q && git -C "$REPO" add -A && git -C "$REPO" commit -qm fixture
SHA="$(git -C "$REPO" rev-parse HEAD)"

echo "--- clean inputs stay quiet"
run 0 "example passes at its own tier (heavy)" check "$EX" --repo "$REPO"
has "0 finding(s)"
has "HAZARD race#4: stale-writeback cache cache key note:a <- store db key notes/a"
count "HAZARD" 1
hasnt "HAZARD happy"
hasnt "HAZARD fix-set-if-fresh"
run 0 "example passes with --json" check "$EX" --repo "$REPO" --json
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); sys.exit(0 if d["findings"]==[] and len(d["hazards"])==1 else 1)' "$OUT/r.out" \
  && ok "  --json: no findings, one hazard (the fix has none)" || bad "  --json shape"
run 0 "bulk-import example passes at heavy (queues, workers, compare, no evidence)" check "$BULK" --tier heavy
has "0 finding(s), 0 hazard(s)"
run 1 "bulk-import at --tier light is over budget" check "$BULK" --tier light
has "over budget (light): 12 nodes, max 8"
run 0 "all-actions fixture passes (reply status, ids like C3, a cited set-if-fresh)" check "$FIX/all-actions.json" --repo "$REPO"
run 0 "subject.sha pins unpinned evidence" check <(python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); d["subject"]["sha"]=sys.argv[2]; print(json.dumps(d))' "$EX" "$SHA") --repo "$REPO"
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); d["evidence"]["e-ttl"]["at"]+="@"+sys.argv[2]; print(json.dumps(d))' "$EX" "$SHA" >"$TMP/pinned.json"
run 0 "an @sha on one evidence entry resolves" check "$TMP/pinned.json" --repo "$REPO"
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); d["evidence"]["e-ttl"]={"at": "packages/@scope/x.ts:1@"+sys.argv[2], "anchor": "scoped = 1"}; print(json.dumps(d))' "$EX" "$SHA" >"$TMP/scoped.json"
run 0 "a path holding @ resolves: packages/@scope/x.ts:1@<sha>" check "$TMP/scoped.json" --repo "$REPO"
has "0 finding(s)"
run 0 "new writes a starter" new demo-flow --out "$TMP/new/demo-flow.json"
run 0 "the starter passes check as written" check "$TMP/new/demo-flow.json"
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); sys.exit(0 if d["context"]["in_scope"] and len(d["terms"])==1 and d["outline"][0]["lines"][0]["tag"]=="inferred" else 1)' "$TMP/new/demo-flow.json" \
  && ok "  the starter carries a context, one term and an outline line tagged inferred" || bad "  starter lacks context/terms/outline"
run 2 "new refuses to overwrite" new demo-flow --out "$TMP/new/demo-flow.json"
run 2 "new refuses a bad slug" new "Bad Slug"
run 2 "new refuses a path-traversal slug" new "../escape"
has "refusing name"
[ ! -e "$ROOT/escape.json" ] && ok "  nothing written outside" || bad "  escape.json written"

echo "--- seeded bad cases: exit 1, exactly one finding, the right message"
expect_bad() {  # <case> <message>
  run 1 "bad/$1" check "$FIX/bad/$1.json" --repo "$REPO"
  has "$2"; count "FINDING" 1
}
expect_bad bad-anchor           "bad anchor: 'cache.fetch(' not within ±2 lines of src/notes.js:7"
expect_bad absence-with-hits    "absence contradicted: says 0 hit(s)"
expect_bad bare-number          "bare number '3' in prose"
expect_bad over-budget-light    "over budget (light): 9 steps"
expect_bad expect-contradiction "expect contradicts reducer: hit expected \"hit\", reducer has \"miss\""
expect_bad issue-unfixed        "issue has neither fixed_by nor open: true"
expect_bad unknown-action       "unknown action 'cache.fetch' (did you mean"
expect_bad wrong-arity          "wrong arity: send takes 2-3 argument(s), got 1"
expect_bad dangling-node        "unknown node 'apii'"
expect_bad hazard-undeclared    "undeclared hazard: the reducer produces stale-writeback"
expect_bad set-if-fresh-no-ev   "cache.set-if-fresh is atomic only in the reducer: cite in ev the primitive"
expect_bad pr-without-context   "subject.kind pr needs context: say what the PR does for a user"
expect_bad issue-without-origin "scenario race.origin: issue has no origin"
expect_bad whatif-fix-uncited   "fix for what-if issue 'race' cites no evidence"
expect_bad jargon-title         "jargon in step title: 'getNote': add it to terms or say it in plain words"
expect_bad outline-line-uncited "outline line has no evidence: cite an ev id or tag it inferred"
expect_bad outline-step-out-of-range "step 3 is past the end of scenario happy (1 visible step(s), 0-based)"
expect_bad duplicate-term       "duplicate term 'ttl' (also terms\[0\])"
expect_bad diagram-kind-mismatch "diagram 'read': kind 'flowchart' does not match the source: check_diagrams reads a sequence diagram"
expect_bad diagram-uncited      "diagram 'read': diagram has no evidence: cite ev ids or tag it inferred"
expect_bad diagram-bad-mermaid  "diagram 'read': participant 'A' used before a \`participant\`/\`actor\` declaration"
expect_bad tldr-too-long        "tldr.how: keep it to one sentence: 219 characters, max 200"
expect_bad tldr-jargon          "tldr.how: jargon in tldr: 'getNote': add it to terms or say it in plain words"
expect_bad mindmap-two-roots    "diagram 'parts': mindmap has more than one root: 'Storage' is not indented deeper than the root 'root((Notes))'"
# explain-cognitive-learning/AC-3 explain-cognitive-learning/AC-4 explain-cognitive-learning/AC-6 explain-cognitive-learning/AC-7 explain-cognitive-learning/AC-8
expect_bad callout-unknown-node     "unknown node 'cachee'"
expect_bad visual-aid-uncited       "visual aid has no evidence: cite ev ids or tag it inferred"
expect_bad light-checks-over-budget "over budget (light): 3 checks, max 2; keep 1-2 micro-predictions or use --tier heavy"
expect_bad evolution-too-few        "must be a list of at least 2 stages"
expect_bad lens-bad-kind            "must be one of security, concurrency, ux, scale, failure, ops"

echo "--- context, terms, outline, origin, step code: what passes and what does not"
# mut <name> <python statement on d>: the example with one change, written to $TMP/<name>.json
mut() { python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); exec(sys.argv[2]); print(json.dumps(d))' "$EX" "$2" >"$TMP/$1.json"; }
mut plain-titles 'd["scenarios"][1]["steps"][2]["t"]="The PATCH passes the ACL check in hontai, e.g. as an admin"; d["scenarios"][1]["steps"][2]["t"]={"en": d["scenarios"][1]["steps"][2]["t"], "ja": "PATCH が ACL を通る"}'
run 0 "plain titles with ACL, PATCH, hontai and e.g. pass" check "$TMP/plain-titles.json" --repo "$REPO"
hasnt "jargon"
mut term-ok 'd["scenarios"][1]["steps"][2]["t"]="patchNote writes the new note"; d["terms"].append({"term": "patchNote", "means": "The function that saves a note."})'
run 0 "an identifier listed in terms passes (case-insensitive)" check "$TMP/term-ok.json" --repo "$REPO"
hasnt "jargon"
mut term-missing 'd["scenarios"][1]["steps"][2]["t"]="patchNote writes the new note"'
run 1 "the same title without the term is jargon" check "$TMP/term-missing.json" --repo "$REPO"
has "scenario race step 2.t: jargon in step title: 'patchNote'"; count "FINDING" 1
mut label-ok 'd["nodes"][2]["label"]="notesApi"; d["scenarios"][1]["steps"][2]["t"]="notesApi writes the new note"'
run 0 "a word that is a node label passes" check "$TMP/label-ok.json" --repo "$REPO"
hasnt "jargon"
mut id-ok 'd["nodes"][2]["id"]="notes_api"; d=json.loads(json.dumps(d).replace("\"api\"", "\"notes_api\"")); d["scenarios"][1]["steps"][2]["t"]="notes_api writes the new note"'
run 0 "a word that is a node id passes" check "$TMP/id-ok.json" --repo "$REPO"
hasnt "jargon"
mut jargon-kinds 'd["scenarios"][1]["steps"][2]["t"]="NoteStore runs Promise.all over cache_key"; d["scenarios"][1]["steps"][3]["t"]={"en": "Delete the key", "ja": "cacheKey を消す"}'
run 1 "PascalCase, dotted and snake_case words are jargon, in ja too" check "$TMP/jargon-kinds.json" --repo "$REPO"
has "'NoteStore'"; has "'Promise.all'"; has "'cache_key'"; has "step 3.t.ja: jargon in step title: 'cacheKey'"; count "FINDING" 4
mut tldr-gone 'd.pop("tldr")'
run 0 "tldr is optional" check "$TMP/tldr-gone.json" --repo "$REPO"
mut tldr-num 'd["tldr"]["how"]["en"] = "A read fills the cache 3 times."'
run 1 "a bare number in tldr is caught" check "$TMP/tldr-num.json" --repo "$REPO"
has "tldr.how.en: bare number '3' in prose"; count "FINDING" 1
mut tldr-ja-long 'd["tldr"]["what"]["ja"] = "長" * 201'
run 1 "tldr length is checked per language" check "$TMP/tldr-ja-long.json" --repo "$REPO"
has "tldr.what.ja: keep it to one sentence: 201 characters, max 200"; count "FINDING" 1
mut tldr-edge 'd["tldr"]["what"]["ja"] = "長" * 200'
run 0 "a tldr line of exactly 200 characters passes" check "$TMP/tldr-edge.json" --repo "$REPO"
mut tldr-term 'd["tldr"]["how"] = "patchNote writes the database, then notes-api clears the cache entry."; d["terms"].append({"term": "patchNote", "means": "The function that saves a note."})'
run 0 "an identifier listed in terms passes in tldr" check "$TMP/tldr-term.json" --repo "$REPO"
hasnt "jargon"
mut tldr-jargon-ja 'd["tldr"]["watch_out"]["ja"] = "cache_key が古いまま残る"'
run 1 "jargon in a tldr ja line is caught" check "$TMP/tldr-jargon-ja.json" --repo "$REPO"
has "tldr.watch_out.ja: jargon in tldr: 'cache_key'"; count "FINDING" 1
mut tldr-shape 'd["tldr"] = {"what": 7, "watchout": "x"}'
run 1 "tldr shape: required how, text values, unknown keys" check "$TMP/tldr-shape.json" --repo "$REPO"
has "tldr: missing required key 'how'"; has "tldr: unknown key 'watchout' (did you mean 'watch_out'?)"
mut tldr-shape-text 'd["tldr"]["what"] = 7'
run 1 "a tldr line that is not text is a finding" check "$TMP/tldr-shape-text.json" --repo "$REPO"
has "tldr.what: must be text"; count "FINDING" 1
mut jargon-in-d 'd["scenarios"][1]["steps"][2]["d"]="patchNote runs here"'
run 0 "jargon is checked in titles only, not in d" check "$TMP/jargon-in-d.json" --repo "$REPO"
mut code-digits 'd["scenarios"][1]["steps"][2]["code"]=["if retries > 3: wait(250)"]; d["outline"][0]["lines"][0]["code"]="retry 3 times"'
run 0 "digits in step code and outline code are not bare numbers" check "$TMP/code-digits.json" --repo "$REPO"
hasnt "bare number"
mut ctx-digits 'd["context"]["in_scope"].append("Up to 3 notes")'
run 1 "a bare number in context prose is caught" check "$TMP/ctx-digits.json" --repo "$REPO"
has "context.in_scope\[2\]: bare number '3'"
mut code-shape 'd["scenarios"][1]["steps"][2]["code"]="one string"'
run 1 "step code that is not a list of lines is a finding" check "$TMP/code-shape.json" --repo "$REPO"
has "step 2.code: must be a list of 1-8 pseudocode lines"
mut code-long 'd["scenarios"][1]["steps"][2]["code"]=["x"]*9'
run 1 "more than eight lines of step code is a finding" check "$TMP/code-long.json" --repo "$REPO"
has "must be a list of 1-8 pseudocode lines"
mut origin-bad 'd["scenarios"][1]["origin"]="imagined"'
run 1 "an origin outside the three values is a finding" check "$TMP/origin-bad.json" --repo "$REPO"
has "origin: must be one of in-code, what-if, found-in-review"
mut whatif-cited 'd["scenarios"][1]["origin"]="what-if"'
run 0 "a what-if issue whose fix cites evidence passes" check "$TMP/whatif-cited.json" --repo "$REPO"
mut ep-bad 'd["context"]["entry_points"][0]["scenario"]="nope"; d["context"]["entry_points"][1]["ev"]="e-nope"; d["context"]["entry_points"][1]["kind"]="url"'
run 1 "an entry point's scenario, ev and kind must resolve" check "$TMP/ep-bad.json" --repo "$REPO"
has "entry_points\[0\].scenario: unknown scenario"; has "entry_points\[1\].ev: unknown evidence id"; has "entry_points\[1\].kind: must be one of route"; count "FINDING" 3
mut scope-empty 'd["context"]["in_scope"]=[]; d["context"].pop("purpose")'
run 1 "context needs a purpose and one to eight in_scope items" check "$TMP/scope-empty.json" --repo "$REPO"
has "context: missing required key 'purpose'"; has "context.in_scope: must be a list of 1-8 text items"
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); d["subject"]["kind"]="pr"; d["subject"]["sha"]=sys.argv[2]; print(json.dumps(d))' "$EX" "$SHA" >"$TMP/pr-ctx.json"
run 0 "a pr subject with context and a pinned sha passes" check "$TMP/pr-ctx.json" --repo "$REPO"
mut terms-many 'd["terms"]=[{"term": "t%s" % chr(97+i), "means": "x"} for i in range(13)]'
run 1 "more than twelve terms is a finding" check "$TMP/terms-many.json" --repo "$REPO"
has "terms: must be a list of at most 12 terms"
mut outline-bad 'd["outline"][0]["scenario"]="nope"; d["outline"][1]["lines"][0]["ev"]="e-nope"; d["outline"][1]["lines"][1]["indent"]=7'
run 1 "an outline's scenario, line ev and indent must resolve" check "$TMP/outline-bad.json" --repo "$REPO"
has "outline\[0\].scenario: unknown scenario"; has "outline\[1\].lines\[0\].ev: unknown evidence id"; has "outline\[1\].lines\[1\].indent: must be an integer from 0 to 6"
mut outline-heavy 'd["outline"]=d["outline"]*2'
run 1 "four outlines are over the heavy budget" check "$TMP/outline-heavy.json" --repo "$REPO"
has "over budget (heavy): 4 outlines, max 3"
mut outline-inherited 'd["outline"][0]["scenario"]="fix-set-if-fresh"; d["outline"][0]["lines"][0]["steps"]=[6]'
run 0 "outline step indexes count inherited steps" check "$TMP/outline-inherited.json" --repo "$REPO"

echo "--- diagrams: mermaid through check_diagrams, kind, evidence, prose, budgets"
DG='d["diagrams"][0]'
mut dg-flow "$DG"'.update(kind="flowchart", source="flowchart LR\n  reader[\"Reader\"] --> api[\"notes-api\"]\n  api --> hit{\"cached?\"}\n  hit -->|\"yes\"| reader\n  hit -->|\"no\"| db[\"Database\"]")'
run 0 "a valid flowchart passes" check "$TMP/dg-flow.json" --repo "$REPO"
has "0 finding(s)"
mut dg-state "$DG"'.update(kind="state", source="stateDiagram-v2\n  [*] --> fresh\n  fresh --> stale: PATCH lands mid-read\n  stale --> [*]: TTL ends")'
run 0 "a valid state diagram passes" check "$TMP/dg-state.json" --repo "$REPO"
has "0 finding(s)"
mut dg-er "$DG"'.update(kind="er", source="erDiagram\n  NOTE ||--o{ REVISION : has")'
run 0 "a valid ER diagram passes" check "$TMP/dg-er.json" --repo "$REPO"
mut dg-class "$DG"'.update(kind="class", source="classDiagram\n  class NoteStore\n  NoteStore --> Cache")'
run 0 "a valid class diagram passes" check "$TMP/dg-class.json" --repo "$REPO"
run 0 "the example's mindmap passes as written" check "$EX" --repo "$REPO"
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); sys.exit(0 if [g["kind"] for g in d["diagrams"]] == ["sequence", "mindmap"] else 1)' "$EX" \
  && ok "  the example carries a sequence and a mindmap" || bad "  example diagram kinds"
MM='d["diagrams"][1]'
mut dg-mm-kind "$MM"'["kind"] = "sequence"'
run 1 "a mindmap source declared as another kind is a finding" check "$TMP/dg-mm-kind.json" --repo "$REPO"
has "diagram 'notes-mindmap': kind 'sequence' does not match the source: check_diagrams reads a mindmap diagram"; count "FINDING" 1
mut dg-mm-flow "$MM"'["source"] = d["diagrams"][0]["source"]'
run 1 "kind mindmap over a sequence source is a finding" check "$TMP/dg-mm-flow.json" --repo "$REPO"
has "kind 'mindmap' does not match the source: check_diagrams reads a sequence diagram"; count "FINDING" 1
mut dg-mm-indent "$MM"'["source"] = "mindmap\n  root((Notes))\n    Routes\n        GET\n      PATCH"'
run 1 "a mindmap with an in-between dedent is a finding" check "$TMP/dg-mm-indent.json" --repo "$REPO"
has "diagram 'notes-mindmap': mindmap indentation is inconsistent: 'PATCH'"; count "FINDING" 1
mut dg-digits "$DG"'["source"] += "\n  A->>C: retry 3 times, 250 ms apart\n  A->>D: SELECT 1"'
run 0 "digits in a diagram source are code, not bare numbers" check "$TMP/dg-digits.json" --repo "$REPO"
hasnt "bare number"
mut dg-caption-num "$DG"'["caption"]["en"] = "Read top to bottom: 3 calls race."'
run 1 "a bare number in a diagram caption is caught" check "$TMP/dg-caption-num.json" --repo "$REPO"
has "diagrams\[0\].caption.en: bare number '3' in prose"; count "FINDING" 1
mut dg-title-num "$DG"'["title"]["ja"] = "競合 2 件"'
run 1 "a bare number in a diagram title, ja included, is caught" check "$TMP/dg-title-num.json" --repo "$REPO"
has "diagrams\[0\].title.ja: bare number '2'"; count "FINDING" 1
mut dg-ph "$DG"'["caption"]["en"] = "Stale for up to {{cache_ttl}}."'
run 0 "a {{name}} placeholder in a caption passes" check "$TMP/dg-ph.json" --repo "$REPO"
# 31 nodes infers level 3: check_diagrams' step table under the block is not owed here, its
# branch rule still is
BIG='"flowchart TD\n" + "\n".join(f"  n{i} --> n{i+1}" for i in range(30))'
mut dg-big "$DG"'.update(kind="flowchart", tag="inferred", source='"$BIG"' + "\n  n30 --> pick{\"done?\"}")'
run 0 "a level-3 diagram does not owe check_diagrams' step table" check "$TMP/dg-big.json" --repo "$REPO"
hasnt "step table"
mut dg-big-nobranch "$DG"'.update(kind="flowchart", tag="inferred", source='"$BIG"')'
run 1 "a level-3 diagram still owes a shown branch" check "$TMP/dg-big-nobranch.json" --repo "$REPO"
has "diagram 'race-sequence': level 3 requires at least one shown branch"; count "FINDING" 1
mut dg-untyped "$DG"'["source"] = "pie title Notes\n  \"a\" : 1"'
run 1 "a source check_diagrams cannot type is a finding" check "$TMP/dg-untyped.json" --repo "$REPO"
has "diagram 'race-sequence': could not identify a diagram type"; count "FINDING" 1
mut dg-shape 'd["diagrams"] = d["diagrams"][:1]; d["diagrams"].append(dict(d["diagrams"][0])); d["diagrams"][0].update(kind="gantt", scenario="nope", ev=["e-nope"], tag="verified", caption=7); d["diagrams"][1]["sourc"] = d["diagrams"][1].pop("source")'
run 1 "kind, scenario, ev, tag, caption, a duplicate id and an unknown key are findings" check "$TMP/dg-shape.json" --repo "$REPO"
has "diagram 'race-sequence'.kind: must be one of sequence, flowchart, state, er, class, mindmap"
has "diagram 'race-sequence'.scenario: unknown scenario \"nope\""
has "diagram 'race-sequence'.ev: unknown evidence id 'e-nope'"
has "diagram 'race-sequence'.tag: must be 'inferred'"
has "diagram 'race-sequence'.caption: must be text"
has "diagrams\[1\].id: duplicate diagram id 'race-sequence'"
has "diagrams\[1\]: unknown key 'sourc' (did you mean 'source'?)"
mut dg-tagged 'd["diagrams"][0].pop("ev"); d["diagrams"][0]["tag"] = "inferred"'
run 0 "a diagram tagged inferred needs no ev" check "$TMP/dg-tagged.json" --repo "$REPO"
mut dg-notlist 'd["diagrams"] = {"race-sequence": d["diagrams"][0]}'
run 1 "diagrams that are not a list are a finding" check "$TMP/dg-notlist.json" --repo "$REPO"
has "diagrams: must be a list of diagrams"
mut dg-heavy 'd["diagrams"] = [dict(d["diagrams"][0], id="d%d" % i) for i in range(5)]'
run 1 "five diagrams are over the heavy budget" check "$TMP/dg-heavy.json" --repo "$REPO"
has "over budget (heavy): 5 diagrams, max 4"; count "FINDING" 1
mut dg-heavy-ok 'd["diagrams"] = [dict(d["diagrams"][0], id="d%d" % i) for i in range(4)]'
run 0 "four diagrams fit the heavy budget" check "$TMP/dg-heavy-ok.json" --repo "$REPO"
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); d["diagrams"].append(dict(d["diagrams"][0], id="third")); print(json.dumps(d))' "$FIX/all-actions.json" >"$TMP/dg-light.json"
run 1 "three diagrams are over the light budget" check "$TMP/dg-light.json" --repo "$REPO"
has "over budget (light): 3 diagrams, max 2"; count "FINDING" 1

echo "--- the same example under other conditions"
run 1 "example at --tier light is over budget" check "$EX" --repo "$REPO" --tier light
has "over budget (light): 3 scenarios, max 2"
has "over budget (light): 2 outlines, max 1"
has "NOTE compare is a heavy-tier field"
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); d["scenarios"][1].pop("fixed_by"); d["scenarios"][1]["open"]=True; print(json.dumps(d))' "$EX" >"$TMP/open.json"
run 0 "an issue marked open: true needs no fix" check "$TMP/open.json" --repo "$REPO"
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); d["scenarios"][1]["steps"][4].pop("hazard"); print(json.dumps(d))' "$EX" >"$TMP/nohz.json"
run 1 "dropping the declared hazard is caught" check "$TMP/nohz.json" --repo "$REPO"
has "scenario race step 4: undeclared hazard"
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); d["subject"]["kind"]="pr"; print(json.dumps(d))' "$EX" >"$TMP/pr.json"
run 1 "a pr subject without subject.sha is rejected" check "$TMP/pr.json" --repo "$REPO"
has "subject.kind pr needs subject.sha"
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); d["evidence"]["e-ttl"]["at"]="src/notes.js:99"; print(json.dumps(d))' "$EX" >"$TMP/far.json"
run 1 "a line past the end of the file is a bad anchor" check "$TMP/far.json" --repo "$REPO"
has "bad anchor: src/notes.js has 19 lines"
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); d["scenarios"][0]["steps"][4]["do"][0][3]="200 then 3 retries"; print(json.dumps(d))' "$EX" >"$TMP/reply.json"
run 1 "a reply label allows the status, not other digits" check "$TMP/reply.json" --repo "$REPO"
has "bare number '3'"; hasnt "bare number '200'"
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); d["title"]["ja"]="遅い読み取り 2 回"; print(json.dumps(d))' "$EX" >"$TMP/ja.json"
run 1 "a bare number in the ja text is caught too" check "$TMP/ja.json" --repo "$REPO"
has "title.ja: bare number '2'"
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); d["subject"]["pr"]=1479; d["title"]["en"]="PR 1479: a slow read writes a stale note back"; d["scenarios"][0]["steps"][4]["t"]="Reply; a 5xx or a 4xx skips the fill"; print(json.dumps(d))' "$EX" >"$TMP/pr-num.json"
run 0 "the subject's own PR number and HTTP classes (5xx, 4xx) are not bare numbers" check "$TMP/pr-num.json" --repo "$REPO"
hasnt "bare number"
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); d["subject"]["pr"]=1479; d["title"]["en"]="PR 1480 is stacked on this one"; d["subject"]["lede"]["en"]+=" See PR #1497 and #1227."; print(json.dumps(d))' "$EX" >"$TMP/pr-other.json"
run 0 "a reference to another PR or issue (PR 1480, PR #1497, #1227) is not a bare number" check "$TMP/pr-other.json" --repo "$REPO"
hasnt "bare number"
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); d["subject"]["pr"]=1479; d["title"]["en"]="PR 1497 moves 1497 items"; print(json.dumps(d))' "$EX" >"$TMP/pr-qty.json"
run 1 "the same digits as a quantity are still a bare number" check "$TMP/pr-qty.json" --repo "$REPO"
has "title.en: bare number '1497'"; count "FINDING" 1
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); d["subject"]["pr"]=1479; d["scenarios"][0]["steps"][4]["t"]="Reply within 15 min"; print(json.dumps(d))' "$EX" >"$TMP/untagged.json"
run 1 "an untagged '15 min' still fails" check "$TMP/untagged.json" --repo "$REPO"
has "bare number '15'"
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); d["scenarios"][0]["steps"][3]["t"]="TTL of {{ttl_typo}}"; print(json.dumps(d))' "$EX" >"$TMP/ph.json"
run 1 "a placeholder with no number is caught" check "$TMP/ph.json" --repo "$REPO"
has "unknown number '{{ttl_typo}}'"
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); d["scenarios"][0]["steps"][0]["evv"]=[]; print(json.dumps(d))' "$EX" >"$TMP/key.json"
run 1 "an unknown key gets a did-you-mean" check "$TMP/key.json" --repo "$REPO"
has "unknown key 'evv' (did you mean 'ev'?)"

python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); d["evidence"]["e-ttl"].pop("anchor"); d["evidence"]["e-no-version-check"].pop("git_grep"); print(json.dumps(d))' "$EX" >"$TMP/malformed.json"
run 1 "malformed evidence is a finding, not a crash" check "$TMP/malformed.json" --repo "$REPO"
hasnt "Traceback"; has "missing required key 'anchor'"
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); d["subject"]="a string"; print(json.dumps(d))' "$EX" >"$TMP/subj-str.json"
run 1 "a subject that is a string is a finding, not a crash" check "$TMP/subj-str.json" --repo "$REPO"
hasnt "Traceback"; has "subject: must be an object, got str"
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); d["subject"]["sha"]=12345678; print(json.dumps(d))' "$EX" >"$TMP/sha-int.json"
run 1 "a non-string subject.sha is a finding, not a crash" check "$TMP/sha-int.json" --repo "$REPO"
hasnt "Traceback"; has "subject.sha: must be a hex commit SHA"; count "FINDING" 1
# every value of the example swapped for a wrong type: check, build and reduce report, never raise
python3 - "$ROOT" "$EX" "$REPO" "$TMP" >"$OUT/r.out" 2>&1 <<'PY3'
import contextlib, copy, io, json, sys
root, ex, repo, tmp = sys.argv[1:]
sys.path.insert(0, root + "/scripts"); import flow
base = json.load(open(ex))
def paths(v, p=()):
    yield p
    for k, x in (v.items() if isinstance(v, dict) else enumerate(v) if isinstance(v, list) else ()):
        yield from paths(x, p + (k,))
crashes, runs = [], 0
for p in list(paths(base))[1:]:
    for wrong in ("s", 7, [[1]], {"x": 1}):
        d = copy.deepcopy(base); t = d
        for k in p[:-1]: t = t[k]
        t[p[-1]] = wrong
        open(tmp + "/wrong.json", "w").write(json.dumps(d))
        for argv in (["check", tmp + "/wrong.json", "--repo", repo], ["build", tmp + "/wrong.json", "--out", tmp + "/wrong-site"], ["reduce", tmp + "/wrong.json"]):
            runs += 1
            try:
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                    flow.main(argv)
            except Exception as e:
                crashes.append(f"{argv[0]} {p} = {wrong!r}: {type(e).__name__}: {e}")
print(f"{runs} runs, {len(crashes)} crash(es)"); print("\n".join(crashes[:5]))
sys.exit(1 if crashes else 0)
PY3
[ $? -eq 0 ] && ok "  every wrong-typed value is reported, never a traceback ($(head -1 "$OUT/r.out"))" || bad "  a wrong-typed value crashes flow.py"
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); d["scenarios"][2]["branch"]["at"]=99; print(json.dumps(d))' "$EX" >"$TMP/far-branch.json"
run 1 "branch.at past the source's steps is a finding" check "$TMP/far-branch.json" --repo "$REPO"
has "branch.at 99 is past the 7 step(s) of race"
echo "--- cache.set-if-fresh: writes when fresh, skips without a hazard when a write landed"
run 0 "reduce marks the skipped fill" reduce "$EX" --scenario fix-set-if-fresh
has "#4 active=cache hit=None caches={\"cache\": {}}"; has "SKIPPED cache.note:a."; hasnt "HAZARD"
python3 "$F" reduce "$EX" --scenario fix-set-if-fresh --json >"$OUT/sif.json" 2>&1
python3 - "$OUT/sif.json" >"$OUT/r.out" 2>&1 <<'PY2'
import json, sys
s = json.load(open(sys.argv[1]))["scenarios"]["fix-set-if-fresh"]
skip, fresh = s[4], s[6]
assert skip["skipped"] == [{"cache": "cache", "key": "note:a", "store": "db", "store_key": "notes/a", "read": "v1", "current": "v2"}], skip["skipped"]
assert "note:a" not in skip["caches"]["cache"] and skip["hazards"] == []
assert fresh["caches"]["cache"]["note:a"] == {"v": "v2", "stale": False, "src": ["db", "notes/a"]} and fresh["skipped"] == []
print("set-if-fresh ok")
PY2
[ $? -eq 0 ] && ok "  changed source: skipped, cache empty, no hazard; fresh source: written" || bad "  set-if-fresh states"
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); d["scenarios"][2]["steps"][0]["do"][0][3]="v1"; print(json.dumps(d))' "$EX" >"$TMP/sif-lit.json"
run 1 "set-if-fresh with a literal value is a finding" check "$TMP/sif-lit.json" --repo "$REPO"
has "cache.set-if-fresh needs a \$variable bound by db.read"; count "FINDING" 1
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); d["scenarios"][2]["steps"][0]["do"][0][3]="$nope"; print(json.dumps(d))' "$EX" >"$TMP/sif-unbound.json"
run 1 "set-if-fresh with an unbound variable is a reducer finding" check "$TMP/sif-unbound.json" --repo "$REPO"
has "cache.set-if-fresh: variable '\$nope' is unbound"
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); d["scenarios"][2]["steps"][0]["hazard"]="stale-writeback"; print(json.dumps(d))' "$EX" >"$TMP/sif-hz.json"
run 1 "declaring a hazard on a guarded fill is a contradiction" check "$TMP/sif-hz.json" --repo "$REPO"
has "hazard stale-writeback is declared but not produced"

echo "--- unreadable input exits 2"
printf '{ not json' >"$TMP/broken.json"
run 2 "invalid JSON" check "$TMP/broken.json"
has "cannot read"
run 2 "missing file" check "$TMP/nope.json"
printf '{"schema": 2}' >"$TMP/s2.json"
run 2 "schema other than 1" check "$TMP/s2.json"
mkdir -p "$TMP/nogit"
( cd "$TMP/nogit" && python3 "$F" check "$EX" ) >"$OUT/r.out" 2>&1
[ $? -eq 2 ] && ok "evidence outside a git repo exits 2" || bad "evidence outside a git repo"
has "not a git repository"

echo "--- reducer and golden states"
run 0 "reduce prints every step" reduce "$EX" --scenario race
count "^  #" 7
has "#4 active=cache"
run 2 "reduce with an unknown scenario exits 2" reduce "$EX" --scenario nope
run 1 "reduce refuses a structurally bad file" reduce "$FIX/bad/unknown-action.json"
# tests/flow/states.json = {"schema":1, "cases":[{"file", "scenarios"}]}, each case the
# `reduce <file> --json` output; regenerate with the same python block after a reducer change.
python3 - "$ROOT" "$FIX/states.json" >"$OUT/r.out" 2>&1 <<'PY'
import json, pathlib, subprocess, sys
root, golden = pathlib.Path(sys.argv[1]), json.load(open(sys.argv[2]))
bad = 0
for case in golden["cases"]:
    out = subprocess.run([sys.executable, str(root / "scripts/flow.py"), "reduce",
                          str(root / case["file"]), "--json"], capture_output=True, text=True)
    now = json.loads(out.stdout)["scenarios"]
    if now != case["scenarios"]:
        bad = 1; print(f"golden drift: {case['file']}")
print("cases:", ", ".join(c["file"] for c in golden["cases"]))
sys.exit(bad)
PY
[ $? -eq 0 ] && ok "states.json matches the reducer for every case" || bad "states.json drifted from the reducer"
has "stale-writeback.json"; has "all-actions.json"; has "bulk-import.json"
if command -v node >/dev/null 2>&1; then
  node --test "$FIX/reduce.test.mjs" >"$OUT/r.out" 2>&1
  [ $? -eq 0 ] && ok "JS player reducer equals flow.py on every golden case (node --test)" || bad "JS reducer drifted from flow.py"
  has "fail 0"
else
  echo "  SKIP JS reducer parity: node not installed"
fi

echo "--- build"
run 2 "build without engine assets exits 2" build "$EX" --out "$TMP/site" --assets "$TMP/no-assets"
has "engine assets not found"
mkdir -p "$TMP/assets"
printf '<title>{{flow_title}}</title><style>{{flow_css}}</style><script>{{flow_js}}</script><script type="application/json" id="flow-data">{{flow_data}}</script><p>{{flow_tier}}</p>' >"$TMP/assets/shell.html"
printf 'var s = "</script>";' >"$TMP/assets/flow-player.js"
printf 'body{}' >"$TMP/assets/flow-player.css"
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); d["subject"]["lede"]["en"]+=" </script><!--"; print(json.dumps(d))' "$EX" >"$TMP/esc.json"
run 0 "build inlines the assets" build "$TMP/esc.json" --out "$TMP/site" --assets "$TMP/assets"
python3 - "$TMP/site/index.html" >"$OUT/r.out" 2>&1 <<'PY'
import json, re, sys
page = open(sys.argv[1]).read()
data = re.search(r'<script type="application/json" id="flow-data">(.*?)</script>', page, re.S).group(1)
assert "</" not in data and "<!--" not in data, "unescaped < in data"
d = json.loads(data)
assert d["tier"] == "heavy" and d["scenario"]["subject"]["lede"]["en"].endswith("</script><!--")
assert '"<\\/script>"' in page, "</script in JS not escaped"
assert "{{flow_" not in page and "<p>heavy</p>" in page
print("build ok")
PY
[ $? -eq 0 ] && ok "  data round-trips with every < escaped; JS </script escaped" || bad "  build escaping"
printf '<html></html>' >"$TMP/assets/shell.html"
run 2 "a shell without the tokens exits 2" build "$EX" --out "$TMP/site2" --assets "$TMP/assets"
has "shell.html lacks"
run 1 "build refuses a structurally bad scenario" build "$FIX/bad/wrong-arity.json" --out "$TMP/site3" --assets "$TMP/assets"

echo "--- build refuses what check rejects at the same tier"
run 1 "build --tier light refuses the example check --tier light rejects" build "$EX" --tier light --out "$TMP/refused"
has "over budget (light): 3 scenarios, max 2"; has "flow build: refused"
[ ! -e "$TMP/refused/index.html" ] && ok "  no page written" || bad "  a refused build wrote index.html"
python3 "$F" check "$EX" --tier light --repo "$REPO" | grep FINDING | sort >"$TMP/check.f"
python3 "$F" build "$EX" --tier light --repo "$REPO" --out "$TMP/refused" 2>&1 | grep FINDING | sort >"$TMP/build.f"
[ -s "$TMP/check.f" ] && cmp -s "$TMP/check.f" "$TMP/build.f" && ok "  build reports the same findings as check" || bad "  build and check findings differ"
run 1 "build refuses a bare number in prose" build "$TMP/ja.json" --out "$TMP/refused"
has "title.ja: bare number '2'"
run 0 "build skips evidence without --repo" build "$TMP/far.json" --out "$TMP/far-site"
run 1 "build --repo checks evidence too" build "$TMP/far.json" --repo "$REPO" --out "$TMP/far-site"
has "bad anchor: src/notes.js has 19 lines"

echo "--- build with the real engine: tier in the data, the .md export"
# the example within the light budget: the happy path dropped, compare is heavy-only
LIGHT="$TMP/stale-writeback-light.json"
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); d["scenarios"]=d["scenarios"][1:]; d.pop("compare", None); d["outline"]=d["outline"][:1]; print(json.dumps(d))' "$EX" >"$LIGHT"
run 0 "build --tier light writes index.html and explain.md" build "$LIGHT" --tier light --out "$TMP/real-light"
has "(tier light)"
python3 - "$TMP/real-light" >"$OUT/r.out" 2>&1 <<'PY2'
import json, pathlib, re, sys
d = pathlib.Path(sys.argv[1])
page = (d / "index.html").read_text()
data = json.loads(re.search(r'<script type="application/json" id="flow-data">(.*?)</script>', page, re.S).group(1))
assert data["tier"] == "light" and 'data-tier="light"' in page and "{{flow_" not in page
md = (d / "explain.md").read_text()
assert md.startswith("# Notes service: a slow read writes a stale note back into the cache\n"), md[:80]
for want in ("## A PATCH lands between", "| # | what happens | state after | evidence |",
             "**HAZARD stale-writeback**", "fill skipped: db[notes/a] changed", "Steps 1–4 are the same as `race`",
             "## Decision", "(chosen)", "| `cache_ttl` | 300 s | verified | `src/notes.js:2` |", "the TTL of 300 s runs out",
             "## Before you watch", "**A reader sees the note an editor just saved", "In this PR:", "Not in this PR:",
             "| GET /notes/:id | route | `race` (A PATCH lands", "## Terms", "| `TTL` | How long a cache entry lives",
             "## Workflow outline", "`getNote(db, cache, id)`, animated in `race`:",
             "cached = cache.get(cacheKey(id))  # step 1", "`race` · race · origin: in-code · severity high",
             "Step 2:\n\n```\nnote = db.query(", "Step 5:\n\n```\ncache.set(cacheKey(id)", "Step 5:\n\n```\ncached_version"):
    assert want in md, want
assert "{{" not in md, "unfilled placeholder in explain.md"
tldr = ("> **What:** Shows how a reader can keep seeing a note an editor has already changed.\n>\n"
        "> **How:** A read fills the cache from the database; an edit writes the database and then clears the cache entry.\n>\n"
        "> **Watch out:** An edit that lands between a read and its cache fill leaves the old note cached until the TTL of 300 s runs out.\n\n"
        "GET reads the cache")
assert md.index("\n\n") + 2 == md.index(tldr), "the tldr block sits right after the H1, then the lede"
assert md.index(tldr) < md.index("| subject |"), "tldr before the lede table"
assert "### The notes service at a glance: its parts, grouped\n\n```mermaid\nmindmap\n  %% level: 1\n  root((Notes service))" in md
assert md.index("## Before you watch") < md.index("## Terms") < md.index("## Diagrams") < md.index("## Workflow outline") < md.index("## Map")
assert md.index("| generated |") < md.index("## Contents") < md.index("## Before you watch"), "Contents sits under the lede table"
contents = md[md.index("## Contents"):md.index("## Before you watch")]
links = re.findall(r"^\| \[(.+?)\]\(#([^)]+)\) \| (.+) \|$", contents, re.M)
after = [h for h in re.findall(r"^## (.+)$", md[md.index("## Before you watch"):], re.M)]
assert [t for t, _, _ in links] == after, (links, after)
for want in ("| [Before you watch](#before-you-watch) | what the change does for a user",
             "| [Diagrams](#diagrams) | the flow at a glance, as diagrams |",
             "| [A PATCH lands between a GET's read and its cache fill](#a-patch-lands-between-a-gets-read-and-its-cache-fill) | race scenario `race`",
             "| [Numbers](#numbers) |"):
    assert want in contents, want
for want in ("### The race as a sequence: who calls whom, in what order\n\n```mermaid\nsequenceDiagram\n  participant R as Reader",
             "  A-->>R: 200 OK, the old note\n```\n\nRead top to bottom.",
             "Animated in `race`. Evidence: `src/routes.js:4`, `src/notes.js:7`"):
    assert want in md, want
assert "What-if:" not in md, "no what-if banner on an in-code issue"
assert data["snippets"] == {}, "no --repo, no snippets"
print("md ok")
PY2
[ $? -eq 0 ] && ok "  page carries tier light; explain.md has tables, hazard, skip, decision, filled numbers" || bad "  light build / md export"
run 0 "build --tier heavy overrides nothing else" build "$BULK" --tier heavy --out "$TMP/real-heavy"
grep -q 'data-tier="heavy"' "$TMP/real-heavy/index.html" && ok "  heavy page carries tier heavy" || bad "  heavy tier missing"
grep -q '^## Plan B under load' "$TMP/real-heavy/explain.md" && ok "  bulk-import explain.md has every scenario" || bad "  bulk md"
python3 - "$TMP/real-heavy/explain.md" >"$OUT/r.out" 2>&1 <<'PY7'
import sys
md = open(sys.argv[1]).read()
assert "## Diagrams\n\n### Plan B as a flow: one file in, three queues out\n\n```mermaid\nflowchart LR\n" in md
assert "Animated in `plan-b`. Evidence: *inferred*" in md
assert "| [Diagrams](#diagrams) |" in md and "| [Before you watch]" not in md, "rows only for sections present"
PY7
[ $? -eq 0 ] && ok "  bulk-import explain.md fences its flowchart, marks it inferred, lists only present sections" || bad "  bulk md diagrams / contents"
python3 "$F" build "$TMP/new/demo-flow.json" --out "$TMP/starter-site" >/dev/null 2>&1
grep -q '^| \[Workflow outline\](#workflow-outline) |' "$TMP/starter-site/explain.md" && ! grep -q 'Diagrams' "$TMP/starter-site/explain.md" \
  && ok "  a page with no diagrams has no Diagrams section or row" || bad "  starter md contents"
! grep -q '^> \*\*What:\*\*' "$TMP/starter-site/explain.md" && ok "  a page with no tldr has no tldr block" || bad "  starter md tldr"
grep -q '^> \*\*Watch out:\*\* Both plans queue' "$TMP/real-heavy/explain.md" && ok "  bulk-import explain.md carries its plain-string tldr" || bad "  bulk md tldr"
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); d["scenarios"][2]["title"]="Map"; d["diagrams"][0]["source"]+="\n  %% a ``` fence in a comment"; print(json.dumps(d))' "$EX" >"$TMP/dup-heading.json"
run 0 "build with a scenario titled like a fixed section" build "$TMP/dup-heading.json" --out "$TMP/dup-heading"
grep -q '^| \[Map\](#map-1) | fix scenario `fix-set-if-fresh`' "$TMP/dup-heading/explain.md" && ok "  a repeated heading links to its -1 anchor" || bad "  duplicate heading anchor"
grep -q '^````mermaid$' "$TMP/dup-heading/explain.md" && ok "  a source holding a fence gets a longer fence" || bad "  fence length"
grep -q '^> What-if: this is not in the code. It shows why the real design is the way it is.$' "$TMP/real-heavy/explain.md" \
  && grep -q 'failure · origin: what-if · severity low' "$TMP/real-heavy/explain.md" \
  && ok "  a what-if issue carries its origin and the what-if banner" || bad "  what-if banner / origin in md"

echo "--- build: real code snippets come from git, never from the scenario"
run 0 "build without --repo still succeeds" build "$EX" --out "$TMP/nosnip"
has "real code for 0 of 12 cited line(s) (no --repo given)"
run 0 "build --repo reads the cited lines from git" build "$EX" --repo "$REPO" --out "$TMP/snip"
hasnt "real code for"
python3 - "$TMP/snip/index.html" "$SHA" >"$OUT/r.out" 2>&1 <<'PY4'
import json, re, sys
page, sha = open(sys.argv[1]).read(), sys.argv[2]
d = json.loads(re.search(r'<script type="application/json" id="flow-data">(.*?)</script>', page, re.S).group(1))
sn = d["snippets"]
g = sn["e-cache-get"]
assert (g["path"], g["sha"], g["start"], g["hl"]) == ("src/notes.js", sha, 4, 7), g
assert len(g["lines"]) == 9 and "cache.get(cacheKey(id))" in g["lines"][g["hl"] - g["start"]], g
t = sn["e-ttl"]
assert (t["start"], t["hl"], len(t["lines"])) == (1, 2, 7), t  # clamped at the top of the file
f = sn["e-fill-if-fresh"]
assert (f["start"], f["hl"], len(f["lines"])) == (2, 5, 7), f  # clamped at the bottom
assert "e-no-version-check" not in sn, "an absence has no snippet"
assert len(sn) == 12, sorted(sn)
print("snippets ok")
PY4
[ $? -eq 0 ] && ok "  snippets: path, pinned sha, line-3..line+5 clamped, the cited line is hl, none for an absence" || bad "  snippet payload"
python3 - "$EX" "$TMP/off-by-one.json" <<'PY5'
import json, sys
d = json.load(open(sys.argv[1]))
d["evidence"]["e-cache-get"]["at"] = "src/notes.js:8"  # one line below the anchor, inside the window
json.dump(d, open(sys.argv[2], "w"))
PY5
run 0 "build --repo with a citation one line off the anchor" build "$TMP/off-by-one.json" --repo "$REPO" --out "$TMP/snip-off"
python3 - "$TMP/snip-off/index.html" >"$OUT/r.out" 2>&1 <<'PY6'
import json, re, sys
d = json.loads(re.search(r'<script type="application/json" id="flow-data">(.*?)</script>', open(sys.argv[1]).read(), re.S).group(1))
g = d["snippets"]["e-cache-get"]
assert g["hl"] == 7 and "cache.get(cacheKey(id))" in g["lines"][g["hl"] - g["start"]], g
PY6
[ $? -eq 0 ] && ok "  snippets: the highlight lands on the line holding the anchor, not the off-by-one cited line" || bad "  snippet highlight follows the anchor"
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); d["evidence"]["e-ttl"]={"at": "web/page.js:2", "anchor": "const page"}; print(json.dumps(d))' "$EX" >"$TMP/snip-esc.json"
run 0 "a cited line holding </script builds" build "$TMP/snip-esc.json" --repo "$REPO" --out "$TMP/snip-esc"
python3 - "$TMP/snip-esc/index.html" >"$OUT/r.out" 2>&1 <<'PY5'
import json, re, sys
page = open(sys.argv[1]).read()
data = re.search(r'<script type="application/json" id="flow-data">(.*?)</script>', page, re.S).group(1)
assert "</" not in data and "<!--" not in data, "unescaped < in snippet data"
assert json.loads(data)["snippets"]["e-ttl"]["lines"][1] == 'const page = "</script><!--";'
print("escape ok")
PY5
[ $? -eq 0 ] && ok "  </script and <!-- inside a snippet line stay escaped and round-trip" || bad "  snippet escaping"

echo "--- system map: the one picture of how the parts group and connect"
SYS="$FIX/system"
# the code-change subject is the stale-writeback example plus a system block (an overlay), not a copy of it
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); d.update(json.load(open(sys.argv[2]))); json.dump(d, open(sys.argv[3], "w"))' "$EX" "$SYS/ab/stale-writeback.overlay.json" "$TMP/pr-stale-cache.json"
for f in pr-stale-cache module-notes concept-two-phase-commit process-expense-approval large-platform; do
  file="$SYS/$f.json"; [ "$f" = pr-stale-cache ] && file="$TMP/pr-stale-cache.json"
  run 0 "system/$f passes check" check "$file" --repo "$REPO"
  has "0 finding(s)"
done
# a clean fixture with one defect seeded by a python statement acting on `d` (the doc) and `s` (its system)
expect_sys() {  # <name> <python> <message>; the base is module-notes (light, two groups, four links)
  python3 - "$SYS/module-notes.json" "$TMP/sys-$1.json" "$2" <<'E'
import json, sys
d = json.load(open(sys.argv[1])); s = d["system"]
exec(sys.argv[3])
json.dump(d, open(sys.argv[2], "w"))
E
  run 1 "system/$1" check "$TMP/sys-$1.json" --repo "$REPO"
  has "$3"; count "FINDING" 1
}
expect_sys unknown-endpoint   's["links"][0]["to"] = "nots"'                                   'unknown part or group "nots"'
expect_sys duplicate-id       's["items"][1]["items"].append({"id": "routes", "label": "Again"})' "duplicate id 'routes'"
expect_sys link-no-evidence   'del s["links"][0]["ev"]'                                        "link has no evidence: cite ev ids or tag it inferred"
expect_sys link-unknown-ev    's["links"][0]["ev"] = ["nope"]'                                 "unknown evidence id 'nope'"
expect_sys label-too-long     's["items"][0]["items"][0]["label"] = "x" * 29'                  "29 characters, max 28: it must fit its box"
expect_sys label-too-long-ja  's["items"][0]["items"][0]["label"] = {"en": "ok", "ja": "長" * 29}' "label.ja: 29 characters, max 28"
expect_sys unknown-style      's["links"][0]["style"] = "fast"'                                'must be one of call, data, async, watch, risk'
expect_sys unknown-key        's["links"][0]["lable"] = "x"'                                   "unknown key 'lable' (did you mean 'label'?)"
expect_sys nested-link        's["links"][0] = {"from": "code", "to": "routes", "tag": "inferred"}' "are nested, so the link has nowhere to go"
expect_sys duplicate-link     's["links"].append(dict(s["links"][0]))'                         "duplicate link routes -> notes"
expect_sys no-links           's["links"] = []'                                                "a map with no connection shows no flow"
expect_sys empty-group        's["items"].append({"id": "emp", "label": "Empty", "items": []})' "a group needs at least one item"
expect_sys too-deep           's["items"] = [{"id": "g1", "label": "A", "items": [{"id": "g2", "label": "B", "items": [{"id": "g3", "label": "C", "items": [{"id": "g4", "label": "D", "items": [{"id": "deep", "label": "Deep"}]}]}]}]}, {"id": "q", "label": "Q"}]; s["links"] = [{"from": "deep", "to": "q", "tag": "inferred"}]' "groups nest more than 3 deep"
expect_sys journey-past-end   's["journey"] = [{"title": "One step"}]; s["links"][0]["n"] = 1; s["links"][1]["n"] = 2' "step 2 is past the end of the journey (1 step(s))"
expect_sys journey-no-link    's["journey"] = [{"title": "One"}, {"title": "Two"}]; s["links"][0]["n"] = 1' "journey step 2 has no link: give a link n: 2"
expect_sys journey-bad-scene  's["journey"] = [{"title": "One", "scenario": "nope"}]; s["links"][0]["n"] = 1' 'unknown scenario "nope"'
expect_sys journey-bare-num   's["journey"] = [{"title": "It retries 3 times"}]; s["links"][0]["n"] = 1' "bare number '3' in prose"
expect_sys journey-jargon     's["journey"] = [{"title": "It calls getNote first"}]; s["links"][0]["n"] = 1' "jargon in journey step title: 'getNote'"
expect_sys over-budget-light  's["items"] = [{"id": "p%d" % i, "label": chr(97 + i) * 3} for i in range(21)]; s["links"] = [{"from": "p0", "to": "p1", "tag": "inferred"}]' "over budget (light): 21 parts, max 20"
python3 - "$SYS/module-notes.json" "$TMP/sys-no-system-asset.json" <<'E'
import json, sys
d = json.load(open(sys.argv[1])); d["system"]["items"][0]["items"][0]["label"] = {"en": "Routes", "ja": "ルート"}; json.dump(d, open(sys.argv[2], "w"))
E
run 0 "system: a label with both languages passes" check "$TMP/sys-no-system-asset.json" --repo "$REPO"

echo "--- system map: build, the markdown export, and pages without a map stay as they were"
run 0 "build a page with a system map" build "$TMP/pr-stale-cache.json" --repo "$REPO" --out "$TMP/site-system"
grep -q 'const SystemMap' "$TMP/site-system/index.html" && ok "  the page carries the layout code" || bad "  no layout code in a page with a system map"
run 0 "build a page without one" build "$EX" --repo "$REPO" --out "$TMP/site-nosystem"
grep -q 'const SystemMap' "$TMP/site-nosystem/index.html" && bad "  a page with no system map carries the layout code (every page grows)" || ok "  a page without a system map carries none of it"
run 1 "build refuses a system map that check rejects" build "$TMP/sys-no-links.json" --repo "$REPO" --out "$TMP/site-refused"
MD="$TMP/site-system/explain.md"
grep -q '^## System map' "$MD" && ok "  explain.md has a System map section" || bad "  explain.md has no System map section"
grep -q '| \[System map\](#system-map) |' "$MD" && ok "  the Contents table lists it" || bad "  Contents lacks System map"
python3 - "$MD" <<'E' && ok "  the mermaid export is balanced: every subgraph has its end, every link its two ends" || bad "  the mermaid export is unbalanced"
import re, sys
t = open(sys.argv[1]).read()
src = t.split("```mermaid", 1)[1].split("```", 1)[0].strip().splitlines()
assert src[0].strip() == "flowchart LR"
opens = sum(1 for l in src if l.strip().startswith("subgraph ")); ends = sum(1 for l in src if l.strip() == "end")
assert opens == ends >= 1, (opens, ends)
ids = set(re.findall(r"^\s*(?:subgraph )?(n_\w+)\[", "\n".join(src), re.M))
for l in src:
    m = re.match(r"^\s*(n_\w+) [-=.>]+(?:\|[^|]*\|)? (n_\w+)$", l)
    if m: assert m.group(1) in ids and m.group(2) in ids, l
assert any("|" in l for l in src)
E
grep -q '^| 4 | It then fills the cache' "$MD" && ok "  the journey table keeps its order and numbers" || bad "  journey table lost its numbers"
# the same input builds the same page twice
python3 "$F" build "$TMP/pr-stale-cache.json" --repo "$REPO" --out "$TMP/site-system2" >/dev/null 2>&1
cmp -s "$TMP/site-system/index.html" "$TMP/site-system2/index.html" && cmp -s "$MD" "$TMP/site-system2/explain.md" && ok "  building twice gives the same bytes" || bad "  the build is not deterministic"

echo "--- readable layout: opt-in per page; plain words for the outline and the journey, one vocabulary"
# the same subject twice: classic (no layout key) and readable (an overlay adds layout, says, why and the map's names)
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); d.update(json.load(open(sys.argv[2]))); json.dump(d, open(sys.argv[3], "w"))' "$EX" "$SYS/ab/stale-writeback.readable.overlay.json" "$TMP/pr-stale-readable.json"
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); d.update(json.load(open(sys.argv[2]))); json.dump(d, open(sys.argv[3], "w"))' "$SYS/concept-two-phase-commit.json" "$SYS/ab/concept-two-phase-commit.readable.overlay.json" "$TMP/rd-concept.json"
run 0 "readable pr-stale-cache passes check" check "$TMP/pr-stale-readable.json" --repo "$REPO"
has "0 finding(s)"
run 0 "readable concept passes check" check "$TMP/rd-concept.json" --repo "$REPO"
has "0 finding(s)"
# one defect seeded by a python statement acting on `d` (the doc) and `s` (its system)
expect_rd() {  # <name> <base file> <python> <message>
  python3 - "$2" "$TMP/rd-$1.json" "$3" <<'E'
import json, sys
d = json.load(open(sys.argv[1])); s = d["system"]
exec(sys.argv[3])
json.dump(d, open(sys.argv[2], "w"))
E
  run 1 "readable/$1" check "$TMP/rd-$1.json" --repo "$REPO"
  has "$4"; count "FINDING" "${5:-1}"
}
expect_rd bad-layout      "$TMP/rd-concept.json"         'd["layout"] = "fancy"'                                          "must be one of classic, readable"
expect_rd no-why          "$TMP/rd-concept.json"         'del s["journey"][0]["why"]'                                     "readable layout: a journey step needs why"
expect_rd why-too-long    "$TMP/rd-concept.json"         's["journey"][0]["why"] = "word " * 41'                          "205 characters, max 200"
expect_rd why-jargon      "$TMP/rd-concept.json"         's["journey"][0]["why"] = "It then calls getNote on the store."' "jargon in journey step: 'getNote'"
expect_rd why-bare-num    "$TMP/rd-concept.json"         's["journey"][0]["why"] = "It retries 3 times before giving up."' "bare number '3' in prose"
expect_rd node-not-on-map "$TMP/rd-concept.json"         'd["nodes"][0]["label"] = "Somebody else"'                       "is not a name on the system map"
expect_rd no-says         "$TMP/pr-stale-readable.json"  'del d["outline"][0]["lines"][0]["says"]'                        "readable layout: an outline line needs says"
expect_rd says-too-long   "$TMP/pr-stale-readable.json"  'd["outline"][0]["lines"][0]["says"] = "word " * 30'             "150 characters, max 140"
expect_rd says-jargon     "$TMP/pr-stale-readable.json"  'd["outline"][0]["lines"][0]["says"] = "Call cacheKey and look it up."' "jargon in outline sentence: 'cacheKey'"
expect_rd says-bare-num   "$TMP/pr-stale-readable.json"  'd["outline"][0]["lines"][0]["says"] = "Keep it for 60 seconds."' "bare number '60' in prose"
# a page that says nothing about layout is a classic page: no says, no why, no vocabulary rule
python3 - "$TMP/pr-stale-readable.json" "$TMP/rd-classic-again.json" <<'E'
import json, sys
d = json.load(open(sys.argv[1])); del d["layout"]
for o in d["outline"]:
    for l in o["lines"]: l.pop("says", None)
for st in d["system"]["journey"]: st.pop("why", None)
d["nodes"][2]["label"] = "notes-api"
json.dump(d, open(sys.argv[2], "w"))
E
run 0 "no layout key: a classic page needs no says, no why and no map names" check "$TMP/rd-classic-again.json" --repo "$REPO"
has "0 finding(s)"
run 0 "build the readable page" build "$TMP/pr-stale-readable.json" --tier heavy --repo "$REPO" --out "$TMP/site-readable"
RMD="$TMP/site-readable/explain.md"
grep -q '^| in plain words | the code | where it plays out |' "$RMD" && ok "  explain.md: the outline is a table of sentences, code and step titles" || bad "  explain.md: no plain-words outline table"
grep -q 'what happens and why | connections' "$RMD" && ok "  explain.md: the journey table has its what-happens column" || bad "  explain.md: the journey table lacks the why column"
grep -q '# step [0-9]' "$RMD" && bad "  explain.md: a readable outline still ends lines with # step N" || ok "  explain.md: a readable outline no longer ends lines with # step N"
run 0 "build the classic page (no layout key)" build "$TMP/rd-classic-again.json" --tier heavy --repo "$REPO" --out "$TMP/site-classic-again"
grep -q 'in plain words' "$TMP/site-classic-again/explain.md" && bad "  a classic page grew the plain-words table" || ok "  a classic page's explain.md has no plain-words table"
grep -q '# step 1' "$TMP/site-classic-again/explain.md" && ok "  a classic page keeps its # step N outline" || bad "  a classic page lost its # step N outline"

echo "--- part cards and deeper pages: a card per part, a page behind a card, a way back"
TREE="$TMP/tree"; mkdir -p "$TREE/two-phase-commit" "$TREE/inside-the-coordinator"
python3 - "$TMP/rd-concept.json" "$SYS/module-notes.json" "$TREE" "$SYS/ab/module-notes.readable.overlay.json" <<'E'
import json, sys
d = json.load(open(sys.argv[1])); items = {}
def walk(its):
    for n in its:
        items[n["id"]] = n
        walk(n.get("items", []))
walk(d["system"]["items"])
items["coord"]["about"] = {"does": "Runs the whole change: asks everyone, collects the answers and announces the result.",
    "takes": "A request to change several databases together", "gives": "One decision for everyone: commit or cancel",
    "why": "Without one place deciding, each database could decide differently.", "tag": "inferred",
    "open": {"page": "inside-the-coordinator", "title": "Inside the coordinator"}}
items["clog"]["about"] = {"does": "Writes the decision down before anyone is told, so a crash cannot make the coordinator forget it.", "tag": "inferred"}
json.dump(d, open(sys.argv[3] + "/two-phase-commit/scenario.json", "w"))
k = json.load(open(sys.argv[2])); k.update(json.load(open(sys.argv[4])))
k["title"] = "Inside the coordinator"
k["parent"] = {"page": "two-phase-commit", "part": "coord", "title": d["title"]}
json.dump(k, open(sys.argv[3] + "/inside-the-coordinator/scenario.json", "w"))
E
run 0 "a readable page with part cards passes check" check "$TREE/two-phase-commit/scenario.json" --repo "$REPO"
has "0 finding(s)"
run 0 "the page behind a card passes check" check "$TREE/inside-the-coordinator/scenario.json" --repo "$REPO"
has "0 finding(s)"
P="$TREE/two-phase-commit/scenario.json"
expect_rd about-no-readable "$P" 'del d["layout"]'                                                        "part cards belong to the readable layout" 2
expect_rd about-no-does     "$P" 'del s["items"][0]["about"]["does"]'                                    "missing required key 'does'"
expect_rd about-too-long    "$P" 's["items"][0]["about"]["does"] = "word " * 33'                         "165 characters, max 160"
expect_rd about-jargon      "$P" 's["items"][0]["about"]["does"] = "It calls getNote first."'            "jargon in part card: 'getNote'"
expect_rd about-bare-num    "$P" 's["items"][0]["about"]["does"] = "It waits 5 seconds."'                "bare number '5' in prose"
expect_rd about-no-evidence "$P" 'del s["items"][0]["about"]["tag"]'                                     "part card has no evidence: cite ev ids or tag it inferred"
expect_rd about-bad-page    "$P" 's["items"][0]["about"]["open"]["page"] = "Not A Slug"'                 "must be the folder name of another explain page"
expect_rd about-unknown-key "$P" 's["items"][0]["about"]["doese"] = "x"'                                 "unknown key 'doese' (did you mean 'does'?)"
expect_rd parent-bad-page   "$TREE/inside-the-coordinator/scenario.json" 'd["parent"]["page"] = "Bad Page"' "parent.page: must be the folder name"
run 0 "flow links: the pages open each other and point back" links "$TREE"
has "0 finding(s)"
cp -R "$TREE" "$TMP/tree-broken"; python3 -c 'import json,sys; p=sys.argv[1]; d=json.load(open(p)); del d["parent"]; json.dump(d, open(p, "w"))' "$TMP/tree-broken/inside-the-coordinator/scenario.json"
run 1 "flow links: a page that does not point back is found" links "$TMP/tree-broken"
has "but its parent says None:None"
rm -rf "$TMP/tree-broken/inside-the-coordinator"
run 1 "flow links: a card that opens a missing page is found" links "$TMP/tree-broken"
has "which is not a page under"
run 0 "build the page with cards" build "$P" --tier heavy --repo "$REPO" --out "$TREE/two-phase-commit"
run 0 "build the page behind the card" build "$TREE/inside-the-coordinator/scenario.json" --tier heavy --repo "$REPO" --out "$TREE/inside-the-coordinator"
grep -q '^## The parts' "$TREE/two-phase-commit/explain.md" && ok "  explain.md has The parts" || bad "  explain.md has no The parts section"
grep -q '| \[The parts\](#the-parts) |' "$TREE/two-phase-commit/explain.md" && ok "  the Contents table lists it" || bad "  Contents lacks The parts"
grep -q '\[Inside the coordinator\](../inside-the-coordinator/explain.md)' "$TREE/two-phase-commit/explain.md" && ok "  a card links to its page in explain.md" || bad "  no link from the card to its page in explain.md"
grep -q '^\[← ' "$TREE/inside-the-coordinator/explain.md" && ok "  the deeper page links back in explain.md" || bad "  no way back in the deeper page's explain.md"

echo "--- cognitive & visual learning: callouts, visual_aids, working memory, light checks, evolution, lenses, XSS"
# explain-cognitive-learning/AC-7: opt-in flow new --evolution
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); sys.exit(0 if "evolution" not in d else 1)' "$TMP/new/demo-flow.json" \
  && ok "default flow new omits evolution" || bad "default flow new unexpectedly includes evolution"
run 0 "flow new --evolution writes an opt-in starter" new demo-evo --evolution --out "$TMP/new/demo-evo.json"
run 0 "flow new --evolution starter passes check" check "$TMP/new/demo-evo.json"
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); st=d.get("evolution",{}).get("stages",[]); sys.exit(0 if len(st)==2 and st[0]["version"]=="v1" and st[1]["version"]=="v2" else 1)' "$TMP/new/demo-evo.json" \
  && ok "  --evolution starter has a 2-stage v1/v2 evolution block" || bad "  --evolution starter shape"
python3 - "$TMP/starter-site/index.html" "$TMP/starter-site/explain.md" <<'E' && ok "  page without evolution emits zero evolution payload or markdown" || bad "  evolution leaked onto starter page"
import json, re, sys
page, md = open(sys.argv[1]).read(), open(sys.argv[2]).read()
data = json.loads(re.search(r'<script type="application/json" id="flow-data">(.*?)</script>', page, re.S).group(1))
assert "evolution" not in data["scenario"], "evolution key in flow-data"
assert "id=\"sec-evolution\"" not in page and "Solution evolution" not in md, "evolution leaked"
E

# explain-cognitive-learning/AC-3: step.callouts & sys-part.callout
mut co-ok 'd["scenarios"][0]["steps"][0]["callouts"]=[{"node":"cache","text":{"en":"Empty cache sends the read to storage.","ja":"空なので保管先へ進む"}},{"node":"api","text":"TTL is {{cache_ttl}}."}]'
run 0 "valid step.callouts (1-3, bilingual, placeholder) passes" check "$TMP/co-ok.json" --repo "$REPO"
has "0 finding(s)"
mut co-empty 'd["scenarios"][0]["steps"][0]["callouts"]=[]'
run 1 "empty step.callouts [] is rejected" check "$TMP/co-empty.json" --repo "$REPO"
has "must be a list of 1-3 callouts"; count "FINDING" 1
mut co-four 'd["scenarios"][0]["steps"][0]["callouts"]=[{"node":n,"text":"Note."} for n in ("reader","editor","api","cache")]'
run 1 "4 step.callouts exceeds max 3" check "$TMP/co-four.json" --repo "$REPO"
has "must be a list of 1-3 callouts"; count "FINDING" 1
mut co-dup 'd["scenarios"][0]["steps"][0]["callouts"]=[{"node":"cache","text":"First."},{"node":"cache","text":"Second."}]'
run 1 "duplicate node in step.callouts is rejected" check "$TMP/co-dup.json" --repo "$REPO"
has "duplicate callout for node 'cache'"; count "FINDING" 1
mut co-long 'd["scenarios"][0]["steps"][0]["callouts"]=[{"node":"cache","text":"x"*101}]'
run 1 "step.callout over 100 chars is rejected" check "$TMP/co-long.json" --repo "$REPO"
has "101 characters, max 100"; count "FINDING" 1
mut co-num 'd["scenarios"][0]["steps"][0]["callouts"]=[{"node":"cache","text":"Waits 5 seconds."}]'
run 1 "bare number in step.callout is rejected" check "$TMP/co-num.json" --repo "$REPO"
has "bare number '5' in prose"; count "FINDING" 1
mut co-jargon 'd["scenarios"][0]["steps"][0]["callouts"]=[{"node":"cache","text":"Calls getNote here."}]'
run 1 "jargon in step.callout is rejected" check "$TMP/co-jargon.json" --repo "$REPO"
has "jargon in step callout: 'getNote'"; count "FINDING" 1
mut co-key 'd["scenarios"][0]["steps"][0]["callouts"]=[{"node":"cache","text":"Ok.","txt":"typo"}]'
run 1 "unknown key in step.callout suggests did-you-mean" check "$TMP/co-key.json" --repo "$REPO"
has "unknown key 'txt' (did you mean 'text'?)"; count "FINDING" 1
expect_sys part-callout-long   's["items"][0]["items"][0]["callout"] = "x" * 81'                  "81 characters, max 80"
expect_sys part-callout-num    's["items"][0]["items"][0]["callout"] = "Holds 7 items."'          "bare number '7' in prose"
expect_sys part-callout-jargon 's["items"][0]["items"][0]["callout"] = "Runs getNote first."'     "jargon in part callout: 'getNote'"
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); d["system"]["items"][0]["items"][0]["callout"]="Routes every read and edit."; json.dump(d, open(sys.argv[2], "w"))' "$SYS/module-notes.json" "$TMP/sys-part-callout-ok.json"
run 0 "valid sys-part.callout passes" check "$TMP/sys-part-callout-ok.json" --repo "$REPO"
has "0 finding(s)"

# explain-cognitive-learning/AC-4: visual_aids (analogy, contrast, cards)
python3 - "$EX" "$TMP/va-base.json" <<'E'
import json, sys
d = json.load(open(sys.argv[1]))
d["visual_aids"] = [
    {"id": "desk-copy", "kind": "analogy", "title": "Cache as a sticky note",
     "anchor": "A sticky note saves walking to the filing cabinet until someone edits the file.",
     "maps": [{"familiar": "Sticky note", "concept": "Cache entry"},
              {"familiar": "Filing cabinet", "concept": "Database row"}],
     "breaks_when": "When every read checks a fresh version token first.",
     "caption": "Matches the stale write-back window of {{cache_ttl}}.", "ev": ["e-cache-get"]},
    {"id": "before-after", "kind": "contrast", "title": "Plain write versus guarded write",
     "before": {"label": "Plain fill", "state": "Slow read writes an old copy over the cache.",
                "outcome": "Readers see stale text until expiry.", "visual": ["read old", "edit new", "cache old"]},
     "after": {"label": "Guarded fill", "state": "Slow read checks the database version before writing.",
               "outcome": "Stale copy is dropped instead of cached.", "visual": ["read old", "edit new", "skip stale"]},
     "ev": ["e-fill-if-fresh"]},
    {"id": "three-steps", "kind": "cards", "title": "How the stale window forms",
     "cards": [
         {"label": "Miss", "summary": "Slow read misses cache and reads the old row.", "visual": "GET -> miss -> DB", "highlight": "Holds old value"},
         {"label": "Edit", "summary": "Concurrent edit saves the new row and clears cache.", "visual": "PATCH -> DB -> del"},
         {"label": "Overwrite", "summary": "Slow read finishes and writes the old row back.", "visual": "cache.set(old)", "highlight": "Stale until expiry"},
     ], "tag": "inferred"},
]
json.dump(d, open(sys.argv[2], "w"))
E
run 0 "visual_aids with analogy, contrast and cards passes" check "$TMP/va-base.json" --repo "$REPO"
has "0 finding(s)"
mut_va() { python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); exec(sys.argv[2]); json.dump(d, open(sys.argv[3], "w"))' "$TMP/va-base.json" "$2" "$TMP/va-$1.json"; }
mut_va empty     'd["visual_aids"] = []'
run 1 "visual_aids: empty [] rejected" check "$TMP/va-empty.json" --repo "$REPO"
has "must be a non-empty list of visual aids"; count "FINDING" 1
mut_va bad-kind  'd["visual_aids"][0]["kind"] = "chart"'
run 1 "visual_aids: unknown kind rejected" check "$TMP/va-bad-kind.json" --repo "$REPO"
has "must be one of analogy, contrast, cards"; count "FINDING" 1
mut_va no-kind   'del d["visual_aids"][0]["kind"]'
run 1 "visual_aids: missing kind rejected" check "$TMP/va-no-kind.json" --repo "$REPO"
has "missing required key 'kind'"; count "FINDING" 1
mut_va dup-id    'd["visual_aids"][1]["id"] = "desk-copy"'
run 1 "visual_aids: duplicate id rejected" check "$TMP/va-dup-id.json" --repo "$REPO"
has "duplicate visual aid id 'desk-copy'"; count "FINDING" 1
mut_va unk-key   'd["visual_aids"][0]["anchr"] = "x"'
run 1 "visual_aids: unknown key suggests did-you-mean" check "$TMP/va-unk-key.json" --repo "$REPO"
has "unknown key 'anchr' (did you mean 'anchor'?)"; count "FINDING" 1
mut_va bare-num  'd["visual_aids"][0]["anchor"] = "Waits 9 minutes."'
run 1 "visual_aids: bare number rejected" check "$TMP/va-bare-num.json" --repo "$REPO"
has "bare number '9' in prose"; count "FINDING" 1
mut_va jargon    'd["visual_aids"][0]["title"] = "How getNote caches"; d["visual_aids"][1]["before"]["label"] = "Old cacheKey"; d["visual_aids"][2]["cards"][0]["label"] = "Run patchNote"'
run 1 "visual_aids: jargon in title, contrast label and card label rejected" check "$TMP/va-jargon.json" --repo "$REPO"
has "jargon in visual aid title: 'getNote'"; has "jargon in contrast label: 'cacheKey'"; has "jargon in visual card label: 'patchNote'"; count "FINDING" 3
mut_va one-card  'd["visual_aids"][2]["cards"] = d["visual_aids"][2]["cards"][:1]'
run 1 "visual_aids: cards with 1 item rejected" check "$TMP/va-one-card.json" --repo "$REPO"
has "must be a list of 2-5 cards"; count "FINDING" 1
mut_va over-heavy 'd["visual_aids"] = [dict(d["visual_aids"][0], id=f"a{i}") for i in range(7)]'
run 1 "visual_aids: 7 aids over heavy budget (max 6)" check "$TMP/va-over-heavy.json" --tier heavy --repo "$REPO"
has "over budget (heavy): 7 visual aids, max 6"; count "FINDING" 1
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); d["visual_aids"]=[{"id":f"a{i}","kind":"analogy","title":"T","anchor":"A","maps":[{"familiar":"F","concept":"C"}],"tag":"inferred"} for i in range(4)]; json.dump(d, open(sys.argv[2], "w"))' "$LIGHT" "$TMP/va-over-light.json"
run 1 "visual_aids: 4 aids over light budget (max 3)" check "$TMP/va-over-light.json" --tier light --repo "$REPO"
has "over budget (light): 4 visual aids, max 3"; count "FINDING" 1
for idx_val in '0:"not-a-list"' '1:[123]' '2:[{"kind":99}]' '3:[{"id":"a","kind":"analogy","title":"T","anchor":"A","maps":"bad","tag":"inferred"}]'; do
  i="${idx_val%%:*}"; v="${idx_val#*:}"
  mut_va "fuzz-$i" "d['visual_aids'] = $v"
  run 1 "visual_aids wrong-type fuzz #$i exits 1 without traceback" check "$TMP/va-fuzz-$i.json" --repo "$REPO"
  hasnt "Traceback"
done

# explain-cognitive-learning/AC-5: working-memory guardrails (non-blocking NOTE, exit 0)
run 0 "working memory: clean fixture (<=5 items/group, <=5 active/step) emits no NOTE" check "$SYS/module-notes.json" --repo "$REPO"
hasnt "working memory:"
python3 - "$SYS/module-notes.json" "$TMP/wm-group.json" <<'E'
import json, sys
d = json.load(open(sys.argv[1]))
d["system"]["items"] = [{"id": "big", "label": "Big group", "items": [{"id": f"p{i}", "label": f"Part {chr(65+i)}"} for i in range(6)]}, {"id": "sink", "label": "Sink"}]
d["system"]["links"] = [{"from": "p0", "to": "sink", "tag": "inferred"}]
json.dump(d, open(sys.argv[2], "w"))
E
run 0 "working memory: group with >5 items exits 0 with NOTE" check "$TMP/wm-group.json" --repo "$REPO"
has "NOTE working memory: system group 'big' has 6 items (recommended <= 5 per visual chunk)"
python3 - "$SYS/module-notes.json" "$TMP/wm-top.json" <<'E'
import json, sys
d = json.load(open(sys.argv[1]))
d["system"]["items"] = [{"id": f"t{i}", "label": f"Top {chr(65+i)}"} for i in range(6)]
d["system"]["links"] = [{"from": "t0", "to": "t1", "tag": "inferred"}]
json.dump(d, open(sys.argv[2], "w"))
E
run 0 "working memory: >5 top-level system.items exits 0 with NOTE" check "$TMP/wm-top.json" --repo "$REPO"
has "NOTE working memory: system map has 6 top-level items (recommended <= 5 per visual chunk)"
python3 - "$TMP/wm-step.json" <<'E'
import json, sys
nodes = [{"id": f"n{i}", "role": "service", "label": f"Node {chr(65+i)}"} for i in range(6)]
d = {"schema": 1, "tier": "light", "title": "Working memory step",
     "subject": {"kind": "concept", "lede": "Activates six nodes in one step."},
     "nodes": nodes,
     "scenarios": [{"id": "busy", "kind": "happy", "title": "All at once",
                    "steps": [{"t": "Fan out to every node", "tag": "inferred",
                               "do": [["send", "n0", "n1", "a"], ["send", "n1", "n2", "b"],
                                      ["send", "n2", "n3", "c"], ["send", "n3", "n4", "d"],
                                      ["send", "n4", "n5", "e"]]}]}]}
json.dump(d, open(sys.argv[1], "w"))
E
run 0 "working memory: step activating >5 nodes exits 0 with NOTE" check "$TMP/wm-step.json"
has "NOTE working memory: scenario busy step 0 activates 6 nodes (recommended <= 5 active elements per step)"

# explain-cognitive-learning/AC-6: checks in light tier (<=2 passes with no heavy-tier note; compare still notes)
run 0 "light tier: 2 checks pass with no heavy-tier field note" check "$LIGHT" --tier light --repo "$REPO"
has "0 finding(s)"; hasnt "checks is a heavy-tier field"
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); d["compare"]=["race","fix-set-if-fresh"]; json.dump(d, open(sys.argv[2], "w"))' "$LIGHT" "$TMP/light-compare.json"
run 0 "light tier: compare still emits its heavy-tier note while checks does not" check "$TMP/light-compare.json" --tier light --repo "$REPO"
has "NOTE compare is a heavy-tier field"; hasnt "checks is a heavy-tier field"
! grep -q '> \*\*Predict (step' "$TMP/real-light/explain.md" \
  && ok "  classic explain.md does not emit Predict notes" || bad "  classic explain.md leaked Predict notes"
grep -q '> \*\*Predict (step' "$TMP/site-readable/explain.md" \
  && ok "  readable explain.md emits Predict notes for checks" || bad "  readable explain.md missing Predict notes"

# explain-cognitive-learning/AC-7: evolution validation (light/heavy budgets, duplicate version, evidence, keys)
python3 - "$EX" "$TMP/evo-base.json" <<'E'
import json, sys
d = json.load(open(sys.argv[1]))
d["evolution"] = {
    "title": "From plain cache fill to guarded fill",
    "caption": "Each version addresses the failure found in the one before it.",
    "stages": [
        {"version": "v1", "label": "Direct cache fill", "idea": "Write every database read back to the cache.",
         "breaks": "A concurrent edit leaves an old note cached.", "scenario": "race", "ev": ["e-cache-set"]},
        {"version": "v2", "label": "Version-guarded fill", "fixes_from_prev": "Check the stored version before filling.",
         "idea": "Skip the cache write when the database moved ahead.", "scenario": "fix-set-if-fresh", "ev": ["e-fill-if-fresh"]},
    ],
}
json.dump(d, open(sys.argv[2], "w"))
E
run 0 "valid 2-stage evolution passes" check "$TMP/evo-base.json" --repo "$REPO"
has "0 finding(s)"
mut_evo() { python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); exec(sys.argv[2]); json.dump(d, open(sys.argv[3], "w"))' "$TMP/evo-base.json" "$2" "$TMP/evo-$1.json"; }
mut_evo dup-ver  'd["evolution"]["stages"][1]["version"] = "V1"'
run 1 "evolution: duplicate version (case-insensitive) rejected" check "$TMP/evo-dup-ver.json" --repo "$REPO"
has "duplicate evolution stage version 'V1'"; count "FINDING" 1
mut_evo no-ev    'del d["evolution"]["stages"][0]["ev"]'
run 1 "evolution: missing evidence rejected" check "$TMP/evo-no-ev.json" --repo "$REPO"
has "evolution stage has no evidence: cite ev ids or tag it inferred"; count "FINDING" 1
mut_evo bad-sc   'd["evolution"]["stages"][0]["scenario"] = "nope"'
run 1 "evolution: unknown scenario rejected" check "$TMP/evo-bad-sc.json" --repo "$REPO"
has 'unknown scenario "nope"'; count "FINDING" 1
mut_evo unk-key  'd["evolution"]["stagess"] = []'
run 1 "evolution: unknown key suggests did-you-mean" check "$TMP/evo-unk-key.json" --repo "$REPO"
has "unknown key 'stagess' (did you mean 'stages'?)"; count "FINDING" 1
mut_evo over-heavy 'd["evolution"]["stages"] = [dict(d["evolution"]["stages"][0], version=f"v{i+1}") for i in range(5)]'
run 1 "evolution: 5 stages over heavy budget (max 4)" check "$TMP/evo-over-heavy.json" --tier heavy --repo "$REPO"
has "over budget (heavy): 5 stages, max 4"; count "FINDING" 1
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); d["evolution"]={"stages":[{"version":f"v{i+1}","label":"Stage","idea":"Idea","tag":"inferred"} for i in range(4)]}; json.dump(d, open(sys.argv[2], "w"))' "$LIGHT" "$TMP/evo-over-light.json"
run 1 "evolution: 4 stages over light budget (max 3)" check "$TMP/evo-over-light.json" --tier light --repo "$REPO"
has "over budget (light): 4 stages, max 3"; count "FINDING" 1

# explain-cognitive-learning/AC-8: lenses validation (kinds, ids, evidence, keys, budgets)
python3 - "$EX" "$TMP/lens-base.json" <<'E'
import json, sys
d = json.load(open(sys.argv[1]))
d["lenses"] = [
    {"id": "stale-read", "kind": "concurrency", "label": "Concurrent edit race",
     "question": "What happens when an edit lands mid-read?",
     "impact": "Readers see stale text until expiry.",
     "mitigation": "Guard the fill with a version check.", "severity": "high",
     "scenario": "race", "ev": ["e-cache-set"]},
    {"id": "auth-scope", "kind": "security", "label": "Shared cache key",
     "question": "Could a private note be served from a shared key?",
     "impact": "Unauthorized reader sees cached private content.",
     "mitigation": "Include tenant scope in the cache key.", "severity": "medium", "tag": "inferred"},
    {"id": "redis-down", "kind": "failure", "label": "Cache outage",
     "question": "What happens when the cache stops answering?",
     "impact": "Reads fall back to the database directly.", "tag": "inferred"},
]
json.dump(d, open(sys.argv[2], "w"))
E
run 0 "valid lenses pass" check "$TMP/lens-base.json" --repo "$REPO"
has "0 finding(s)"
mut_ln() { python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); exec(sys.argv[2]); json.dump(d, open(sys.argv[3], "w"))' "$TMP/lens-base.json" "$2" "$TMP/ln-$1.json"; }
mut_ln empty     'd["lenses"] = []'
run 1 "lenses: empty [] rejected" check "$TMP/ln-empty.json" --repo "$REPO"
has "must be a non-empty list of lenses"; count "FINDING" 1
mut_ln dup-id    'd["lenses"][1]["id"] = "stale-read"'
run 1 "lenses: duplicate id rejected" check "$TMP/ln-dup-id.json" --repo "$REPO"
has "duplicate lens id 'stale-read'"; count "FINDING" 1
mut_ln no-ev     'del d["lenses"][0]["ev"]'
run 1 "lenses: missing evidence rejected" check "$TMP/ln-no-ev.json" --repo "$REPO"
has "lens has no evidence: cite ev ids or tag it inferred"; count "FINDING" 1
mut_ln bad-sc    'd["lenses"][0]["scenario"] = "nope"'
run 1 "lenses: unknown scenario rejected" check "$TMP/ln-bad-sc.json" --repo "$REPO"
has 'unknown scenario "nope"'; count "FINDING" 1
mut_ln unk-key   'd["lenses"][0]["mitigaton"] = "x"'
run 1 "lenses: unknown key suggests did-you-mean" check "$TMP/ln-unk-key.json" --repo "$REPO"
has "unknown key 'mitigaton' (did you mean 'mitigation'?)"; count "FINDING" 1
mut_ln over-heavy 'd["lenses"] = [dict(d["lenses"][0], id=f"l{i}") for i in range(7)]'
run 1 "lenses: 7 lenses over heavy budget (max 6)" check "$TMP/ln-over-heavy.json" --tier heavy --repo "$REPO"
has "over budget (heavy): 7 lenses, max 6"; count "FINDING" 1
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); d["lenses"]=[{"id":f"l{i}","kind":"ops","label":"Ops check","question":"What breaks?","impact":"Slow recovery.","tag":"inferred"} for i in range(5)]; json.dump(d, open(sys.argv[2], "w"))' "$LIGHT" "$TMP/ln-over-light.json"
run 1 "lenses: 5 lenses over light budget (max 4)" check "$TMP/ln-over-light.json" --tier light --repo "$REPO"
has "over budget (light): 5 lenses, max 4"; count "FINDING" 1

# explain-cognitive-learning/AC-1 AC-2 AC-3 AC-4 AC-6 AC-7 AC-8: full readable cognitive build + explain.md verification
python3 - "$TMP/pr-stale-readable.json" "$TMP/va-base.json" "$TMP/evo-base.json" "$TMP/lens-base.json" "$TMP/cog-full.json" <<'E'
import json, sys
d = json.load(open(sys.argv[1]))
d["visual_aids"] = json.load(open(sys.argv[2]))["visual_aids"]
d["evolution"] = json.load(open(sys.argv[3]))["evolution"]
d["lenses"] = json.load(open(sys.argv[4]))["lenses"]
# Add step.callouts on step 0 of scenario 0 (happy) so Watch mode and article mode both render them
d["scenarios"][0]["steps"][0]["callouts"] = [
    {"node": "cache", "text": "Cache starts empty so this lookup misses."},
    {"node": "api", "text": "Service routes the request to cache first."},
]
# Add sys-part.callout and a part card (about) on a journey step-1 endpoint (routes/notes/cache)
def walk(items):
    for n in items:
        if n["id"] in ("routes", "notes", "cache"):
            n["callout"] = f"Key role for {n['id']} on the read path."
        if n["id"] == "cache":
            n["about"] = {"does": "Stores recent note copies for fast reads.", "tag": "inferred"}
        if "items" in n:
            walk(n["items"])
walk(d["system"]["items"])
json.dump(d, open(sys.argv[5], "w"))
E
run 0 "full cognitive readable scenario passes check" check "$TMP/cog-full.json" --tier heavy --repo "$REPO"
has "0 finding(s)"
run 0 "full cognitive readable scenario builds cleanly" build "$TMP/cog-full.json" --tier heavy --repo "$REPO" --out "$TMP/site-cog-full"
python3 - "$TMP/site-cog-full/explain.md" "$TMP/site-readable/explain.md" >"$OUT/r.out" 2>&1 <<'E'
import re, sys
md = open(sys.argv[1]).read()
base_md = open(sys.argv[2]).read()
contents = md[md.index("## Contents"):md.index("## Before you watch")]
links = re.findall(r"^\| \[(.+?)\]\(#([^)]+)\) \| (.+) \|$", contents, re.M)
after = re.findall(r"^## (.+)$", md[md.index("## Before you watch"):], re.M)
assert [t for t, _, _ in links] == after, (links, after)
for heading in ("Visual mental models", "Solution evolution", "Stress-test lenses"):
    assert f"## {heading}" in md, heading
    assert f"## {heading}" not in base_md, f"{heading} leaked when omitted"
assert md.index("## The parts") < md.index("## Visual mental models") < md.index("## Diagrams")
assert md.index("## Map") < md.index("## Solution evolution") < md.index("## Stress-test lenses") < md.index("## Decision")
assert "Callouts: Cache: Cache starts empty so this lookup misses.;" in md, "step.callouts missing from explain.md"
assert "Key role for cache on the read path." in md, "sys-part.callout missing from explain.md"
assert "> **Predict (step" in md, "readable checks Predict missing from explain.md"
print("cog explain.md ok")
E
[ $? -eq 0 ] && ok "  full cognitive explain.md aligns Contents, section order, callouts, visual_aids, checks, evolution, lenses" || bad "  full cognitive explain.md contract"

# explain-cognitive-learning/AC-9: XSS / script-tag escaping across all new fields
python3 - "$TMP/cog-full.json" "$TMP/cog-xss.json" <<'E'
import json, sys
d = json.load(open(sys.argv[1]))
evil = "</script><!--<b>xss</b>"
d["scenarios"][0]["steps"][0]["callouts"][0]["text"] = "Safe " + evil
d["visual_aids"][0]["anchor"] = "Anchor " + evil
d["visual_aids"][0]["maps"][0]["familiar"] = "Map " + evil
d["evolution"]["stages"][0]["idea"] = "Idea " + evil
d["lenses"][0]["question"] = "Question " + evil
def walk(items):
    for n in items:
        if n["id"] == "cache":
            n["callout"] = "Part " + evil
        if "items" in n:
            walk(n["items"])
walk(d["system"]["items"])
json.dump(d, open(sys.argv[2], "w"))
E
run 0 "XSS payload scenario passes check" check "$TMP/cog-xss.json" --tier heavy --repo "$REPO"
run 0 "XSS payload scenario builds cleanly" build "$TMP/cog-xss.json" --tier heavy --repo "$REPO" --out "$TMP/site-cog-xss"
python3 - "$TMP/site-cog-xss/index.html" >"$OUT/r.out" 2>&1 <<'E'
import json, re, sys
page = open(sys.argv[1]).read()
raw = re.search(r'<script type="application/json" id="flow-data">(.*?)</script>', page, re.S).group(1)
assert "</" not in raw and "<!--" not in raw and "<b>xss</b>" not in raw, "unescaped HTML/script in flow-data"
data = json.loads(raw)["scenario"]
assert "</script><!--<b>xss</b>" in data["visual_aids"][0]["anchor"]
assert "</script><!--<b>xss</b>" in data["evolution"]["stages"][0]["idea"]
assert "</script><!--<b>xss</b>" in data["lenses"][0]["question"]
assert "</script><!--<b>xss</b>" in data["scenarios"][0]["steps"][0]["callouts"][0]["text"]
print("xss payload escaped ok")
E
[ $? -eq 0 ] && ok "  XSS strings in callouts/visual_aids/evolution/lenses stay escaped in flow-data" || bad "  XSS escaping in flow-data"

echo "--- system map: layout, routing and markup (node)"
if command -v node >/dev/null 2>&1; then
  node --test "$FIX/system.test.mjs" >"$OUT/r.out" 2>&1
  [ $? -eq 0 ] && ok "layout holds on 300 random subjects, the committed fixtures, and the edge cases (node --test)" || bad "system-map.js: a property or edge case fails"
else
  echo "  SKIP system map layout tests: node not installed"
fi

echo "--- optional: the engine renders in headless Chrome (never required)"
CHROME="${FLOW_CHROME:-/Applications/Google Chrome.app/Contents/MacOS/Google Chrome}"
# no network in tests: mermaid never loads, so every run exercises the diagram fallback
NO_NET='--host-resolver-rules=MAP * ~NOTFOUND'
# <page> <width> [#hash]: the JSON tests/flow/smoke-probe.js leaves on <html data-probe>
probe() {
  python3 -c 'import sys; p=open(sys.argv[1]).read(); open(sys.argv[2], "w").write(p.replace("</body>", "<script>" + open(sys.argv[3]).read() + "</script></body>"))' "$1" "$1.probe.html" "$FIX/smoke-probe.js"
  "$CHROME" "$NO_NET" --headless=new --disable-gpu --no-first-run --window-size="$2",900 --virtual-time-budget=5000 --dump-dom "file://$1.probe.html${3:-}" 2>/dev/null \
    | python3 -c 'import html, re, sys; m = re.search(r"data-probe=\"([^\"]*)\"", sys.stdin.read()); print(html.unescape(m.group(1)) if m else "{}")'
}
if [ -x "$CHROME" ]; then
  # the light example is the light-budget variant; bulk-import is over the light budget
  for pair in "$LIGHT:light" "$EX:heavy" "$BULK:heavy"; do
    ex="${pair%:*}"; tier="${pair##*:}"; name="$(basename "$ex" .json) $tier"
    want=$(python3 "$F" reduce "$ex" --json | python3 -c 'import json,sys; print(",".join(f"{k}:{len(v)}" for k,v in json.load(sys.stdin)["scenarios"].items()))')
    site="$TMP/smoke-$(basename "$ex" .json)-$tier"
    python3 "$F" build "$ex" --tier "$tier" --repo "$REPO" --out "$site" >/dev/null 2>&1
    "$CHROME" "$NO_NET" --headless=new --disable-gpu --no-first-run --virtual-time-budget=5000 --dump-dom "file://$site/index.html" >"$OUT/r.out" 2>/dev/null
    tagline=$(grep -o '<html[^>]*>' "$OUT/r.out" | head -1)
    case "$tagline" in
      *data-flow-error*) bad "smoke $name: data-flow-error set" ;;
      *'data-flow-ok="true"'*"data-flow-steps=\"$want\""*|*"data-flow-steps=\"$want\""*'data-flow-ok="true"'*) ok "smoke $name: rendered, steps $want" ;;
      *) bad "smoke $name: no data-flow-ok with steps $want ($tagline)" ;;
    esac
    for w in 1280 400; do
      probe "$site/index.html" "$w" >"$OUT/probe.json"; cp "$OUT/probe.json" "$OUT/r.out"
      python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d.get("crossings")); sys.exit(0 if d.get("ok") == "true" and d.get("crossings") == [] else 1)' "$OUT/probe.json" >>"$OUT/r.out" 2>&1 \
        && ok "  smoke $name at ${w}px: no map edge passes through a box it does not connect" || bad "  smoke $name at ${w}px: an edge crosses a box"
      python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d.get("problems")); sys.exit(0 if d.get("problems") == [] else 1)' "$OUT/probe.json" >>"$OUT/r.out" 2>&1 \
        && ok "  smoke $name at ${w}px: page sections meet the contract" || bad "  smoke $name at ${w}px: a page section breaks its contract"
    done
  done
  # a deep link shows its card: present, not hidden, its top inside the viewport; an inherited
  # step's card is folded until the link opens it. Chrome's --screenshot paints a scrolled
  # viewport blank, so this reads the DOM, not a picture.
  for hash in race.4 fix-set-if-fresh.1; do
    probe "$TMP/smoke-stale-writeback-light-light/index.html" 1280 "#$hash" >"$OUT/r.out"
    python3 -c 'import json,sys; t=json.load(open(sys.argv[1])).get("target") or {}; sys.exit(0 if t and not t["hidden"] and 0 <= t["top"] < t["vh"] and t["h"] > 0 else 1)' "$OUT/r.out" \
      && ok "  smoke light #$hash: the card is present, shown and in the viewport" || bad "  smoke light #$hash: card missing, hidden or off screen"
  done
  # heavy, opened at a step that outline lines point to: the outline highlight and the code pane follow it
  probe "$TMP/smoke-stale-writeback-heavy/index.html" 1280 "#race.4" >"$OUT/probe.json"; cp "$OUT/probe.json" "$OUT/r.out"
  python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d.get("problems")); sys.exit(0 if d.get("ok") == "true" and d.get("problems") == [] and d["facts"].get("outlineCur") else 1)' "$OUT/probe.json" >>"$OUT/r.out" 2>&1 \
    && ok "  smoke heavy #race.4: outline lines and code pane meet the contract" || bad "  smoke heavy #race.4: a page section breaks its contract"
  probe "$TMP/smoke-stale-writeback-light-light/index.html" 1280 "#%E0%A4%A" >"$OUT/r.out"
  grep -q '"ok": *"true"' "$OUT/r.out" && ok "  smoke light: a malformed %-escape in the hash still renders" || bad "  smoke light: a malformed hash breaks the page"
  # the readable page, driven the way a reader does (tests/flow/readable-probe.js)
  python3 "$F" build "$TMP/pr-stale-readable.json" --tier heavy --repo "$REPO" --out "$TMP/site-readable" >/dev/null 2>&1
  python3 -c 'import sys; p=open(sys.argv[1]).read(); open(sys.argv[2], "w").write(p.replace("</body>", "<script>" + open(sys.argv[3]).read() + "</script></body>"))' "$TMP/site-readable/index.html" "$TMP/site-readable/index.rd.html" "$FIX/readable-probe.js"
  for w in 1280 700; do
    "$CHROME" "$NO_NET" --headless=new --disable-gpu --no-first-run --window-size="$w",900 --virtual-time-budget=6000 --dump-dom "file://$TMP/site-readable/index.rd.html" 2>/dev/null \
      | python3 -c 'import html, re, sys; m = re.search(r"data-readable=\"([^\"]*)\"", sys.stdin.read()); print(html.unescape(m.group(1)) if m else "{}")' >"$OUT/rd.json"
    cp "$OUT/rd.json" "$OUT/r.out"
    python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d); sys.exit(0 if d.get("facts") and d.get("problems") == [] else 1)' "$OUT/rd.json" >>"$OUT/r.out" 2>&1 \
      && ok "  readable page at ${w}px: article first, code behind a switch, one sentence per journey step, map fits, every way into the player works" || bad "  readable page at ${w}px: a reader-facing contract breaks"
  done
  # the page with part cards, and the page behind a card
  for kid in two-phase-commit inside-the-coordinator; do
    python3 -c 'import sys; p=open(sys.argv[1]).read(); open(sys.argv[2], "w").write(p.replace("</body>", "<script>" + open(sys.argv[3]).read() + "</script></body>"))' "$TREE/$kid/index.html" "$TREE/$kid/index.rd.html" "$FIX/readable-probe.js"
    "$CHROME" "$NO_NET" --headless=new --disable-gpu --no-first-run --window-size=1280,900 --virtual-time-budget=6000 --dump-dom "file://$TREE/$kid/index.rd.html" 2>/dev/null \
      | python3 -c 'import html, re, sys; m = re.search(r"data-readable=\"([^\"]*)\"", sys.stdin.read()); print(html.unescape(m.group(1)) if m else "{}")' >"$OUT/rd.json"
    cp "$OUT/rd.json" "$OUT/r.out"
    python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d); sys.exit(0 if d.get("facts") is not None and d.get("problems") == [] else 1)' "$OUT/rd.json" >>"$OUT/r.out" 2>&1 \
      && ok "  $kid: cards open from the map, each card links to its page, the deeper page links back" || bad "  $kid: a part-card contract breaks"
  done
  "$CHROME" "$NO_NET" --headless=new --disable-gpu --no-first-run --virtual-time-budget=6000 --dump-dom "file://$TREE/two-phase-commit/index.html#card-coord" 2>/dev/null >"$OUT/r.out"
  grep -q '<details class="sys-card" id="card-coord" open' "$OUT/r.out" && ok "  a link to #card-<part> opens that card (the way back from a deeper page)" || bad "  a link to a card does not open it"

  # explain-cognitive-learning/AC-1 AC-2 AC-3 AC-4 AC-6 AC-7 AC-8: full cognitive readable page in Chrome (1280px and 400px)
  python3 -c 'import sys; p=open(sys.argv[1]).read(); open(sys.argv[2], "w").write(p.replace("</body>", "<script>" + open(sys.argv[3]).read() + "</script></body>"))' "$TMP/site-cog-full/index.html" "$TMP/site-cog-full/index.rd.html" "$FIX/readable-probe.js"
  for w in 1280 400; do
    "$CHROME" "$NO_NET" --headless=new --disable-gpu --no-first-run --window-size="$w",900 --virtual-time-budget=6000 --dump-dom "file://$TMP/site-cog-full/index.rd.html" 2>/dev/null \
      | python3 -c 'import html, re, sys; m = re.search(r"data-readable=\"([^\"]*)\"", sys.stdin.read()); print(html.unescape(m.group(1)) if m else "{}")' >"$OUT/cog-rd.json"
    cp "$OUT/cog-rd.json" "$OUT/r.out"
    python3 - "$OUT/cog-rd.json" >>"$OUT/r.out" 2>&1 <<'E' && ok "  cognitive readable page at ${w}px: dual-entry, stepped focus, callouts, visual_aids, checks, evolution, lenses, no overflow" || bad "  cognitive readable page at ${w}px: interactive contract failed"
import json, sys
d = json.load(open(sys.argv[1]))
f = d.get("facts") or {}
assert d.get("problems") == [], d.get("problems")
for k in ("entryToggle", "sysFocus", "readableCheckReveal", "evoRail", "lensFilter", "mapFocus"):
    assert f.get(k) is True, (k, f)
assert f.get("visualAids") == 3 and f.get("evoStages") == 2 and f.get("lenses") == 3, f
assert f.get("mapCallouts") == 2 and f.get("rdCallouts", 0) >= 2 and f.get("partCardCallouts", 0) >= 1, f
E
  done

  # explain-cognitive-learning/AC-1 AC-2 AC-6 AC-7 AC-8: classic light page has no #entrybar, no evolution/lenses, working .light-reveal and svg.map focus
  cat >"$TMP/classic-light-probe.js" <<'JS'
setTimeout(function () {
  var probs = [], facts = {};
  var shown = function (el) { return !!el && !el.hidden && !el.closest("[hidden]") && el.getClientRects().length > 0; };
  if (document.documentElement.getAttribute("data-flow-ok") !== "true") probs.push("no data-flow-ok");
  if (document.getElementById("entrybar")) probs.push("#entrybar rendered on classic page");
  if (document.getElementById("delta-strip")) probs.push("#delta-strip rendered on classic page");
  if (document.getElementById("sec-evolution")) probs.push("#sec-evolution rendered without evolution");
  if (document.getElementById("sec-lenses")) probs.push("#sec-lenses rendered without lenses");
  var focusedMaps = document.querySelectorAll(".card-map svg.map.has-focus").length;
  var edgeOn = document.querySelectorAll(".card-map svg.map path.edge.edge-on").length;
  facts.focusedMaps = focusedMaps; facts.edgeOn = edgeOn;
  if (!focusedMaps) probs.push("light card svg.map missing .has-focus");
  if (!edgeOn) probs.push("light card svg.map missing .edge-on");
  var rev = document.querySelector(".check.light-check .light-reveal");
  if (!rev) probs.push("missing .light-reveal on light card with checks");
  else {
    var ans = document.getElementById(rev.getAttribute("aria-controls"));
    if (!ans || rev.getAttribute("aria-expanded") !== "false" || shown(ans)) probs.push("light card check answer not hidden initially");
    rev.click();
    if (rev.getAttribute("aria-expanded") !== "true" || !shown(ans)) probs.push("clicking .light-reveal did not reveal answer on light card");
    rev.click();
    if (rev.getAttribute("aria-expanded") !== "false" || shown(ans)) probs.push("clicking .light-reveal again did not hide answer on light card");
    facts.lightReveal = true;
  }
  document.documentElement.setAttribute("data-classic-probe", JSON.stringify({ problems: probs, facts: facts }));
}, 2000);
JS
  python3 -c 'import sys; p=open(sys.argv[1]).read(); open(sys.argv[2], "w").write(p.replace("</body>", "<script>" + open(sys.argv[3]).read() + "</script></body>"))' "$TMP/smoke-stale-writeback-light-light/index.html" "$TMP/smoke-stale-writeback-light-light/index.cl.html" "$TMP/classic-light-probe.js"
  "$CHROME" "$NO_NET" --headless=new --disable-gpu --no-first-run --window-size=1280,900 --virtual-time-budget=5000 --dump-dom "file://$TMP/smoke-stale-writeback-light-light/index.cl.html" 2>/dev/null \
    | python3 -c 'import html, re, sys; m = re.search(r"data-classic-probe=\"([^\"]*)\"", sys.stdin.read()); print(html.unescape(m.group(1)) if m else "{}")' >"$OUT/cl.json"
  cp "$OUT/cl.json" "$OUT/r.out"
  python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d); sys.exit(0 if d.get("problems") == [] and (d.get("facts") or {}).get("lightReveal") else 1)' "$OUT/cl.json" >>"$OUT/r.out" 2>&1 \
    && ok "  classic light page: no #entrybar/#sec-evolution/#sec-lenses, .light-reveal toggles, svg.map focuses" || bad "  classic light page cognitive contract"

  # explain-cognitive-learning/AC-9: XSS payload renders safely in Chrome with zero injected elements
  cat >"$TMP/xss-probe.js" <<'JS'
setTimeout(function () {
  var probs = [];
  var literal = "</scr" + "ipt><!--<b>xss</b>";
  if (document.documentElement.getAttribute("data-flow-ok") !== "true") probs.push("XSS page failed to render");
  var injectedB = Array.prototype.filter.call(document.querySelectorAll("b"), function (el) { return el.textContent === "xss"; });
  if (injectedB.length) probs.push("HTML tag <b>xss</b> was injected into DOM");
  var app = document.getElementById("flow-app");
  if (!app || app.textContent.indexOf(literal) < 0) probs.push("escaped XSS literal not preserved as text");
  var svgText = Array.prototype.map.call(document.querySelectorAll("svg.sysmap title"), function (t) { return t.textContent; }).join(" ");
  if (svgText.indexOf(literal) < 0) probs.push("escaped sys-part.callout literal not preserved in svg.sysmap title");
  document.documentElement.setAttribute("data-xss-probe", JSON.stringify({ problems: probs }));
}, 2000);
JS
  python3 -c 'import sys; p=open(sys.argv[1]).read(); open(sys.argv[2], "w").write(p.replace("</body>", "<script>" + open(sys.argv[3]).read() + "</script></body>"))' "$TMP/site-cog-xss/index.html" "$TMP/site-cog-xss/index.xss.html" "$TMP/xss-probe.js"
  "$CHROME" "$NO_NET" --headless=new --disable-gpu --no-first-run --window-size=1280,900 --virtual-time-budget=5000 --dump-dom "file://$TMP/site-cog-xss/index.xss.html" 2>/dev/null \
    | python3 -c 'import html, re, sys; m = re.search(r"data-xss-probe=\"([^\"]*)\"", sys.stdin.read()); print(html.unescape(m.group(1)) if m else "{}")' >"$OUT/xss.json"
  cp "$OUT/xss.json" "$OUT/r.out"
  python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d); sys.exit(0 if d.get("problems") == [] else 1)' "$OUT/xss.json" >>"$OUT/r.out" 2>&1 \
    && ok "  XSS probe in Chrome: callouts/visual_aids/evolution/lenses stay escaped text with zero injected tags" || bad "  XSS probe in Chrome failed"
  # the benchmark gate: the same subject drawn the old way and with a system map. The new picture must
  # sit higher on the page, label its links, tie them to the journey, and be no smaller or worse than the old one.
  if command -v node >/dev/null 2>&1; then
    FLOW_CHROME="$CHROME" node "$FIX/bench-picture.mjs" --cases "$SYS/bench-cases.json" --json --out "$TMP/bench" >"$OUT/bench.json" 2>"$OUT/r.out"
    python3 - "$OUT/bench.json" >>"$OUT/r.out" 2>&1 <<'E' && ok "  bench: after is better than before on every pair, and every fixture draws clean" || bad "  bench: a picture got worse, or a fixture draws badly"
import json, sys
rows = {r["name"]: r for r in json.load(open(sys.argv[1]))}
bad = []
for name in sorted(rows):
    if not name.endswith(" before"):
        continue
    b, a = rows[name], rows[name[:-7] + " after"]
    checks = [("sits higher on the page", a["topPx"] < b["topPx"]), ("labels more links", a["labelled"] > b["labelled"]),
              ("ties links to the journey", a["onJourney"] > b["onJourney"]), ("subtitles no fewer boxes", a["withSub"] >= b["withSub"]),
              ("text no smaller", a["minFontPx"] >= b["minFontPx"]), ("no more links through boxes", a["through"] <= b["through"])]
    for what, ok in checks:
        if not ok:
            bad.append(f"{name[:-7]}: the new picture does not do this: {what} (before {b}, after {a})")
for name in sorted(rows):
    if not name.endswith(" (classic)"):
        continue
    b, a = rows[name], rows[name[:-10] + " (readable)"]
    checks = [("shows no less explanation without a click", a["explainWords"] >= b["explainWords"]), ("shows no more code without a click", a["codeWords"] <= b["codeWords"]),
              ("has no more bare step numbers", a["stepRefs"] <= b["stepRefs"]), ("scrolls the map no more", (a["mapScrolls"] or 0) <= (b["mapScrolls"] or 0)),
              ("text no smaller", a["minFontPx"] >= b["minFontPx"])]
    if b["onJourney"]:
        checks += [("explains at least twice as much without a click", a["explainWords"] >= 2 * b["explainWords"]),
                   ("gives every journey step its sentence", bool(a["whyOfSteps"]) and a["whyOfSteps"].split("/")[0] == a["whyOfSteps"].split("/")[1])]
    for what, ok in checks:
        if not ok:
            bad.append(f"{name[:-10]}: the readable page does not do this: {what} (classic {b}, readable {a})")
for name, r in rows.items():
    if "error" in r:
        bad.append(f"{name}: {r['error']}")
        continue
    if name.endswith("(readable)") and not (r["minFontPx"] and r["minFontPx"] >= 9 and not r["mapScrolls"]):
        bad.append(f"{name}: a readable page keeps its text at 9px or more and its map inside the column ({r})")
    if r["picture"] != "sysmap":
        continue
    for what, ok in [("no overlapping boxes", r["overlaps"] == 0), ("every part inside its group", r["outsideParent"] == 0),
                     ("no label on a label or a box", r["tagOverlaps"] == 0), ("few links through boxes", r["through"] <= max(1, int(0.15 * r["links"]))),
                     ("text at least 7px", r["minFontPx"] is not None and r["minFontPx"] >= 7), ("in the first screens", r["topPx"] < 1200)]:
        if not ok:
            bad.append(f"{name}: {what} ({r})")
print("\n".join(bad))
sys.exit(1 if bad else 0)
E
  else
    echo "  SKIP bench gate: node not installed"
  fi
else
  echo "  SKIP headless smoke: Google Chrome not found (set FLOW_CHROME to a Chrome binary)"
fi

echo
echo "flow: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]
