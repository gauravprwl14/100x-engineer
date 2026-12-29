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
sed 's/^- Job: .*/- Job: add a todo in under five seconds/' good.md >b2a.md
expect 0 "a job that mentions a todo passes" "0 errors" brief check b2a.md
sed 's/^- Job: .*/- Job: TODO/' good.md >b2b.md
expect 1 "a bare TODO is a placeholder" "placeholder" brief check b2b.md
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
expect 1 "log add refuses without a DESIGN.md (it would hide the default theme)" "design contract first" log add --rule "x y z" --why "w"
[ ! -e DESIGN.md ] && ok "no DESIGN.md written" || bad "no DESIGN.md written"
printf '%s\n' '# Design contract' '' 'Tokens live in src/theme.css.' >DESIGN.md
expect 0 "log add creates the section in an existing DESIGN.md" "added T1" log add --rule "Long lists: search first, never a wall of chips" --why "too cluttered with many tags" --source "user, 2026-12-28"
grep -q "^## Taste log" DESIGN.md && grep -q "| T1 | Long lists" DESIGN.md && ok "section and row written" || bad "section and row written"
expect 0 "second rule appends T2" "added T2" log add --rule "Filters stay visible while the list scrolls" --why "filters scrolled away"
expect 1 "near-duplicate rule refused" "already logged as T1" log add --rule "Long lists: search first, never a wall of chips please" --why "same"
expect 0 "show lists both rules" "T2  Filters stay visible" log show
expect 0 "clean log passes check" "2 rules, 0 problems" log check
printf '%s\n' '# Brand' '' '## Colour' '' 'ink #111' '' '## Taste log' '' '| id | rule | why | source |' '|---|---|---|---|' \
  '| T1 | One primary action per screen | five blue buttons | user |' '| T1 | Sentence-case headings | shouting caps |  |' \
  '| T3 | Show undo after bulk actions |  | user |' '' '## Motion' '' 'ease-out' >"$TMP/D.md"
expect 1 "check catches a repeated id" "T1: id used twice" log check --design "$TMP/D.md"
printf '%s\n' '## Taste log' '' '| id | rule | why | source |' '|---|---|---|---|' '| T1 | One primary action | five buttons | user |' '| T2 | Errors say what to do next | dead end |' >"$TMP/bad.md"
expect 1 "check catches a row with a missing cell" "line 6: not a" log check --design "$TMP/bad.md"
expect 1 "check catches an empty why" "T3: empty or placeholder why" log check --design "$TMP/D.md"
cp "$TMP/D.md" "$REPO/D2.md"
expect 0 "add into an existing log" "added T4" log add --design D2.md --rule "Errors say what to do next" --why "dead-end error"
awk '/^## Taste log/{t=1} /^## Motion/{m=NR} t&&/T4/{r=NR} END{exit !(r && r<m)}' D2.md && ok "row lands inside the section, before the next" || bad "row lands inside the section, before the next"
grep -q "^ease-out" D2.md && ok "other sections kept" || bad "other sections kept"
printf '%s\n' '# D' '' '## Taste Log' '' '| id | rule | why | source |' '|---|---|---|---|' '| T1 | One primary action per screen | five buttons | user |' >D3.md
expect 0 "a '## Taste Log' heading is the same section" "added T2" log add --design D3.md --rule "Errors say what to do next" --why "dead end"
[ "$(grep -ci '^## taste log' D3.md)" -eq 1 ] && ok "no second section written" || bad "no second section written"
printf '%s\n' '# D' '' '## Taste log' '' '| id | rule | why | source |' '|---|---|---|---|' '| T1 | Show the todo count in the header | users lost track | user |' >"$TMP/todo.md"
printf '%s\n' '# D' '' '## Taste log' '' '### Lists' '' '| id | rule | why | source |' '|---|---|---|---|' '| T1 | Search first in long lists | chip wall | user |' '' '### Forms' '' '| T2 | Errors say what to do next | dead end | user |' '' '## Motion' >"$TMP/sub.md"
expect 0 "rows under ### subheadings stay in the log" "T2  Errors say what to do next" log show --design "$TMP/sub.md"
expect 0 "the log ends at the next ## heading" "2 rules, 0 problems" log check --design "$TMP/sub.md"
printf '%s\n' '# D' '' '##Taste log' '' '| T1 | x | y | z |' >"$TMP/nospace.md"
expect 0 "'##Taste log' (not a heading) does not crash show" "no taste log" log show --design "$TMP/nospace.md"
expect 0 "a rule that mentions a todo is not a placeholder" "1 rules, 0 problems" log check --design "$TMP/todo.md"
mkdir -p "$TMP/nogit" && printf '# D\n' >"$TMP/nogit/DESIGN.md"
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
expect 0 "mine finds typed rejections" "2 of 2 candidates shown" log mine --project "$REPO" --roots "$TMP/projects"
grep -q "filters are getting scrolled" "$TMP/out" && grep -q "colour and theme" "$TMP/out" && ok "both rejections shown" || bad "both rejections shown"
grep -q "Delegated task" "$TMP/out" && bad "relayed agent turn skipped" || ok "relayed agent turn skipped"
grep -q "API response" "$TMP/out" && bad "noun and cue in different sentences skipped" || ok "noun and cue in different sentences skipped"
expect 0 "mine --since filters by date" "1 of 1 candidates" log mine --project "$REPO" --roots "$TMP/projects" --since 2026-12-24
Q="$TMP/projects/elsewhere"; mkdir -p "$Q"
{
  row 2026-12-25T10:00:00Z "$TMP/tooling" "In shopfront, I don't like the layout of the cart page"
  row 2026-12-25T11:00:00Z "$TMP/tooling" "share the draft design first before you build it"
} >"$Q/shopfront.jsonl"
{ row 2026-12-25T12:00:00Z "$TMP/tooling" "I don't like the layout of the billing page"; } >"$Q/other.jsonl"
expect 0 "a session started elsewhere is skipped by default" "2 of 2 candidates" log mine --project "$REPO" --roots "$TMP/projects"
expect 0 "--mention adds sessions that name the project" "3 of 3 candidates" log mine --project "$REPO" --roots "$TMP/projects" --mention shopfront
grep -q "cart page.*(named)" "$TMP/out" && ok "a mention match is marked (named)" || bad "a mention match is marked (named)"
grep -q "billing page" "$TMP/out" && bad "a session that never names the project stays out" || ok "a session that never names the project stays out"
meta() { python3 -c 'import json,sys; print(json.dumps({"type":"user","isMeta":True,"timestamp":sys.argv[1],"cwd":sys.argv[2],"message":{"role":"user","content":sys.argv[3]}}))' "$@"; }
M="$TMP/projects/listing"; mkdir -p "$M"
{ meta 2026-12-26T09:00:00Z "$TMP/tooling" "Workspace projects: shopfront, billing-app"; row 2026-12-26T10:00:00Z "$TMP/tooling" "I don't like the layout of the invoice page"; } >"$M/s.jsonl"
run log mine --project "$REPO" --roots "$TMP/projects" --mention shopfront
grep -q "invoice page" "$TMP/out" && bad "a name only in an injected listing does not count" || ok "a name only in an injected listing does not count"
asst() { python3 -c 'import json,sys; print(json.dumps({"type":"assistant","timestamp":sys.argv[1],"message":{"role":"assistant","content":[{"type":sys.argv[2],"text":sys.argv[3],"input":{"cmd":sys.argv[3]}}]}}))' "$@"; }
T="$TMP/projects-tools"; mkdir -p "$T/p"
{ asst 2026-12-27T09:00:00Z tool_use "ls ~/work/shopfront ~/work/billing"; row 2026-12-27T10:00:00Z "$TMP/tooling" "I don't like the layout of the refund page"; } >"$T/p/tool.jsonl"
{ asst 2026-12-27T11:00:00Z text "I opened the shopfront checkout to compare."; row 2026-12-27T12:00:00Z "$TMP/tooling" "I don't like the layout of the coupon page"; } >"$T/p/prose.jsonl"
run log mine --project "$REPO" --roots "$T" --mention shopfront
grep -q "refund page" "$TMP/out" && bad "a name only in a tool call does not count" || ok "a name only in a tool call does not count"
grep -q "coupon page.*(named)" "$TMP/out" && ok "a name in the assistant's prose counts" || bad "a name in the assistant's prose counts"
expect 0 "--limit says how many were cut" "1 of 3 candidates shown .*other 2" log mine --project "$REPO" --roots "$TMP/projects" --mention shopfront --limit 1
expect 2 "no session folder is an error, not zero candidates" "no session directory found" log mine --project "$REPO" --roots "$TMP/none"
R="$TMP/projects-red/p"; mkdir -p "$R"
row 2026-12-26T10:00:00Z "$REPO" "I don't like the header colour, mail me at someone@example.com" >"$R/s.jsonl"
expect 0 "mine still lists a rejection holding an email" "header colour" log mine --project "$REPO" --roots "$TMP/projects-red"
grep -q "someone@example.com" "$TMP/out" && bad "the email is redacted" || ok "the email is redacted"
printf '%s\n' '{"type":"user","timestamp":1735000000,"cwd":"'"$REPO"'","message":{"role":"user","content":"I do not like the layout of this page"}}' >"$R/int.jsonl"
expect 0 "a numeric timestamp does not crash the miner" "header colour" log mine --project "$REPO" --roots "$TMP/projects-red"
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
mkdir -p "$TMP/sys/ui" && printf '%s\n' 'export function Button() { return <button /> }' >"$TMP/sys/ui/Button.tsx"
printf '%s\n' 'export function IconButton() { return <button /> }' >"$TMP/sys/ui/IconButton.tsx"
printf '%s\n' 'export function Card() { return null }' >"$TMP/sys/ui/Card.tsx"
printf '%s\n' 'export function Panel() { return null }' >"$TMP/sys/ui/Panel.tsx"
printf '%s\n' 'export function Grid() { return null }' >"$TMP/sys/ui/Grid.tsx"
printf '%s\n' 'export function DataTable() { return null }' >"$TMP/sys/ui/DataTable.tsx"
expect 0 "Button and IconButton, Card and Panel are not duplicates" "0 defined more than once" components "$TMP/sys" --strict
mkdir -p "$TMP/shad/components/ui" "$TMP/shad/app"
printf '%s\n' 'function Button(props) { return <button {...props} /> }' 'const buttonVariants = 1' 'export { Button, buttonVariants }' >"$TMP/shad/components/ui/button.tsx"
printf '%s\n' 'import { Button } from "@/components/ui/button"' 'export function Page() { return <Button>Go</Button> }' >"$TMP/shad/app/page.tsx"
expect 0 "a Button exported as export { Button } is the shared button" "Button \(components/ui/button.tsx, 1 uses\)" components "$TMP/shad" --strict
mkdir -p "$TMP/arrow/ui" "$TMP/arrow/pages" && printf '%s\n' 'export const Input = (p) => <input {...p} />' >"$TMP/arrow/ui/Input.tsx"
printf '%s\n' 'export function F({set}) { return <input onChange={(e) => set(e.target.checked)} type="checkbox" /> }' >"$TMP/arrow/pages/F.tsx"
expect 0 "a checkbox with an arrow handler is not a raw text input" "0 files with raw" components "$TMP/arrow" --strict
B="$TMP/based"; mkdir -p "$B/ui" "$B/pages" && (cd "$B" && git init -q . && git config user.email t@t && git config user.name t)
printf '%s\n' 'export function Button() { return <button className="x" /> }' >"$B/ui/Button.tsx"
printf '%s\n' 'export function Old() { return <button>old</button> }' >"$B/pages/Old.tsx"
(cd "$B" && git add -A && git commit -qm base)
expect 1 "without --base an old raw button fails strict" "raw <button> x1 in pages/Old.tsx" components "$B" --strict
cd "$B" || exit 1; expect 0 "with --base an untouched old raw button passes" "0 duplicate families and 0 files" components "$B" --strict --base HEAD
printf '%s\n' 'export function New() { return <button>new</button> }' >"$B/pages/New.tsx"
expect 1 "with --base a new raw button fails" "1 files with raw elements touch" components "$B" --strict --base HEAD; cd "$REPO" || exit 1
mkdir -p "$TMP/cls/src/node_modules/x" && printf '%s\n' 'export function Button(){return null}' >"$TMP/cls/src/node_modules/x/Button.tsx"
run components "$TMP/cls/src"; grep -q "DUPLICATE\|^button" "$TMP/out" && bad "node_modules ignored" || ok "node_modules ignored"
expect 0 "json output parses" "\"families\"" components "$C" --json
python3 -c 'import json,sys; json.load(open(sys.argv[1]))' "$TMP/out" && ok "json is valid" || bad "json is valid"

echo
echo "design_taste: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]
