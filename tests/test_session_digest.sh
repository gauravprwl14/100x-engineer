#!/usr/bin/env bash
# Regression suite for scripts/session_digest.py: clean render, HTML/SVG escaping,
# T3 html_render contract, seen.json deduplication, HUNDREDX_HOME isolation, and
# rejection of malformed or out-of-bounds digest payloads.
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BIN="$ROOT/bin/100x"
TMP="$(cd "$(mktemp -d)" && pwd -P)"
trap 'rm -rf "$TMP"' EXIT
PASS=0; FAIL=0
ok()  { PASS=$((PASS+1)); printf '  ok   %-64s\n' "$1"; }
bad() { FAIL=$((FAIL+1)); printf '  FAIL %-64s\n' "$1"; [ -s "$TMP/out" ] && sed 's/^/       /' "$TMP/out" | head -8; }

export HUNDREDX_HOME="$TMP/home"
unset HUNDREDX_SESSIONS_DIR T3CODE_THREAD_ID CLAUDE_CODE_SESSION_ID

echo "== schema"
"$BIN" session_digest schema >"$TMP/schema.json" 2>"$TMP/out" \
  && python3 -c 'import json,sys; s=json.load(open(sys.argv[1])); assert set(s["required"])=={"title","issue","done","expect","mindmap"}' "$TMP/schema.json" \
  && ok "schema prints valid JSON Schema with required keys" \
  || bad "schema command failed"

cat >"$TMP/valid.json" <<'JSON'
{
  "title": "Fix <script> & race in album settle",
  "issue": "Settling threads lost quick context and needed XSS-safe <svg> rendering.",
  "done": [
    "Built session_digest renderer with atomic writes",
    "Verified seen.json deduplication across settle triggers"
  ],
  "expect": [
    "Inline card renders in T3 Code and archives to ~/.config/100x/sessions"
  ],
  "mindmap": {
    "root": "Settle <Digest>",
    "branches": [
      {"label": "Triggers & Hooks", "items": ["/thread-settle", "Auto-settle", "SessionEnd"]},
      {"label": "Outputs", "items": ["Inline SVG", "QMD Markdown"]}
    ]
  }
}
JSON

echo "== dry-run writes nothing"
"$BIN" session_digest render --input "$TMP/valid.json" --date 2026-12-25 --thread-id t3-abc12345 --dry-run >"$TMP/out" 2>&1 \
  && [ ! -d "$HUNDREDX_HOME/sessions" ] \
  && ok "dry-run validates payload and creates no files" \
  || bad "dry-run wrote files or failed"

echo "== clean render, escaping, and indexes"
T3CODE_THREAD_ID="thread-99887766" CLAUDE_CODE_SESSION_ID="sess-11223344" \
  "$BIN" session_digest render --input "$TMP/valid.json" --date 2026-12-25 \
  --settled-at "2026-12-25T12:00:00Z" --project "rnd" --model "haiku" --json >"$TMP/res.json" 2>"$TMP/out"
rc=$?
[ "$rc" -eq 0 ] && ok "render exits 0 and emits JSON metadata" || bad "render failed (exit $rc)"

CARD="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["card_html_path"])' "$TMP/res.json")"
MD="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["md_path"])' "$TMP/res.json")"
HTML="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["html_path"])' "$TMP/res.json")"

[ -f "$CARD" ] && [ -f "$MD" ] && [ -f "$HTML" ] \
  && [ -f "$HUNDREDX_HOME/sessions/INDEX.md" ] && [ -f "$HUNDREDX_HOME/sessions/index.html" ] \
  && ok "writes card.html, standalone html, md, INDEX.md, and index.html under HUNDREDX_HOME" \
  || bad "expected output files missing"

! grep -q "<script>" "$CARD" && grep -q "&lt;script&gt;" "$CARD" && grep -q "&lt;Digest&gt;" "$CARD" \
  && ok "escapes <script> and angle brackets in HTML and SVG nodes" \
  || bad "raw <script> survived in rendered HTML"

! grep -q "body { background:" "$CARD" && grep -q "body { background:" "$HTML" \
  && ok "card.html leaves html/body background unset while standalone html themes body" \
  || bad "card.html violated T3 html_render outer-background rule"

grep -q "mindmap" "$MD" && grep -q "thread-99887766" "$MD" \
  && ok "markdown includes mermaid mindmap and thread metadata" \
  || bad "markdown missing mindmap or thread id"

echo "== seen deduplication and list"
"$BIN" session_digest seen --key "thread:thread-99887766" >"$TMP/out" 2>&1 \
  && "$BIN" session_digest seen --key "thread:thread-99887766:2026-12-25T12:00:00Z" >"$TMP/out" 2>&1 \
  && "$BIN" session_digest seen --key "session:sess-11223344" >"$TMP/out" 2>&1 \
  && ok "seen exits 0 for recorded thread, thread+settledAt, and session keys" \
  || bad "seen missed a recorded key"

if "$BIN" session_digest seen --key "thread:never-seen" >"$TMP/out" 2>&1; then
  bad "unseen key returned exit 0"
else
  [ $? -eq 1 ] && ok "unseen key returns exit 1" || bad "unseen key returned wrong exit code"
fi

"$BIN" session_digest seen --key "thread:manual-mark" --mark >"$TMP/out" 2>&1 \
  && "$BIN" session_digest seen --key "thread:manual-mark" >"$TMP/out" 2>&1 \
  && ok "seen --mark records key for watcher deduplication" \
  || bad "seen --mark failed"

count="$("$BIN" session_digest list --json | python3 -c 'import json,sys; d=json.load(sys.stdin); print(len(d))')"
[ "$count" = "1" ] && ok "list --json returns recorded digest" || bad "list --json count=$count (want 1)"

echo "== detection: invalid payloads are rejected (exit 2)"
reject() {
  local label="$1" payload="$2"
  shift 2
  printf '%s' "$payload" | "$BIN" session_digest render "$@" >"$TMP/out" 2>&1
  local code=$?
  [ "$code" -eq 2 ] && ok "rejects $label (exit 2)" || bad "$label exited $code (want 2)"
}

reject "malformed JSON" "{not-json"
reject "missing issue" '{"title":"T","issue":"   ","done":["a"],"expect":["b"],"mindmap":{"root":"R","branches":[{"label":"A","items":["1"]},{"label":"B","items":["2"]}]}}'
reject "empty done list" '{"title":"T","issue":"Real issue","done":[],"expect":["b"],"mindmap":{"root":"R","branches":[{"label":"A","items":["1"]},{"label":"B","items":["2"]}]}}'
reject "only 1 mindmap branch" '{"title":"T","issue":"Real issue","done":["a"],"expect":["b"],"mindmap":{"root":"R","branches":[{"label":"A","items":["1"]}]}}'
reject "5 mindmap branches (>4 cap)" '{"title":"T","issue":"Real issue","done":["a"],"expect":["b"],"mindmap":{"root":"R","branches":[{"label":"A","items":["1"]},{"label":"B","items":["1"]},{"label":"C","items":["1"]},{"label":"D","items":["1"]},{"label":"E","items":["1"]}]}}'
reject "5 items in a branch (>4 cap)" '{"title":"T","issue":"Real issue","done":["a"],"expect":["b"],"mindmap":{"root":"R","branches":[{"label":"A","items":["1","2","3","4","5"]},{"label":"B","items":["1"]}]}}'
reject "invalid --date path traversal" "$(cat "$TMP/valid.json")" --date "../2026-12-25"

echo
echo "session-digest: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]
