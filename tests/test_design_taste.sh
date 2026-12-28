#!/usr/bin/env bash
# Regression suite for scripts/design_taste.py: a filled brief passes and each way a brief can be
# hollow fails; the taste log appends, refuses near-duplicates and catches bad rows; the miner
# finds a typed design rejection and skips relayed agent turns, other projects and unrelated
# sentences; the inventory finds a second Button and raw elements, and stays quiet on clean code.
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BIN="$ROOT/bin/100x"
TMP="$(cd "$(mktemp -d)" && pwd -P)"
trap 'rm -rf "$TMP"' EXIT
PASS=0; FAIL=0
ok()  { PASS=$((PASS+1)); printf '  ok   %-72s\n' "$1"; }
bad() { FAIL=$((FAIL+1)); printf '  FAIL %-72s\n' "$1"; [ -s "$TMP/out" ] && sed 's/^/       /' "$TMP/out" | head -8; }
run() { "$BIN" design_taste "$@" >"$TMP/out" 2>&1; }
expect() { # expect <exit> <label> <grep pattern or -> args...
  local want="$1" label="$2" pat="$3"; shift 3
  run "$@"; local got=$?
  if [ "$got" -ne "$want" ]; then bad "$label (exit $got, want $want)"; return; fi
  if [ "$pat" != "-" ] && ! grep -qiE "$pat" "$TMP/out"; then bad "$label (no /$pat/)"; return; fi
  ok "$label"
}

REPO="$TMP/app"
mkdir -p "$REPO/src/ui" "$REPO/src/pages" && cd "$REPO" && git init -q . && git config user.email t@t && git config user.name t

good_brief() {
cat <<'MD'
# Design brief: tag picker

- User: an editor tagging a batch of posts
- Frequency: daily
- Job: tag 50 posts fast
- Worst mistake: one wrong tag applied to every selected post
- Data: empty=no tags yet, typical=8 tags, max=300 tags with 40-character names
- Success signal: median time to tag a batch

## References

- Mail client labels: type to search, recent labels first
- Issue tracker labels: grouped lists with counts
- Photo library keywords: bulk apply with undo
MD
}

echo "brief"
good_brief >good.md
expect 0 "filled brief passes" "0 errors" brief check good.md
sed '/^- Job:/d' good.md >b1.md
expect 1 "missing field fails" "missing field: Job" brief check b1.md
sed 's/^- Job: .*/- Job: <the one thing>/' good.md >b2.md
expect 1 "placeholder field fails" "placeholder" brief check b2.md
sed 's/^- Frequency: .*/- Frequency: sometimes/' good.md >b3.md
expect 1 "unknown frequency fails" "Frequency must be one of" brief check b3.md
sed 's/, max=300 tags with 40-character names//' good.md >b4.md
expect 1 "data without max fails" "Data needs max" brief check b4.md
grep -v "^- Photo library" good.md >b5.md
expect 1 "two references fail" "References: 2 filled" brief check b5.md
sed 's/^- Photo library keywords: .*/- Photo library keywords: make it look like their app/' good.md >b6.md
expect 1 "reference copying a look fails" "copies a look" brief check b6.md
sed 's/^- Photo library keywords: .*/- Photo library keywords/' good.md >b7.md
expect 1 "reference without a take fails" "without what we take" brief check b7.md
{ sed '/^## References/,$d' good.md; printf '%s\n' '## References' '' '- none: internal tool with no comparable product'; } >b8.md
expect 0 "references 'none: reason' passes with a warning" "WARN  no references" brief check b8.md
expect 0 "brief new writes a template" "wrote" brief new new.md
expect 1 "an unfilled template fails" "placeholder" brief check new.md
expect 2 "brief new refuses to overwrite" "exists" brief new new.md

echo "taste log"
expect 0 "log add creates DESIGN.md with the section" "added T1" log add --rule "Long lists: search first, never a wall of chips" --why "too cluttered with many tags" --source "user, 2026-12-28"
grep -q "^## Taste log" DESIGN.md && grep -q "| T1 | Long lists" DESIGN.md && ok "section and row written" || bad "section and row written"
expect 0 "second rule appends T2" "added T2" log add --rule "Filters stay visible while the list scrolls" --why "filters scrolled away"
expect 1 "near-duplicate rule refused" "already logged as T1" log add --rule "Long lists: search first, never a wall of chips please" --why "same"
expect 0 "show lists both rules" "T2  Filters stay visible" log show
expect 0 "clean log passes check" "2 rules, 0 problems" log check
printf '%s\n' '# Brand' '' '## Colour' '' 'ink #111' '' '## Taste log' '' '| id | rule | why | source |' '|---|---|---|---|' \
  '| T1 | One primary action per screen | five blue buttons | user |' '| T1 | Sentence-case headings | shouting caps |  |' \
  '| T3 | Show undo after bulk actions |  | user |' '' '## Motion' '' 'ease-out' >"$TMP/D.md"
expect 1 "check catches a repeated id" "T1: id used twice" log check --design "$TMP/D.md"
expect 1 "check catches an empty why" "T3: empty or placeholder why" log check --design "$TMP/D.md"
cp "$TMP/D.md" "$REPO/D2.md"
expect 0 "add into an existing log" "added T4" log add --design D2.md --rule "Errors say what to do next" --why "dead-end error"
awk '/^## Taste log/{t=1} /^## Motion/{m=NR} t&&/T4/{r=NR} END{exit !(r && r<m)}' D2.md && ok "row lands inside the section, before the next" || bad "row lands inside the section, before the next"
grep -q "^ease-out" D2.md && ok "other sections kept" || bad "other sections kept"
mkdir -p "$TMP/nogit"
(cd "$TMP/nogit" && "$BIN" design_taste log add --rule "x y z" --why "w" >"$TMP/out" 2>&1); [ $? -eq 2 ] && grep -q "not inside a git repository" "$TMP/out" && ok "refuses to write outside a git repo" || bad "refuses to write outside a git repo"

echo "log mine"
P="$TMP/projects/proj"; mkdir -p "$P"
row() { python3 -c 'import json,sys; print(json.dumps({"type":"user","timestamp":sys.argv[1],"cwd":sys.argv[2],"message":{"role":"user","content":sys.argv[3]}}))' "$@"; }
{
  row 2026-12-20T10:00:00Z "$REPO" "The filters are getting scrolled away when I scroll the list. Fix it"
  row 2026-12-21T10:00:00Z "$REPO" "Delegated task X finished: the UI is cluttered and confusing"
  row 2026-12-22T10:00:00Z "$TMP/other" "I didn't like the UI at all"
  row 2026-12-23T10:00:00Z "$REPO" "The dashboard works. The API response is too slow"
  row 2026-12-24T10:00:00Z "$REPO" "I didn't like the colour and theme of the landing page"
} >"$P/s.jsonl"
expect 0 "mine finds typed rejections" "2 candidate rejections" log mine --project "$REPO" --roots "$TMP/projects"
grep -q "filters are getting scrolled" "$TMP/out" && grep -q "colour and theme" "$TMP/out" && ok "both rejections shown" || bad "both rejections shown"
grep -q "Delegated task" "$TMP/out" && bad "relayed agent turn skipped" || ok "relayed agent turn skipped"
grep -q "API response" "$TMP/out" && bad "noun and cue in different sentences skipped" || ok "noun and cue in different sentences skipped"
expect 0 "mine --since filters by date" "1 candidate" log mine --project "$REPO" --roots "$TMP/projects" --since 2026-12-24
Q="$TMP/projects/elsewhere"; mkdir -p "$Q"
{
  row 2026-12-25T10:00:00Z "$TMP/tooling" "In shopfront, I don't like the layout of the cart page"
  row 2026-12-25T11:00:00Z "$TMP/tooling" "share the draft design first before you build it"
} >"$Q/shopfront.jsonl"
{ row 2026-12-25T12:00:00Z "$TMP/tooling" "I don't like the layout of the billing page"; } >"$Q/other.jsonl"
expect 0 "a session started elsewhere is skipped by default" "2 candidate" log mine --project "$REPO" --roots "$TMP/projects"
expect 0 "--mention adds sessions that name the project" "3 candidate" log mine --project "$REPO" --roots "$TMP/projects" --mention shopfront
grep -q "cart page.*(named)" "$TMP/out" && ok "a mention match is marked (named)" || bad "a mention match is marked (named)"
grep -q "billing page" "$TMP/out" && bad "a session that never names the project stays out" || ok "a session that never names the project stays out"
expect 0 "--loose keeps standards that are not complaints" "draft design first" log mine --project "$REPO" --roots "$TMP/projects" --mention shopfront --loose

echo "components"
C="$REPO/src"
printf '%s\n' 'export function Button({children}) { return <button className="btn">{children}</button> }' >"$C/ui/Button.tsx"
printf '%s\n' 'export const Input = (p) => <input className="field" {...p} />' >"$C/ui/Input.tsx"
printf '%s\n' 'export function Textarea(p) { return <textarea {...p} /> }' >"$C/ui/Textarea.tsx"
printf '%s\n' 'import {Button} from "../ui/Button"' 'export function Orders() { return <div><Button>Save</Button><Button>Export</Button></div> }' >"$C/pages/Orders.tsx"
expect 0 "clean tree: no duplicates, strict passes" "0 defined more than once, 0 files with raw" components "$C" --strict
grep -q "textarea" "$TMP/out" && ! grep -q "DUPLICATE" "$TMP/out" && ok "input and textarea are separate families" || bad "input and textarea are separate families"
grep -q "Button (ui/Button.tsx, 2 uses)" "$TMP/out" && ok "usage counted" || bad "usage counted"
printf '%s\n' 'export function Button2({label}) { return <button style={{color:"red"}}>{label}</button> }' >"$C/pages/Button2.tsx"
printf '%s\n' 'export function Settings() { return <form><button onClick={() => 1}>Go</button><input /></form> }' >"$C/pages/Settings.tsx"
expect 1 "second Button fails strict" "button +DUPLICATE" components "$C" --strict
grep -q "raw <button> x1 in pages/Settings.tsx" "$TMP/out" && ok "raw element outside the shared one reported" || bad "raw element outside the shared one reported"
expect 0 "without --strict it only reports" "1 defined more than once" components "$C"
mkdir -p "$TMP/cls/src" && printf '%s\n' 'export function A() { return <div><button className="btn-primary">A</button><button className="btn-ghost btn-sm">B</button><button>C</button></div> }' >"$TMP/cls/src/A.tsx"
expect 0 "class-based system counted" "3 raw <button> in 1 files, 2 use a shared class, 1 styled one by one" components "$TMP/cls/src"
expect 1 "one-off styled elements fail strict" - components "$TMP/cls/src" --strict
mkdir -p "$TMP/chk/ui" "$TMP/chk/pages" && printf '%s\n' 'export const Input = (p) => <input {...p} />' >"$TMP/chk/ui/Input.tsx"
printf '%s\n' 'export function F() { return <form><input type="checkbox" /><input type={"radio"} /><input type="hidden" name="x" /></form> }' >"$TMP/chk/pages/F.tsx"
expect 0 "checkbox, radio and hidden inputs are not raw text inputs" "0 files with raw" components "$TMP/chk" --strict
printf '%s\n' 'export function G() { return <input type="text" /> }' >"$TMP/chk/pages/G.tsx"
expect 1 "a raw text input still fails strict" "raw <input> x1 in pages/G.tsx" components "$TMP/chk" --strict
mkdir -p "$TMP/cls/src/node_modules/x" && printf '%s\n' 'export function Button(){return null}' >"$TMP/cls/src/node_modules/x/Button.tsx"
run components "$TMP/cls/src"; grep -q "DUPLICATE\|^button" "$TMP/out" && bad "node_modules ignored" || ok "node_modules ignored"
expect 0 "json output parses" "\"families\"" components "$C" --json
python3 -c 'import json,sys; json.load(open(sys.argv[1]))' "$TMP/out" && ok "json is valid" || bad "json is valid"

echo
echo "design_taste: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]
