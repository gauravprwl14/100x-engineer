#!/usr/bin/env bash
# Regression suite for scripts/artifact_check.py: each check fires on its defect and
# stays quiet on clean input. Run: bash tests/test_artifact_check.sh
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
TOOL="$ROOT/scripts/artifact_check.py"
PASS=0; FAIL=0
ok()  { PASS=$((PASS+1)); printf '  ok   %s\n' "$1"; }
bad() { FAIL=$((FAIL+1)); printf '  FAIL %s\n' "$1"; [ -s "$TMP/out" ] && sed 's/^/       /' "$TMP/out" | head -8; }

words() { python3 -c 'import sys; print(" ".join(["word"]*int(sys.argv[1])))' "$1"; }
# page <body> [title] : writes $TMP/p/page.html
mkdir -p "$TMP/p"
page() { printf '<!doctype html><html><head><title>%s</title><style>.a{content:"Lorem ipsum"}</style></head><body>%s</body></html>' "${2-Refund delays}" "$1" > "$TMP/p/page.html"; }
run() { ( cd "$TMP/p" && python3 "$TOOL" page.html >"$TMP/out" 2>&1 ); }
LEAD='<h1>Refund delays</h1><p>Refunds are late because one queue has a single worker.</p>'
fires() { run; rc=$?; [ "$rc" -eq 0 ] && grep -q "\[$2\]" "$TMP/out" && ok "$1" || bad "$1 (rc=$rc, want [$2])"; }
quiet() { run; rc=$?; [ "$rc" -eq 0 ] && grep -q ": 0 warnings" "$TMP/out" && ok "$1" || bad "$1 (rc=$rc)"; }

echo "--- clean"
page "$LEAD<h2>Cause</h2><p>One worker drains the queue.</p>"
quiet "a clean page has no warnings"
grep -q "cannot judge" "$TMP/out" && ok "output says it cannot judge clarity" || bad "no clarity disclaimer"

echo "--- title, h1, lead"
page "$LEAD" ""; fires "empty title" title
printf '<body><svg><title>icon</title></svg>%s</body>' "$LEAD" > "$TMP/p/page.html"; fires "an svg title is not a page title" title
page "<p>Refunds are late because one queue has a single worker.</p>"; fires "no h1" h1
page "<h1>Refund delays</h1><h2>Cause</h2><p>One worker drains the queue.</p>"; fires "no lead before the first section" lead
page "<h1>Refund delays</h1><p>$(words 70)</p><h2>Cause</h2>"; fires "lead that is not short" lead
page '<h1>Refund delays</h1><div class="answer">Refunds are late because one queue has a single worker.</div><h2>Cause</h2>'
quiet "a lead in a div counts"
page '<h1>Refund delays</h1>'; quiet "no sections, no lead rule"

echo "--- long paragraph"
page "$LEAD<p>$(words 95)</p>"; fires "95-word paragraph" long-paragraph
page "$LEAD<ul><li>$(words 95)</li></ul>"; fires "95-word list item" long-paragraph
page "$LEAD<p>$(words 90)</p>"; quiet "90 words is allowed"
page "$LEAD<p>$(words 50)</p><p>$(words 50)</p>"; quiet "two short paragraphs are not one long one"
page "$LEAD<pre>$(words 200)</pre><script>var a='$(words 200)'</script>"; quiet "pre and script are not prose"
page "$LEAD<p>$(python3 -c 'print("返金が遅い。"*40)')</p>"; fires "long Japanese paragraph" long-paragraph

echo "--- navigation"
long="$(for i in $(seq 1 20); do printf '<p>%s</p>' "$(words 80)"; done)"
page "$LEAD$long"; fires "1600 words with no in-page nav" nav
page "$LEAD<nav><a href='#a'>A</a><a href='#b'>B</a></nav>$long"; quiet "in-page links count as nav"
page "$LEAD<div role='tablist'></div>$long"; quiet "a tablist counts as nav"
page "$LEAD<nav></nav>$long"; quiet "an empty nav filled by script counts"
page "$LEAD<a href='https://example.com'>x</a>$long"; fires "external links are not nav" nav

echo "--- template text"
page "$LEAD<h2>Heading</h2>"; fires "unedited heading" template-text
page "$LEAD<p>A line of text</p>"; fires "unedited line" template-text
page "$LEAD<p>Lorem ipsum dolor sit amet.</p>"; fires "lorem ipsum" template-text
page "$LEAD<p>Press the Button under the Heading column.</p><button>Button</button>"
quiet "words used in a sentence, and one button label, are not template text"
page "$LEAD<p>Replace <code>Lorem ipsum</code> before launch.</p>"; quiet "quoted in code is not template text"

echo "--- glossary"
page "$LEAD<p>The DLQ fills up.</p>"; quiet "no glossary configured, no term check"
printf '{"artifact_glossary": ["DLQ"]}\n' > "$TMP/.100x.json"
fires "term used before it is defined (parent config)" undefined-term
printf '{"artifact_glossary": ["backoff"]}\n' > "$TMP/p/.100x.json"
run; grep -q "'DLQ'" "$TMP/out" && ok "child config adds to the parent list, never replaces it" || bad "parent term lost"
rm "$TMP/p/.100x.json"
page "$LEAD<p>The <dfn>DLQ</dfn> holds failed jobs. The DLQ fills up.</p>"; quiet "dfn defines"
page "$LEAD<p>The <dfn><code>DLQ</code></dfn> fills. The DLQ grows.</p>"; quiet "dfn around code defines"
page "$LEAD<p>The dead letter queue (DLQ) fills up.</p>"; quiet "expansion in brackets defines"
page "$LEAD<p>The DLQ (where failed jobs wait) fills up.</p>"; quiet "bracketed gloss after the term defines"
page "$LEAD<p>The <abbr title='dead letter queue'>DLQ</abbr> fills up.</p>"; quiet "abbr with a title defines"
page "<h1>DLQ delays</h1><p>Refunds are late because one queue has a single worker.</p><dl><dt>DLQ</dt><dd>Failed jobs.</dd></dl><p>The DLQ fills.</p>"
quiet "a heading mention is not a use; dt defines"
page "$LEAD<p>The DLQs are fine but sqsDLQx is a name.</p>"; fires "plural is a use" undefined-term
printf '{"artifact_glossary": "DLQ"}\n' > "$TMP/.100x.json"
page "$LEAD<p>The DLQ fills up.</p>"; run; rc=$?
[ "$rc" -eq 0 ] && grep -q "must be a list" "$TMP/out" && ok "a malformed glossary is reported, not fatal" || bad "malformed glossary (rc=$rc)"
rm "$TMP/.100x.json"
( cd "$TMP" && git init -q g && cd g && printf '{"artifact_glossary": ["DLQ"]}\n' > .100x.json && "$ROOT/bin/100x" check_index >"$TMP/out" 2>&1 )
grep -q "unknown key" "$TMP/out" && bad "other tools refuse artifact_glossary" || ok "other tools accept the artifact_glossary key"

echo "--- inputs and shipped kit"
( python3 "$TOOL" "$TMP/nope.html" >"$TMP/out" 2>&1 ); [ $? -eq 2 ] && ok "missing file exits 2" || bad "missing file exit code"
python3 "$TOOL" "$ROOT/skills/artifact-craft/assets/kit.html" >"$TMP/out" 2>&1
grep -q ": 0 warnings" "$TMP/out" && ok "kit.html passes artifact_check" || bad "kit.html has warnings"
grep -Eq '(src|href)="(https?:)?//' "$ROOT/skills/artifact-craft/assets/kit.html" \
  && bad "kit.html loads an outside resource" || ok "kit.html is self-contained"

echo
echo "artifact-check: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]
