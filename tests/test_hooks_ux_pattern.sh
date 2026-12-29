#!/usr/bin/env bash
# Regression suite for hooks/ux_pattern_hook.py (UserPromptSubmit).
# Asserts detection on real UI/UX/agentic build prompts AND silence (no false
# positives) on approvals, git/PR commands, backend fixes, slash commands, and
# HUNDREDX_UX_PATTERN=off.
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
H="$ROOT/hooks/ux_pattern_hook.py"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
OUT="$TMP/out"
PASS=0; FAIL=0
ok()   { PASS=$((PASS+1)); printf '  ok   %-62s\n' "$1"; }
bad()  { FAIL=$((FAIL+1)); printf '  FAIL %-62s\n' "$1"; [ -s "$OUT" ] && sed 's/^/       /' "$OUT" | head -6; }
has()  { grep -qF -- "$2" "$1" && ok "reports: $2" || bad "does NOT report: $2"; }

run_hook() {
  python3 - "$1" "$2" <<'PY' | python3 "$H" >"$OUT"
import json, sys
print(json.dumps({"prompt": sys.argv[1], "cwd": sys.argv[2]}))
PY
}

# Consumer repo with DESIGN.md taste rules
REPO="$TMP/app"; mkdir -p "$REPO"
git -C "$REPO" init -q && git -C "$REPO" commit -q --allow-empty -m init
cat > "$REPO/DESIGN.md" <<'MD'
| T1 | Ship redesigns as a switchable preview |
| T2 | Sticky search and filters |
MD

# ---------- Detections (must fire cleanly and stay compact) ----------
run_hook "Redesign Idea Library to feel calmer and add tag filtering for 200 items" "$REPO"
[ -s "$OUT" ] && ok "fires on UI redesign + filter prompt" || bad "missed UI redesign prompt"
has "$OUT" "100x ux_pattern show"
has "$OUT" "--taste"
has "$OUT" "DESIGN.md has 2 taste rules (T1..T2)"
has "$OUT" "switchable preview"
[ "$(wc -c < "$OUT")" -lt 480 ] && ok "hook JSON stays compact (<480 chars)" || bad "hook output too long"

run_hook "Build a multi-agent Showrunner orchestrator in the workspace" "$REPO"
[ -s "$OUT" ] && ok "fires on agentic workspace build prompt" || bad "missed agentic build prompt"
has "$OUT" "agentic-workspace-ide"

run_hook "Build a Chrome extension side panel and data table with bulk actions" "$REPO"
[ -s "$OUT" ] && ok "fires on extension + data table prompt" || bad "missed extension/table prompt"
has "$OUT" "browser-extension-overlay"

# Plural UI phrases & mobile/extension parity
for fire_p in \
  "Build admin data tables for customer invoices" \
  "Add browser side panels to our tools" \
  "Build a mobile bottom nav with pull to refresh" \
  "Add a Shadow DOM content script widget" \
  "Add tag filters to the sidebar"; do
  run_hook "$fire_p" "$REPO"
  [ -s "$OUT" ] && ok "fires on UI prompt: ${fire_p:0:45}" || bad "missed UI prompt: ${fire_p:0:45}"
done

run_hook "Yes, go ahead and redesign the dashboard with tag filters" "$REPO"
[ -s "$OUT" ] && ok "fires on approval + explicit redesign clause" || bad "missed approval+redesign prompt"
has "$OUT" "switchable preview"

# Fenced code block must NOT hijack archetype or trigger redesign warning
run_hook $'Add a submit button to the checkout form\n```\n// redesign chat agentic workspace dashboard claude assistant copilot artifact canvas\n```' "$REPO"
[ -s "$OUT" ] && ok "fires on clean text outside code fence" || bad "missed fenced prompt"
has "$OUT" "guided-transactional-flow"
grep -qF "switchable preview" "$OUT" && bad "fenced code leaked into REDESIGN_RX" || ok "fenced code ignored by resolve_query and REDESIGN_RX"

# ---------- No false positives (must stay completely silent) ----------
for quiet in \
  "yes go ahead with your recommendation" \
  "push it and open a PR, review the PR using 100x pr-review" \
  "what is the status?" \
  "yt-dlp is failing with HTTP 403, fix the retry timeout in transcript.py" \
  "add a users table migration in postgres and change the file extension to .sql" \
  "create a kustomize overlay for production cluster deployment" \
  "update the docker overlay network for backend microservices" \
  "add a nix overlay to pin python 3.11 in flake.nix" \
  "Add a mock for the Stripe client in tests/test_billing.py" \
  "Update the HTTP header parser to reject CRLF injection" \
  "Refactor the logging library to filter out PII fields" \
  "Update the workspace Cargo.toml to bump serde" \
  "Add tags to the Terraform AWS resources" \
  "/100x:ui-guardrail redesign the page" \
  "ok"; do
  run_hook "$quiet" "$REPO"
  [ ! -s "$OUT" ] && ok "silent on non-UI prompt: ${quiet:0:45}" || bad "false positive on: ${quiet:0:45}"
done

# ---------- Kill switch & fail-open ----------
HUNDREDX_UX_PATTERN=off run_hook "Redesign the dashboard filters" "$REPO"
[ ! -s "$OUT" ] && ok "HUNDREDX_UX_PATTERN=off silences hook" || bad "kill switch failed"

printf '{broken json' | python3 "$H" >"$OUT"
rc=$?
[ "$rc" -eq 0 ] && [ ! -s "$OUT" ] && ok "malformed stdin fails open with exit 0" || bad "did not fail open (rc=$rc)"

# Invalid .100x.json triggers SystemExit(2) inside _paths.resolve(); hook must still fail open
BADCFG="$TMP/badcfg"; mkdir -p "$BADCFG"
git -C "$BADCFG" init -q && git -C "$BADCFG" commit -q --allow-empty -m init
printf '{"root": "/etc/outside"}\n' > "$BADCFG/.100x.json"
run_hook "Redesign the dashboard with tag filters" "$BADCFG"
rc=$?
[ "$rc" -eq 0 ] && [ ! -s "$OUT" ] && ok "invalid .100x.json fails open with exit 0" || bad "invalid .100x.json did not fail open (rc=$rc)"

echo
echo "hooks-ux-pattern: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]
