#!/usr/bin/env bash
# Regression suite for scripts/ux_audit.py: a clean audit passes and scores to known numbers,
# and every way a finding, a verdict or a preview can lie is rejected (invented line, vague fix,
# unevidenced catastrophe, WCAG waved off as subjective, script smuggled into a preview).
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BIN="$ROOT/bin/100x"
TMP="$(cd "$(mktemp -d)" && pwd -P)"
trap 'rm -rf "$TMP"' EXIT
PASS=0; FAIL=0
ok()  { PASS=$((PASS+1)); printf '  ok   %-72s\n' "$1"; }
bad() { FAIL=$((FAIL+1)); printf '  FAIL %-72s\n' "$1"; [ -s "$TMP/out" ] && sed 's/^/       /' "$TMP/out" | head -8; }

REPO="$TMP/app"
mkdir -p "$REPO/src" && cd "$REPO" && git init -q . && git config user.email t@t && git config user.name t
printf '%s\n' 'export function Orders() {' '  return <div>' '    <button>Submit</button>' '    <button>Export</button>' \
  '    <button>Archive</button>' '    <img src="x.png" />' '    <p style="color:#aaa">Total</p>' '  </div>' '}' >src/orders.tsx
printf '%s\n' 'export function Checkout() {' '  return <button>Process</button>' '}' >src/checkout.tsx
printf '%s\n' 'export function Settings() {' '  return <h1>Settings</h1>' '}' >src/settings.tsx
git add . && git commit -qm init
A="$REPO/audit/a"
mkdir -p "$REPO/shots" && : >"$REPO/shots/orders-320.png"

cat >"$TMP/fx.py" <<'PY'
import json, pathlib, sys
cmd, d = sys.argv[1], pathlib.Path(sys.argv[2])
def w(rel, obj):
    p = d / rel; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(json.dumps(obj, indent=1))
def ev(ref, quote=None, grade="verified"):
    e = {"kind": "code", "ref": ref, "grade": grade}
    if quote: e["quote"] = quote
    return e
def f(id, lens, screen, comp, sev, eff, std, ref, quote, sol, title=None, **kw):
    x = {"id": id, "lens": lens, "screen": screen, "component": comp, "severity": sev, "effort": eff,
         "standard": std, "title": title or id + " title here", "problem": "Problem text for " + id + ".",
         "solution": sol, "evidence": [ev(ref, quote)]}
    x.update(kw); return x
def frag(name, extra=""):
    return "<h1>" + name + "</h1><p>realistic sample row</p>" + extra
def make():
    w("map.json", {"schema": 1, "app": "Shop", "surfaces": ["web"],
        "screens": [{"id": "orders", "name": "Orders", "route": "/orders", "file": "src/orders.tsx"},
                    {"id": "checkout", "name": "Checkout", "route": "/pay", "file": "src/checkout.tsx"},
                    {"id": "settings", "name": "Settings", "route": "/settings", "file": "src/settings.tsx"}],
        "shared": [{"id": "button", "file": "src/orders.tsx", "used_by": ["orders", "checkout"]}],
        "flows": [{"id": "buy", "name": "Buy", "steps": ["orders", "checkout"]},
                  {"id": "cfg", "name": "Configure", "steps": ["orders", "settings"]}]})
    L = {"nav": [f("NAV-1", "nav", "orders", "Toolbar", 2, "low", "Nielsen H4 Consistency and standards",
                   "src/orders.tsx:3", "Submit", 'Rename "Submit" to "Place order" here and on Checkout.')],
         "stranger": [f("STR-1", "stranger", "checkout", "PayButton", 3, "low",
                        "comprehension: primary action unclear within 5 seconds", "src/checkout.tsx:2", "Process",
                        'Replace the label "Process" with "Pay $42.00 now".'),
                      f("STR-2", "stranger", "settings", "TermsBox", 2, "low", "Nielsen H5 Error prevention",
                        "src/settings.tsx:2", "Settings", 'Move the consent checkbox next to the Save button with the label "I agree to the terms".')],
         "minimalist": [f("MIN-1", "minimalist", "orders", "Toolbar", 2, "medium",
                          "cognitive-load: Hick's Law with three equal buttons", "src/orders.tsx:4", "Export",
                          'Keep "Place order" as the only filled button; move Export and Archive into a "..." menu.'),
                        f("MIN-2", "minimalist", "orders", "Toolbar", 3, "medium",
                          "cognitive-load: Hick's Law competing calls to action", "src/orders.tsx:4", "Export",
                          'Demote Export and Archive to a "..." overflow menu beside the primary button.'),
                        f("MIN-3", "minimalist", "settings", "Wrapper", 1, "low", "slop: decorative wrapper card with no data",
                          "src/settings.tsx:1", "Settings", "Remove the outer card and let the heading sit on the page background.")],
         "standards": [f("STD-1", "standards", "orders", "Summary", 3, "low", "WCAG 2.2 SC 1.4.3",
                         "src/orders.tsx:7", "#aaa", "Change the Total text colour from #aaa to #595959 (7:1 on white).")],
         "friction": [f("FRI-1", "friction", "checkout", "Flow", 3, "medium", "flow: address and payment split over two pages",
                        "src/checkout.tsx:2", "Process",
                        "Merge address and payment into one page with address autocomplete, removing the interstitial review page.",
                        steps_before=5, steps_after=2)]}
    for k, v in L.items():
        w("findings/" + k + ".json", {"lens": k, "findings": v})
    keep = lambda i: {"id": i, "verdict": "keep", "reason": "Evidence confirmed in the cited lines."}
    w("verdicts.json", {"verdicts": [keep("NAV-1"), keep("STR-1"),
        {"id": "STR-2", "verdict": "reject", "kind": "defended-legal", "reason": "Consent checkbox is required for legal compliance."},
        keep("MIN-1"), {"id": "MIN-2", "verdict": "merge", "into": "MIN-1", "reason": "Same toolbar problem as MIN-1, found by the same lens."},
        {"id": "MIN-3", "verdict": "reject", "kind": "subjective", "reason": "Purely aesthetic preference with no comprehension cost."},
        keep("STD-1"), keep("FRI-1")]})
def preview():
    screens = []
    for sid, title in (("orders", "Orders"), ("checkout", "Checkout"), ("settings", "Settings")):
        tabs = ('<div class="m-row"><button data-tab="t/a">Items</button><button data-tab="t/b">History</button></div>'
                '<div data-tab-panel="t/a">items</div><div data-tab-panel="t/b">history</div>'
                '<button data-pin="cta" data-goto="checkout" class="m-primary">Place order</button>'
                '<button data-drawer-open="more">More</button><div class="m-drawer" data-drawer="more"><button data-drawer-close>Close</button></div>')
        screens.append({"id": sid, "title": title, "fix_ids": ["F1"], "before_source": "src/" + sid + ".tsx",
            "before_html": frag(title, '<button data-pin="old">Submit</button>'),
            "after": {"default": frag(title, tabs), "empty": '<div class="m-empty">Nothing here yet</div>',
                      "loading": '<div class="m-skeleton"></div>', "error": '<div class="m-error">Could not load. Retry</div>'},
            "pins": [{"side": "before", "target": "old", "note": "Vague label: users cannot tell what Submit does."},
                     {"side": "after", "target": "cta", "note": "One primary action, named by its result."}]})
    w("preview.json", {"schema": 1, "title": "Shop redesign", "screens": screens})
{"make": make, "preview": preview}[cmd]()
PY
mk()   { python3 "$TMP/fx.py" make "$1"; }
mkpv() { python3 "$TMP/fx.py" preview "$1"; }
# edit <dir> <file> '<python using d>': change one JSON file in place
edit() { python3 - "$1/$2" "$3" <<'PY'
import json, sys
p, code = sys.argv[1], sys.argv[2]
d = json.load(open(p)); exec(code); json.dump(d, open(p, "w"), indent=1)
PY
}
fresh() { rm -rf "$A"; mk "$A"; }
# rejects <label> <expected message fragment> <cmd...>: the command must exit 1 and print the fragment
rejects() {
  local label="$1" frag="$2"; shift 2
  "$@" >"$TMP/out" 2>&1; local rc=$?
  if [ "$rc" -eq 1 ] && grep -qF -- "$frag" "$TMP/out"; then ok "$label"; else bad "$label (rc=$rc)"; fi
}
UA() { "$BIN" ux_audit "$@"; }

echo "== clean audit"
fresh
UA check "$A" --repo "$REPO" >"$TMP/out" 2>&1 && ok "clean map, findings and verdicts pass check" || bad "clean audit rejected"
UA score "$A" --repo "$REPO" >"$TMP/out" 2>&1 && ok "score exits 0" || bad "score failed"
python3 - "$A/report.json" <<'PY' >"$TMP/out" 2>&1 && ok "scorecard numbers, ranking and merge are as computed" || bad "scorecard wrong"
import json, sys
r = json.load(open(sys.argv[1]))
a = r["scorecard"]["areas"]
assert a["navigation"]["score"] == 8.6, a["navigation"]
assert a["comprehension"]["score"] == 6.7 and a["accessibility"]["score"] == 6.7 and a["flow"]["score"] == 6.7
assert a["hierarchy"]["score"] == 6.7, a["hierarchy"]     # MIN-2 merged into MIN-1 keeps severity max(2,3)=3: 3 points, not 2+3
PY
python3 - "$A/report.json" <<'PY' >"$TMP/out" 2>&1 && ok "ranked by severity then effort; merged finding folded; overall 7.1" || bad "ranking wrong"
import json, sys
r = json.load(open(sys.argv[1]))
order = [(x["fix"], x["id"]) for x in r["ranked"]]
assert order == [("F1","STD-1"),("F2","STR-1"),("F3","FRI-1"),("F4","MIN-1"),("F5","NAV-1")], order
assert r["scorecard"]["overall"] == 7.1, r["scorecard"]["overall"]
assert r["defended"] == ["STR-2"] and r["rejected"] == ["MIN-3"]
assert "MIN-2" in r["ranked"][3]["merged_from"]
PY
cp "$A/report.json" "$TMP/r1.json"; UA score "$A" --repo "$REPO" >/dev/null 2>&1
cmp -s "$TMP/r1.json" "$A/report.json" && ok "same findings, same report.json byte for byte" || bad "score is not deterministic"
grep -q '^\*\*Health 7.1/10\*\*' "$A/report.md" && ok "report.md opens with the answer" || bad "report.md summary missing"
grep -q 'Defended elements' "$A/report.md" && grep -q 'legal compliance' "$A/report.md" && ok "defended element is listed with its reason, not dropped" || bad "defended section missing"
UA score "$A" --repo "$REPO" --fail-under 7 >"$TMP/out" 2>&1; [ $? -eq 1 ] && grep -q 'under 7' "$TMP/out" && ok "--fail-under trips on a weak area" || bad "--fail-under"
UA map "$A" --repo "$REPO" --mermaid 2>&1 | grep -q 'orders --> checkout' && ok "map --mermaid prints the journey edges" || bad "mermaid"

echo "== scoring rules"
fresh; edit "$A" findings/standards.json 'd["findings"][0]["severity"]=4'
UA score "$A" --repo "$REPO" >"$TMP/out" 2>&1; python3 -c 'import json,sys; sys.exit(0 if json.load(open(sys.argv[1]))["scorecard"]["areas"]["accessibility"]["score"]==4.0 else 1)' "$A/report.json" \
  && ok "a severity-4 finding caps its area at 4.0" || bad "catastrophe cap"
fresh; edit "$A" map.json 'd["screens"][2]["audited"]=False'
UA score "$A" --repo "$REPO" >"$TMP/out" 2>&1; grep -q PROVISIONAL "$TMP/out" && ok "under 80% coverage is flagged provisional" || bad "coverage flag"

echo "== evidence"
fresh; edit "$A" findings/nav.json 'd["findings"][0]["evidence"][0]["ref"]="src/orders.tsx:99"'
rejects "line beyond end of file is rejected" "is not among them" UA check "$A" --repo "$REPO"
fresh; edit "$A" findings/nav.json 'd["findings"][0]["evidence"][0]["quote"]="Never appears"'
rejects "quote absent from the cited lines is rejected" "quote not found" UA check "$A" --repo "$REPO"
fresh; edit "$A" findings/nav.json 'd["findings"][0]["evidence"][0]["ref"]="../../etc/passwd:1"'
rejects "path escaping the repository is rejected" "outside the repository" UA check "$A" --repo "$REPO"
fresh; edit "$A" findings/nav.json 'd["findings"][0]["evidence"][0]["ref"]="src/nope.tsx:1"'
rejects "missing file is rejected" "does not exist" UA check "$A" --repo "$REPO"
fresh; edit "$A" findings/standards.json 'd["findings"][0].update(severity=4); d["findings"][0]["evidence"][0]["grade"]="inferred"'
rejects "severity 4 on inferred evidence only is rejected" "needs at least one verified" UA check "$A" --repo "$REPO"
fresh; edit "$A" findings/nav.json 'd["findings"][0]["evidence"]=[{"kind":"render","ref":"shots/missing.png","grade":"verified"}]'
rejects "render evidence must be a real file in the audit folder" "not a file inside the audit folder" UA check "$A" --repo "$REPO"
fresh; cp "$REPO/shots/orders-320.png" "$A/orders-320.png"; edit "$A" findings/nav.json 'd["findings"][0]["evidence"]=[{"kind":"render","ref":"orders-320.png","grade":"verified"}]'
UA check "$A" --repo "$REPO" >"$TMP/out" 2>&1 && ok "render evidence pointing at a real screenshot passes" || bad "render evidence rejected"

echo "== finding quality"
fresh; edit "$A" findings/nav.json 'd["findings"][0]["solution"]="Consider improving the label so users understand it better."'
rejects "vague solution is rejected" "vague verb" UA check "$A" --repo "$REPO"
fresh; edit "$A" findings/nav.json 'd["findings"][0]["standard"]="best practice"'
rejects "unnamed standard is rejected" "standard must be" UA check "$A" --repo "$REPO"
fresh; edit "$A" findings/nav.json 'd["findings"][0]["screen"]="ghost"'
rejects "screen not in the map is rejected" "not in map.json" UA check "$A" --repo "$REPO"
fresh; edit "$A" findings/nav.json 'd["findings"][0]["id"]="STD-1"'
rejects "id prefix must match the lens" "id must look like NAV-1" UA check "$A" --repo "$REPO"
fresh; edit "$A" findings/friction.json 'd["findings"][0]["solution"]="Add tooltips to every field in the checkout so the steps are understood."'
rejects "friction lens bans obvious tips" "obvious tip" UA check "$A" --repo "$REPO"
fresh; edit "$A" findings/friction.json 'd["findings"][0]["steps_after"]=5'
rejects "friction win must cut steps" "steps_before and steps_after" UA check "$A" --repo "$REPO"
fresh; edit "$A" findings/friction.json 'd["findings"]=[]'
rejects "an empty lens needs a reason" "none_found_reason" UA check "$A" --repo "$REPO"
fresh; edit "$A" findings/friction.json 'd["findings"]=[]; d["none_found_reason"]="Every flow is already one page; step counts checked on both journeys."'
edit "$A" verdicts.json 'd["verdicts"]=[v for v in d["verdicts"] if v["id"]!="FRI-1"]'
UA check "$A" --repo "$REPO" >"$TMP/out" 2>&1 && ok "an empty lens with a stated reason passes" || bad "none_found_reason rejected"
fresh; rm "$A/findings/stranger.json"
rejects "a lens that never reported is rejected" "findings/stranger.json" UA check "$A" --repo "$REPO"

echo "== defender"
fresh; edit "$A" verdicts.json 'd["verdicts"]=[v for v in d["verdicts"] if v["id"]!="NAV-1"]'
rejects "a finding with no verdict is rejected" "no verdict for NAV-1" UA check "$A" --repo "$REPO"
fresh; edit "$A" verdicts.json 'v=[x for x in d["verdicts"] if x["id"]=="STD-1"][0]; v.update(verdict="reject",kind="subjective",reason="Looks fine to me, just a style choice here.")'
rejects "WCAG finding cannot be rejected as subjective" "a WCAG failure is not subjective" UA check "$A" --repo "$REPO"
fresh; edit "$A" verdicts.json 'v=[x for x in d["verdicts"] if x["id"]=="STD-1"][0]; v.update(verdict="reject",kind="false-positive",reason="The text sits on a dark panel, not white.")'
rejects "false-positive needs counter evidence" "counter_evidence" UA check "$A" --repo "$REPO"
fresh; edit "$A" verdicts.json 'v=[x for x in d["verdicts"] if x["id"]=="STD-1"][0]; v.update(verdict="reject",kind="false-positive",reason="The text sits on a dark panel, not white.",counter_evidence=[{"kind":"code","ref":"src/orders.tsx:6","quote":"img","grade":"verified"}])'
UA check "$A" --repo "$REPO" >"$TMP/out" 2>&1 && ok "false-positive with real counter evidence passes" || bad "false-positive with evidence rejected"
fresh; edit "$A" verdicts.json 'v=[x for x in d["verdicts"] if x["id"]=="NAV-1"][0]; v.update(verdict="downgrade",severity=2,reason="Label is clear in context of the page.")'
rejects "downgrade must lower the severity" "severity lower" UA check "$A" --repo "$REPO"
fresh; edit "$A" verdicts.json 'v=[x for x in d["verdicts"] if x["id"]=="MIN-2"][0]; v["into"]="MIN-3"'
rejects "merge into a rejected finding is rejected" "does not survive" UA check "$A" --repo "$REPO"
fresh; edit "$A" verdicts.json 'v=[x for x in d["verdicts"] if x["id"]=="NAV-1"][0]; v["reason"]="ok"'
rejects "a verdict with no reason is rejected" "reason must say why" UA check "$A" --repo "$REPO"
fresh; edit "$A" map.json 'd["screens"].append({"id":"lonely","name":"Lonely","route":"/x"})'
UA map "$A" --repo "$REPO" >"$TMP/out" 2>&1; grep -q 'lonely is in no flow' "$TMP/out" && ok "a screen in no flow is warned about" || bad "orphan screen not flagged"

echo "== preview"
fresh; mkpv "$A"; UA score "$A" --repo "$REPO" >/dev/null 2>&1
UA preview "$A" --repo "$REPO" >"$TMP/out" 2>&1 && [ -s "$A/ux-redesign-preview.html" ] && ok "clean preview builds" || bad "preview failed"
! grep -qE 'https?://' "$A/ux-redesign-preview.html" && ok "built page references no external URL (offline, no CDN)" || bad "external URL in page"
python3 - "$A/ux-redesign-preview.html" <<'PY' >"$TMP/out" 2>&1 && ok "page holds the data, the shell code and no placeholder" || bad "page content"
import sys, re
t = open(sys.argv[1]).read()
assert "__DATA__" not in t and "__TITLE__" not in t
assert "Place order" in t and "attachShadow" in t and "Show annotation pins" in t
PY
python3 - "$A/ux-redesign-preview.html" <<'PY' >"$TMP/out" 2>&1 && ok "preview shell wires pin highlight/scroll, clamps edge pins, explains disabled states, and avoids ghost notes" || bad "preview shell UX fixes"
import sys
t = open(sys.argv[1]).read()
assert 'function highlightNote(' in t and 'li[data-pin="' in t and 'scrollIntoView' in t
assert 'addEventListener("click"' in t and 'addEventListener("focus"' in t
assert 'Pins apply to Default state only.' in t
assert 'Math.max(14,Math.min(maxX,' in t and 'Math.max(14,Math.min(maxY,' in t
assert 'Before captures the shipping default state' in t
PY
fresh; mkpv "$A"; edit "$A" preview.json 'd["screens"][0]["pins"][0]["note"]="</script><img src=x onerror=alert(1)> pin note"'
UA preview "$A" --repo "$REPO" --out "$A/x.html" >/dev/null 2>&1
python3 - "$A/x.html" <<'PY' >"$TMP/out" 2>&1 && ok "a hostile pin note cannot close the data script tag" || bad "script injection through data"
import sys
t = open(sys.argv[1]).read()
assert t.count("</script>") == 2 and "<img src=x" not in t
PY
fresh; mkpv "$A"; edit "$A" preview.json 'd["screens"][0]["after"]["default"]+="<script>alert(1)</script>"'
rejects "script in a fragment is rejected" "tag <script> is not allowed" UA preview "$A" --repo "$REPO"
fresh; mkpv "$A"; edit "$A" preview.json 'd["screens"][0]["before_html"]+="<img src=\"https://evil.example/p.png\">"'
rejects "external URL in a fragment is rejected" "external URL" UA preview "$A" --repo "$REPO"
fresh; mkpv "$A"; edit "$A" preview.json 'd["screens"][0]["before_html"]+="<button onclick=\"x()\">a</button>"'
rejects "inline handler in a fragment is rejected" "handler" UA preview "$A" --repo "$REPO"
fresh; mkpv "$A"; edit "$A" preview.json 'del d["screens"][0]["after"]["error"]'
rejects "a missing state is rejected" "after.error" UA preview "$A" --repo "$REPO"
fresh; mkpv "$A"; edit "$A" preview.json 'd["screens"][0]["pins"][1]["target"]="nothing"'
rejects "a pin with no target element is rejected" "no data-pin='nothing'" UA preview "$A" --repo "$REPO"
fresh; mkpv "$A"; edit "$A" preview.json 'd["screens"][0]["after"]["default"]+="<a data-goto=\"nowhere\">x</a>"'
rejects "navigation to an unknown screen is rejected" "not a screen id" UA preview "$A" --repo "$REPO"
fresh; mkpv "$A"; edit "$A" preview.json 'd["screens"][0]["after"]["default"]+="<button data-tab=\"z/q\">x</button>"'
rejects "a tab with no panel is rejected" "needs a data-tab-panel" UA preview "$A" --repo "$REPO"
fresh; mkpv "$A"; edit "$A" preview.json 'd["screens"][0]["before_source"]="src/ghost.tsx"'
rejects "before must cite a real source file" "before_source" UA preview "$A" --repo "$REPO"
fresh; mkpv "$A"; UA score "$A" --repo "$REPO" >/dev/null 2>&1; edit "$A" preview.json 'd["screens"][0]["fix_ids"]=["F99"]'
rejects "a fix id absent from report.json is rejected" "F99 is not a fix" UA preview "$A" --repo "$REPO"
fresh; mkpv "$A"; edit "$A" preview.json 'd["screens"]=d["screens"]*2+d["screens"][:1]'
rejects "more than five screens is rejected" "1 to 5" UA preview "$A" --repo "$REPO"

echo "== hostile fragments (each payload passed the first, regex-based check)"
IMG='src=\"data:image/png;base64,AA==\"'
frag_rejects() { # label, html appended to before_html, expected message
  fresh; mkpv "$A"
  python3 - "$A/preview.json" "$2" <<'PY'
import json, sys
p, h = sys.argv[1], sys.argv[2]
d = json.load(open(p)); d["screens"][0]["before_html"] += h; json.dump(d, open(p, "w"))
PY
  rejects "$1" "$3" UA preview "$A" --repo "$REPO"
}
frag_rejects "slash-separated onerror is rejected" "<img src=\"data:image/png;base64,AA==\"/onerror=document.title=1>" "event handler"
frag_rejects "svg onload is rejected" "<svg/onload=document.title=1>" "tag <svg> is not allowed"
frag_rejects "entity-encoded javascript: href is rejected" "<a href=\"&#106;avascript:alert(1)\">x</a>" "in-page #anchor"
frag_rejects "entity-encoded https src is rejected" "<img src=\"&#104;ttps://evil.example/x.png\">" "external URL"
frag_rejects "srcset is rejected" "<img srcset=\"https://evil.example/x.png 2x\" src=\"data:image/png;base64,AA==\">" "srcset is not allowed"
frag_rejects "CSS-escaped url( is rejected" "<div style=\"background:u\\72l(https://evil.example/x)\">x</div>" "backslash escape"
frag_rejects "backslash URL is rejected" "<img src=\"\\\\\\\\evil.example/x.png\">" "data:image/"
frag_rejects "iframe is rejected" "<iframe src=\"data:text/html,x\"></iframe>" "tag <iframe> is not allowed"
fresh; mkpv "$A"; UA score "$A" --repo "$REPO" >/dev/null 2>&1; UA preview "$A" --repo "$REPO" >/dev/null 2>&1
python3 - "$A/ux-redesign-preview.html" <<'PY' >"$TMP/out" 2>&1 && ok "page carries a CSP whose script hash matches the shipped script" || bad "CSP missing or stale"
import base64, hashlib, re, sys
t = open(sys.argv[1]).read()
csp = re.search(r'Content-Security-Policy" content="([^"]+)"', t).group(1)
code = re.findall(r"<script>(.*?)</script>", t, re.S)[0]
h = base64.b64encode(hashlib.sha256(code.encode()).digest()).decode()
assert "sha256-" + h in csp and "default-src 'none'" in csp and "unsafe-inline'" in csp.split("style-src")[1] and "script-src 'unsafe" not in csp, csp
PY

echo "== review fixes"
fresh; edit "$A" findings/nav.json 'del d["findings"][0]["evidence"][0]["quote"]'
rejects "code evidence without a quote fails check" "needs a quote" UA check "$A" --repo "$REPO"
fresh; edit "$A" findings/nav.json 'd["findings"][0]["standard"]=None'
UA check "$A" --repo "$REPO" >"$TMP/out" 2>&1; rc=$?
[ "$rc" -eq 1 ] && grep -q "standard must be" "$TMP/out" && ! grep -q Traceback "$TMP/out" && ok "a null standard is an error message, not a traceback" || bad "null standard (rc=$rc)"
fresh; edit "$A" findings/nav.json 'd["findings"][0]["screen"]=["orders"]'
UA check "$A" --repo "$REPO" >"$TMP/out" 2>&1; rc=$?
[ "$rc" -eq 1 ] && ! grep -q Traceback "$TMP/out" && ok "a list-valued screen is an error message, not a traceback" || bad "list screen (rc=$rc)"
fresh; edit "$A" verdicts.json 'v=[x for x in d["verdicts"] if x["id"]=="STD-1"][0]; v.update(verdict="reject",kind="defended-a11y",reason="This text is decorative and read by no one at all.")'
rejects "WCAG finding rejected as defended-a11y needs counter evidence" "counter_evidence" UA check "$A" --repo "$REPO"
fresh; edit "$A" verdicts.json 'v=[x for x in d["verdicts"] if x["id"]=="STD-1"][0]; v.update(verdict="reject",kind="defended-legal",reason="This grey legal notice colour is mandated by the regulator.")'
UA check "$A" --repo "$REPO" >"$TMP/out" 2>&1 && ok "WCAG finding defended as legal needs no counter evidence" || bad "defended-legal rejected"
fresh; edit "$A" verdicts.json 'v=[x for x in d["verdicts"] if x["id"]=="STD-1"][0]; v.update(verdict="downgrade",severity=1,reason="Only the total label is affected, not the amount.")'
rejects "downgrading a WCAG finding needs counter evidence" "counter_evidence" UA check "$A" --repo "$REPO"
fresh; edit "$A" verdicts.json 'v=[x for x in d["verdicts"] if x["id"]=="NAV-1"][0]; v.update(verdict="downgrade",severity=1,reason="The label is clear from the page heading above it.")'
UA score "$A" --repo "$REPO" >/dev/null 2>&1; python3 -c 'import json,sys; sys.exit(0 if json.load(open(sys.argv[1]))["scorecard"]["areas"]["navigation"]["score"]==9.6 else 1)' "$A/report.json" \
  && ok "a downgrade verdict lowers the severity used in scoring" || bad "downgrade not applied to score"
fresh; edit "$A" findings/minimalist.json 'f=dict(d["findings"][0]); f["id"]="MIN-4"; f["title"]="MIN-4 duplicate toolbar issue"; d["findings"].append(f)'
edit "$A" verdicts.json 'd["verdicts"].append({"id":"MIN-4","verdict":"keep","reason":"Same lines show the same problem here."})'
UA score "$A" --repo "$REPO" >/dev/null 2>&1; python3 -c 'import json,sys; r=json.load(open(sys.argv[1])); assert len(r["ranked"])==5 and "MIN-4" in r["ranked"][3]["merged_from"], r["ranked"]' "$A/report.json" >"$TMP/out" 2>&1 \
  && ok "same screen, same evidence, same area collapses to one fix" || bad "auto-dedupe"
fresh; python3 - "$A" <<'PY'
import json, pathlib, sys
d = pathlib.Path(sys.argv[1]); v = json.load(open(d / "verdicts.json"))
for lens, pre, std in (("minimalist", "MIN", "slop: decorative wrapper with zero data"), ("friction", "FRI", None), ("nav", "NAV", "Nielsen H4 Consistency and standards")):
    fl = json.load(open(d / "findings" / (lens + ".json")))
    base = fl["findings"][0]
    for n in range(10, 18):
        f = json.loads(json.dumps(base)); f["id"] = "%s-%d" % (pre, n); f["title"] = "%s filler fix %d" % (pre, n)
        f["evidence"][0]["ref"] = "src/orders.tsx:%d" % (n - 9); f["evidence"][0]["quote"] = open(str(d.parent.parent / "src/orders.tsx")).read().splitlines()[n - 10].strip()[:6]
        f["screen"] = "orders"
        fl["findings"].append(f); v["verdicts"].append({"id": f["id"], "verdict": "keep", "reason": "Evidence holds in the cited lines here."})
    json.dump(fl, open(d / "findings" / (lens + ".json"), "w"))
json.dump(v, open(d / "verdicts.json", "w"))
PY
UA score "$A" --repo "$REPO" >"$TMP/out" 2>&1; [ "$(wc -l <"$A/report.md")" -gt 150 ] && grep -q '^## Contents' "$A/report.md" && ok "a report over 150 lines gets a Contents table" || { bad "contents table (lines $(wc -l <"$A/report.md"))"; }
fresh; mkpv "$A"; edit "$A" preview.json 'd["screens"][0]["after"]["default"]+="<button data-drawer-open=\"ghost\">x</button>"'
rejects "a drawer opener with no drawer is rejected" "without a drawer" UA preview "$A" --repo "$REPO"
fresh; mkpv "$A"; UA score "$A" --repo "$REPO" >/dev/null 2>&1
UA preview "$A" --repo "$REPO" --out src/orders.tsx >"$TMP/out" 2>&1; rc=$?
[ "$rc" -eq 2 ] && git -C "$REPO" diff --quiet -- src/orders.tsx && ok "preview --out cannot overwrite a source file" || bad "preview overwrote source (rc=$rc)"
UA preview "$A" --repo "$REPO" --out "$REPO/notes.txt" >"$TMP/out" 2>&1; [ $? -eq 2 ] && ok "preview --out must be .html" || bad "preview --out suffix"
UA preview "$A" --repo "$REPO" --out "$REPO/shared-preview.html" >"$TMP/out" 2>&1 && [ -f "$REPO/shared-preview.html" ] && ok "preview --out to a new .html in the repo is allowed" || bad "preview --out new html"
fresh; mkpv "$A"; edit "$A" preview.json 'd["screens"][0]["before_html"]="<h1>Zzzqq wwwvv</h1><p>Totally invented words</p>"'
UA preview "$A" --repo "$REPO" >"$TMP/out" 2>&1; grep -q 'appears in before_source' "$TMP/out" && ok "a Before sharing no text with its source draws a warning" || bad "no warning for invented Before"

echo "== parser differentials and containment (second review)"
frag_rejects "an unterminated final tag is rejected" "<img src=\"data:image/png;base64,AA==\" onerror=\"x()\"" "ends inside a tag"
frag_rejects "CDATA hiding a tag is rejected" "<![CDATA[ > <img onerror=x> ]]>" "comments, CDATA"
frag_rejects "a bogus comment is rejected" "<!--> <img onerror=x> -->" "comments, CDATA"
fresh; mkpv "$A"; edit "$A" preview.json 'd["title"]="x href=http://evil/"; d["screens"][0]["before_html"]+="<a class=__TITLE__>link text</a>"'
UA preview "$A" --repo "$REPO" --out "$A/t.html" >/dev/null 2>&1
grep -qF 'class=__TITLE__' "$A/t.html" && ! grep -q 'class=x href' "$A/t.html" && ok "a placeholder inside a fragment is not substituted a second time" || bad "title substitution reaches fragments"
grep -q 'contain:paint' "$ROOT/scripts/data/ux_preview_shell.html" && grep -q 'function clean' "$ROOT/scripts/data/ux_preview_shell.html" && ok "shell traps fixed overlays and re-sanitises with the browser's parser" || bad "shell hardening missing"
fresh; mkpv "$A"; ln -s notes-new.txt "$REPO/linked.html"
UA preview "$A" --repo "$REPO" --out "$REPO/linked.html" >"$TMP/out" 2>&1; rc=$?
[ "$rc" -eq 2 ] && [ ! -e "$REPO/notes-new.txt" ] && ok "preview --out refuses a symlink and writes nothing behind it" || bad "symlinked --out (rc=$rc)"
fresh; mkpv "$A"; edit "$A" preview.json 'd["screens"][0]["before_source"]="/etc/hosts"'
rejects "before_source outside the repository is rejected" "before_source" UA preview "$A" --repo "$REPO"
fresh; edit "$A" map.json 'd["screens"][0]["file"]="../app/src/orders.tsx"'
UA check "$A" --repo "$REPO" >"$TMP/out" 2>&1; python3 - "$TMP/out" <<'PY' && ok "a map file path that climbs out is judged by its resolved location" || bad "map file containment"
import sys
t = open(sys.argv[1]).read()
assert "Traceback" not in t
PY
fresh; edit "$A" findings/nav.json 'd["findings"][0]["evidence"][0]["ref"]="src/orders.tsx\u0000x:3"'
UA check "$A" --repo "$REPO" >"$TMP/out" 2>&1; rc=$?
[ "$rc" -eq 1 ] && ! grep -q Traceback "$TMP/out" && ok "a NUL byte in a ref is an error message, not a traceback" || bad "NUL ref (rc=$rc)"

echo "== third review: paths from a subdirectory, malformed output, self-attested evidence"
fresh; mkpv "$A"; UA score "$A" --repo "$REPO" >/dev/null 2>&1; printf 'keep me\n' >"$REPO/index.html"; mkdir -p "$REPO/sub"
(cd "$REPO/sub" && "$BIN" ux_audit preview ../audit/a --out index.html >"$TMP/out" 2>&1); rc=$?
[ "$rc" -eq 0 ] && [ "$(cat "$REPO/index.html")" = "keep me" ] && [ -f "$REPO/sub/index.html" ] && ok "preview --out from a subdirectory writes where it says, not over the root file" || bad "subdir --out (rc=$rc)"
(cd "$REPO/sub" && "$BIN" ux_audit preview ../audit/a --out ../index.html >"$TMP/out" 2>&1); rc=$?
[ "$rc" -eq 2 ] && [ "$(cat "$REPO/index.html")" = "keep me" ] && ok "preview --out refuses an existing file the path reaches from a subdirectory" || bad "subdir overwrite (rc=$rc)"
(cd "$REPO/sub" && "$BIN" ux_audit score ../audit/a >"$TMP/out" 2>&1); [ $? -eq 0 ] && ok "score accepts a relative audit dir from a subdirectory" || bad "subdir score"
rm -f "$REPO/index.html" "$REPO/sub/index.html"
fresh; mkpv "$A"; UA score "$A" --repo "$REPO" >/dev/null 2>&1; printf '<p>dump</p>' >"$A/dump.html"
UA preview "$A" --repo "$REPO" --out "$A/dump.html" >"$TMP/out" 2>&1; rc=$?
[ "$rc" -eq 2 ] && [ "$(cat "$A/dump.html")" = "<p>dump</p>" ] && ok "preview --out will not replace another .html in the audit folder" || bad "dump overwritten (rc=$rc)"
UA preview "$A" --repo "$REPO" >/dev/null 2>&1 && UA preview "$A" --repo "$REPO" >"$TMP/out" 2>&1 && ok "the default preview can be rebuilt" || bad "default preview rerun"
fresh; mkpv "$A"; ln -s ../../fresh-target.html "$A/link.html" 2>/dev/null; UA preview "$A" --repo "$REPO" --out "$A/link.html" >"$TMP/out" 2>&1; rc=$?
[ "$rc" -eq 2 ] && [ ! -e "$REPO/fresh-target.html" ] && ok "a symlink to a new .html is refused and nothing is created behind it" || bad "symlink to html (rc=$rc)"
for edit_expr in 'del d["findings"][0]["id"]' 'd["findings"][0]["id"]=["NAV-1"]' 'd["findings"][0].pop("severity")'; do
  fresh; edit "$A" findings/nav.json "$edit_expr"
  [ "$edit_expr" = 'd["findings"][0].pop("severity")' ] && edit "$A" verdicts.json '[x.update({"verdict":"downgrade","severity":1}) for x in d["verdicts"] if x["id"]=="NAV-1"]'
  UA check "$A" --repo "$REPO" >"$TMP/out" 2>&1; rc=$?
  [ "$rc" -eq 1 ] && ! grep -q Traceback "$TMP/out" && ok "malformed finding ($edit_expr) is an error message, not a traceback" || bad "traceback for $edit_expr (rc=$rc)"
done
fresh; edit "$A" map.json 'del d["screens"][0]["name"]'
UA map "$A" --mermaid --repo "$REPO" >"$TMP/out" 2>&1; rc=$?
[ "$rc" -eq 1 ] && ! grep -q Traceback "$TMP/out" && ok "map --mermaid on a map with errors reports them without crashing" || bad "mermaid traceback (rc=$rc)"
fresh; edit "$A" findings/nav.json 'd["findings"][0]["severity"]=4; d["findings"][0]["evidence"]=[{"kind":"render","ref":"map.json","grade":"verified"}]'
rejects "render evidence cannot be the audit's own JSON" "own JSON" UA check "$A" --repo "$REPO"
fresh; edit "$A" findings/nav.json 'd["findings"][0]["severity"]=4; d["findings"][0]["evidence"]=[{"kind":"tool","ref":"tool-output.txt","quote":"invented output","grade":"verified"}]'
rejects "verified tool evidence needs a saved output file holding the quote" "saved output file" UA check "$A" --repo "$REPO"
printf 'axe: 1 serious violation: invented output\n' >"$A/tool-output.txt"
UA check "$A" --repo "$REPO" >"$TMP/out" 2>&1; [ $? -eq 0 ] && ok "verified tool evidence passes when the saved output holds the quote" || bad "tool evidence with file"
fresh; edit "$A" findings/nav.json 'd["findings"][0]["evidence"][0]["ref"]="src/orders.tsx:1"; d["findings"][0]["evidence"][0]["quote"]="Total"'
rejects "a quote more than three lines after the cited range is not found" "quote not found" UA check "$A" --repo "$REPO"
fresh; edit "$A" findings/nav.json 'd["findings"][0]["evidence"][0]["ref"]="src/orders.tsx:1"; d["findings"][0]["evidence"][0]["quote"]="Export"'
UA check "$A" --repo "$REPO" >"$TMP/out" 2>&1; [ $? -eq 0 ] && ok "a quote exactly three lines after the cited range is found" || bad "quote window edge"
fresh; edit "$A" map.json 'd["screens"][0]["audited"]="false"'
rejects "audited must be a boolean" "audited must be true or false" UA map "$A" --repo "$REPO"
fresh; mkpv "$A"; edit "$A" preview.json 'd["screens"].append(json.loads(json.dumps(d["screens"][0])))'
rejects "two preview screens sharing an id are rejected" "share an id" UA check "$A" --repo "$REPO"

echo "== new"
cd "$REPO" && UA new demo-run >"$TMP/out" 2>&1 && [ -f "$REPO/docs/engineering/ux-audits/demo-run/map.json" ] \
  && [ -f "$REPO/docs/engineering/ux-audits/demo-run/findings/friction.json" ] && ok "new scaffolds map, five lens files and verdicts" || bad "new"
UA new demo-run >"$TMP/out" 2>&1; [ $? -eq 2 ] && ok "new refuses to overwrite an existing audit" || bad "new overwrote"
UA new "../escape" >"$TMP/out" 2>&1; [ $? -eq 2 ] && ok "new refuses a path-like slug" || bad "slug escape"
mkdir "$TMP/nogit" && cd "$TMP/nogit" && UA new x >"$TMP/out" 2>&1; [ $? -eq 2 ] && ok "new refuses outside a git repository" || bad "no-git write"

echo; echo "passed $PASS, failed $FAIL"
[ "$FAIL" -eq 0 ]
