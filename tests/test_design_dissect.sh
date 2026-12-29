#!/usr/bin/env bash
# Regression suite for scripts/design_dissect.py: verifies clean scaffolding, browser probe
# output, clean validation on a realistic 0toai.app-style dissection, deterministic report
# rendering, collection indexing, and rejection of every invalid/fabricated/vague input.
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BIN="$ROOT/bin/100x"
TMP="$(cd "$(mktemp -d)" && pwd -P)"
trap 'rm -rf "$TMP"' EXIT
PASS=0; FAIL=0
ok()  { PASS=$((PASS+1)); printf '  ok   %-72s\n' "$1"; }
bad() { FAIL=$((FAIL+1)); printf '  FAIL %-72s\n' "$1"; [ -s "$TMP/out" ] && sed 's/^/       /' "$TMP/out" | head -8; }

DD() { "$BIN" design_dissect "$@"; }

rejects() {
  local label="$1" rc_want="$2" frag="$3"; shift 3
  "$@" >"$TMP/out" 2>&1; local rc=$?
  if [ "$rc" -eq "$rc_want" ] && grep -qF -- "$frag" "$TMP/out"; then
    ok "$label"
  else
    bad "$label (rc=$rc, want $rc_want, frag='$frag')"
  fi
}

REPO="$TMP/work"
mkdir -p "$REPO" && cd "$REPO" && git init -q . && git config user.email t@t && git config user.name t
: >README.md && git add README.md && git commit -qm init

echo "== new & safety guards"
DD new 0toai-app --url https://0toai.app >"$TMP/out" 2>&1
if [ $? -eq 0 ] && [ -f "$REPO/docs/engineering/design-dissections/0toai-app/dissection.json" ]; then
  ok "new scaffolds dissection.json under records_root/design-dissections/<slug>"
else
  bad "new failed to scaffold dissection.json"
fi

rejects "new refuses duplicate slug (exit 2)" 2 "already exists" \
  DD new 0toai-app --url https://0toai.app

rejects "new refuses path traversal slug (exit 2)" 2 "refusing name" \
  DD new ../escape --url https://example.com

ln -s "$TMP" "$REPO/escape-link"
rejects "new refuses symlink --out (exit 2)" 2 "refusing symlink" \
  DD new safe-slug --out "$REPO/escape-link"

echo "== probe"
DD probe >"$TMP/probe.js" 2>"$TMP/out"
if [ $? -eq 0 ] && grep -q "prefers-reduced-motion" "$TMP/probe.js" && grep -q "cubic-bezier" "$TMP/probe.js" && grep -q "focus-visible" "$TMP/probe.js"; then
  ok "probe prints JS telemetry snippet with reduced-motion, cubic-bezier, focus-visible"
else
  bad "probe output missing expected telemetry hooks"
fi

echo "== clean 0toai.app-style fixture"
D="$REPO/docs/engineering/design-dissections/0toai-app"
cat >"$TMP/mk_valid.py" <<'PY'
import json, pathlib, sys
out = pathlib.Path(sys.argv[1])
doc = {
    "schema": 1,
    "slug": "0toai-app",
    "target": {
        "name": "0toAI",
        "url": "https://0toai.app",
        "mode": "live",
        "surface": "landing",
        "screenshots": ["desktop-1440.png", "mobile-390.png"],
        "viewports": ["1440x900", "390x844"],
        "telemetry": {
            "sections": 7,
            "css_custom_properties": 42,
            "oklch_calls": 18,
            "color_mix_calls": 11,
            "loaded_fonts": ["Instrument Serif", "Satoshi", "JetBrains Mono"],
            "keyframes_count": 6,
            "cubic_beziers": ["cubic-bezier(0.22, 1, 0.36, 1)", "cubic-bezier(0.16, 1, 0.3, 1)"],
            "prefers_reduced_motion_rules": 0,
            "focus_visible_rules": 1,
            "landmark_total": 3,
            "unnamed_buttons": 2,
            "canvas_count": 1,
            "svg_count": 14,
            "img_count": 5,
            "mobile_overflow_px": 0,
            "transfer_kb": 612.4
        }
    },
    "slop_verdict": {
        "verdict": "not-slop",
        "summary": "Warm editorial ink-on-paper system with custom shader canvas and zero generic SaaS card walls.",
        "slop_rules_triggered": ["slop-motion-bounce-pulse"],
        "slop_rules_clean": [
            "slop-ai-gradient-palette",
            "slop-noun-in-a-box-grid",
            "slop-banned-copy-cliches",
            "slop-fake-metrics-cast",
            "dom-mobile-overflow-390"
        ],
        "evidence": [
            "Probe measured 18 oklch() calls and 11 color-mix() calls with warm tinted neutral ground.",
            "Zero purple/indigo gradients and zero 3-column icon-on-top feature grids at 1440x900."
        ]
    },
    "craft_signals": [
        {
            "id": "CS-1",
            "category": "color-engine",
            "signal": "Tokenized oklch() + color-mix() tonal surface ladder",
            "why_not_slop": "Avoids raw #000/#fff and slate+indigo defaults while keeping surface contrast consistent.",
            "grade": "verified",
            "evidence": "probe: 42 CSS custom properties, 18 oklch() calls, 11 color-mix() calls"
        },
        {
            "id": "CS-2",
            "category": "typography",
            "signal": "Editorial serif display paired with restrained humanist sans and monospace index tags",
            "why_not_slop": "Breaks Inter-only monoculture with 4.2x H1-to-body contrast ratio.",
            "grade": "verified",
            "evidence": "probe: h1 68px vs body 16px (4.25x ratio), 3 loaded font families"
        }
    ],
    "motion_map": [
        {
            "id": "MM-1",
            "name": "Hero line-mask reveal",
            "trigger": "load",
            "easing": "cubic-bezier(0.22, 1, 0.36, 1)",
            "duration_ms": 480,
            "properties": ["transform", "opacity"],
            "reduced_motion_handled": False,
            "grade": "verified",
            "evidence": "probe: @keyframes heroReveal with cubic-bezier(0.22, 1, 0.36, 1); prefers_reduced_motion_rules=0"
        }
    ],
    "engineering_floor": [
        {
            "check": "prefers-reduced-motion",
            "skill": "accessibility",
            "status": "fail",
            "evidence": "probe reported prefers_reduced_motion_rules=0 despite 6 @keyframes rules"
        },
        {
            "check": "unnamed-buttons",
            "skill": "accessibility",
            "status": "fail",
            "evidence": "probe found 2 icon-only buttons lacking aria-label or text content"
        },
        {
            "check": "mobile-overflow-390",
            "skill": "ui-baseline",
            "status": "pass",
            "evidence": "probe at 390x844 measured mobile_overflow_px=0"
        }
    ],
    "capability_matrix": [
        {
            "id": "CAP-1",
            "pattern": "OKLCH + color-mix() warm editorial surface ladder",
            "can_build": "yes",
            "skill_refs": ["design-craft", "ui-baseline"],
            "slop_rule_refs": ["slop-pure-absolute-stock-swatch"],
            "blocked_by_rules": [],
            "notes": "Fully covered by design-craft OKLCH theme catalog and token rules."
        },
        {
            "id": "CAP-2",
            "pattern": "Choreographed 480ms editorial line-mask hero reveal",
            "can_build": "partial",
            "skill_refs": ["design-craft", "accessibility"],
            "slop_rule_refs": ["slop-motion-bounce-pulse"],
            "blocked_by_rules": ["design-craft#rule-6"],
            "notes": "Product UI motion rule caps transitions at 300ms; landing-page editorial reveal lane is undocumented."
        },
        {
            "id": "CAP-3",
            "pattern": "Scroll-synchronized interactive curriculum rail with live shader backdrop",
            "can_build": "no",
            "skill_refs": ["design-craft", "web-vitals"],
            "slop_rule_refs": ["dom-accent-sprawl-fold"],
            "blocked_by_rules": [],
            "notes": "No reference blueprint for progressive WebGL fallback + LCP budget guard on landing surfaces."
        }
    ],
    "skill_gaps": [
        {
            "id": "GAP-1",
            "capability_id": "CAP-2",
            "severity": "medium",
            "kind": "blocked-rule",
            "target_file": "skills/design-craft/references/motion.md",
            "blocked_by": ["design-craft#rule-6"],
            "missing_pattern": "Editorial hero reveal lane (350-550ms) distinct from <300ms product UI transitions",
            "change": "Add a landing-surface editorial choreography lane (350-550ms, compositor-only, mandatory prefers-reduced-motion collapse) to skills/design-craft/references/motion.md."
        },
        {
            "id": "GAP-2",
            "capability_id": "CAP-3",
            "severity": "high",
            "kind": "missing-pattern",
            "target_file": "skills/design-craft/references/landing.md",
            "blocked_by": [],
            "missing_pattern": "Progressive WebGL/canvas backdrop pattern with static poster LCP guard",
            "change": "Document a progressive canvas backdrop blueprint (static CSS/poster first paint, lazy canvas hydration after LCP, reduced-motion pause) in skills/design-craft/references/landing.md."
        }
    ],
    "template_candidates": [
        {
            "id": "TPL-1",
            "name": "Editorial curriculum scroll-rail landing",
            "mechanic": "Two-column sticky chapter index paired with long-form visual modules and tokenized color-mix() dividers.",
            "target_surface": "landing",
            "originality_guard": {
                "borrowed_system": "Sticky chapter-index navigation rail synchronized to vertical editorial sections",
                "rejected_clone_elements": [
                    "0toAI brand palette and logo mark",
                    "course curriculum copy and headline cadence",
                    "custom shader texture and illustrations"
                ],
                "signature_move": "Replace passive chapter numbers with live interactive completion telemetry and keyboard j/k section jump."
            }
        }
    ]
}
out.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
PY

python3 "$TMP/mk_valid.py" "$D/dissection.json"
DD check "$D" >"$TMP/out" 2>&1 && ok "clean 0toai.app-style fixture passes check" || bad "clean fixture failed check"

echo "== rejection tests"
mutate() {
  python3 - "$D/dissection.json" "$TMP/mut.json" "$1" <<'PY'
import json, pathlib, sys
d = json.loads(pathlib.Path(sys.argv[1]).read_text())
exec(sys.argv[3])
pathlib.Path(sys.argv[2]).write_text(json.dumps(d, indent=2) + "\n")
PY
}

mutate 'd["capability_matrix"][0]["skill_refs"] = ["not-a-real-skill"]'
rejects "check rejects unknown skill name" 1 "unknown skill name 'not-a-real-skill'" \
  DD check "$TMP/mut.json"

mutate 'd["capability_matrix"][0]["slop_rule_refs"] = ["slop-invented-rule"]'
rejects "check rejects unknown slop_check rule ID" 1 "unknown slop_check rule ID 'slop-invented-rule'" \
  DD check "$TMP/mut.json"

mutate 'd["skill_gaps"] = [g for g in d["skill_gaps"] if g["capability_id"] != "CAP-3"]'
rejects "check rejects can_build='no' without matching skill_gaps entry" 1 "has can_build='no' but no matching skill_gaps entry" \
  DD check "$TMP/mut.json"

mutate 'd["skill_gaps"][0]["change"] = "Consider improving motion rules across the plugin."'
rejects "check rejects vague skill_gaps advice ('consider improving')" 1 "vague advice rejected" \
  DD check "$TMP/mut.json"

mutate 'd["skill_gaps"][0]["target_file"] = "docs/random-note.md"'
rejects "check rejects skill_gaps target_file outside skills/scripts/tests" 1 "must start with one of" \
  DD check "$TMP/mut.json"

mutate 'del d["template_candidates"][0]["originality_guard"]'
rejects "check rejects template candidate missing originality_guard" 1 "originality_guard" \
  DD check "$TMP/mut.json"

mutate 'd["slop_verdict"]["verdict"] = "pretty-good"'
rejects "check rejects invalid slop_verdict.verdict" 1 "must be one of not-slop, mixed, ai-slop" \
  DD check "$TMP/mut.json"

mutate 'd["target"]["mode"] = "screenshot"; d["target"]["url"] = ""'
rejects "check rejects screenshot-only dissection grading runtime checks as non-inferred" 1 "must be graded 'inferred' in screenshot-only mode" \
  DD check "$TMP/mut.json"

echo "== report determinism & contents"
DD report "$D" >"$TMP/out" 2>&1 && [ -f "$D/report.md" ] && ok "report renders report.md on valid dossier" || bad "report failed"
cp "$D/report.md" "$TMP/report1.md"
DD report "$D" >"$TMP/out" 2>&1
cmp -s "$TMP/report1.md" "$D/report.md" && ok "report.md is byte-identical on re-run" || bad "report.md drifted on re-run"

if grep -q "^## Contents$" "$D/report.md" \
   && grep -q "^## Why it is or isn't AI slop$" "$D/report.md" \
   && grep -q "^## Skill capability matrix$" "$D/report.md" \
   && grep -q "^## Ranked skill and rule upgrade backlog$" "$D/report.md" \
   && grep -q "^## Reusable template candidates$" "$D/report.md"; then
  ok "report.md includes Contents table and all required sections"
else
  bad "report.md missing expected sections"
fi

echo "== index generation"
DD index >"$TMP/out" 2>&1
IDX="$REPO/docs/engineering/design-dissections/INDEX.md"
if [ $? -eq 0 ] && [ -f "$IDX" ] && grep -q "0toai-app" "$IDX" && grep -q "not-slop" "$IDX" && grep -q "1 yes / 1 partial / 1 no" "$IDX"; then
  ok "index generates INDEX.md listing slug, verdict, and capability summary"
else
  bad "index failed or missing expected row"
fi

echo ""
echo "test_design_dissect: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]
