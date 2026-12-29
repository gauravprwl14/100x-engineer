#!/usr/bin/env bash
# Regression suite for scripts/ux_pattern.py & scripts/data/ux_patterns.json:
# asserts schema validation, clean lookup/resolution across agentic & traditional
# archetypes + cardinality modules, DESIGN.md taste parsing, project overrides,
# and rejection of invalid inputs.
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
U="$ROOT/scripts/ux_pattern.py"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
OUT="$TMP/out"; ERR="$TMP/err"
PASS=0; FAIL=0
ok()   { PASS=$((PASS+1)); printf '  ok   %-62s\n' "$1"; }
bad()  { FAIL=$((FAIL+1)); printf '  FAIL %-62s\n' "$1"; [ -s "$OUT" ] && sed 's/^/       /' "$OUT" | head -6; [ -s "$ERR" ] && sed 's/^/       /' "$ERR" | head -6; }
rc_is(){ [ "$2" -eq "$1" ] && ok "$3" || bad "$3 (exit exp=$1 got=$2)"; }
has()  { grep -qF -- "$2" "$1" && ok "reports: $2" || bad "does NOT report: $2"; }
no()   { grep -qF -- "$2" "$1" && bad "false positive: $2" || ok "absent: $2"; }

# ---------- 1. Shipped registry is valid ----------
python3 "$U" lint >"$OUT" 2>"$ERR"
rc_is 0 $? "lint: shipped ux_patterns.json is valid"
has "$OUT" "10 archetypes, 8 modules, v2"

# ---------- 2. Malformed registries are rejected ----------
mutate() {
  python3 - "$ROOT/scripts/data/ux_patterns.json" "$TMP/bad.json" "$1" <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
exec(sys.argv[3])
json.dump(d, open(sys.argv[2], "w"))
PY
  python3 "$U" --file "$TMP/bad.json" lint >"$OUT" 2>"$ERR"
}
mutate 'd["schema"] = 9'
rc_is 1 $? "lint rejects wrong schema"
has "$ERR" "schema must be 1"

mutate 'd["archetypes"][0]["world"] = "alien"'
rc_is 1 $? "lint rejects unknown world"
has "$ERR" "world must be one of"

mutate 'd["archetypes"][0]["default_modules"] = ["no-such-mod"]'
rc_is 1 $? "lint rejects unknown default_module"
has "$ERR" "unknown default_module"

mutate 'd["modules"][0]["references"] = [{"name": "Bad", "url": "not-a-url"}]'
rc_is 1 $? "lint rejects non-http reference URL"
has "$ERR" "invalid reference"

mutate 'd["modules"].append(dict(d["modules"][0]))'
rc_is 1 $? "lint rejects duplicate module id"
has "$ERR" "duplicate id"

mutate 'd["archetypes"][0]["visual_refs"] = [{"label": "Bad", "source": "Test", "url": "ftp://nope", "look_for": "x"}]'
rc_is 1 $? "lint rejects invalid visual_refs url"
has "$ERR" "invalid visual_ref url"

mutate 'd["modules"][0]["visual_refs"] = [{"label": "Missing", "source": "", "url": "https://example.com", "look_for": "x"}]'
rc_is 1 $? "lint rejects visual_refs missing source"
has "$ERR" "visual_ref missing source"

mutate 'd["archetypes"][0]["decision_rules"] = ["not-a-dict", "still-not"]'
rc_is 1 $? "lint rejects non-dict archetype decision_rules without crashing"
has "$ERR" "decision_rule needs condition and rule"

mutate 'd["archetypes"][0]["decision_rules"][0] = {"condition": "   ", "rule": "   "}'
rc_is 1 $? "lint rejects whitespace-only archetype decision_rules"
has "$ERR" "decision_rule needs condition and rule"

mutate 'd["modules"][0]["decision_rules"][0] = "plain string"'
rc_is 1 $? "lint rejects non-dict module decision_rules without crashing"
has "$ERR" "decision_rule needs condition and rule"

mutate 'd["archetypes"][0]["decision_rules"] = [{"bad": 1}, {"bad": 2}]'
rc_is 1 $? "lint rejects malformed archetype decision_rules"
has "$ERR" "decision_rule needs condition and rule"

# ---------- 3. list & show ----------
python3 "$U" list --world agentic >"$OUT" 2>"$ERR"
rc_is 0 $? "list --world agentic succeeds"
has "$OUT" "agentic-chat-artifact"
has "$OUT" "agentic-workspace-ide"
no "$OUT" "catalog-commerce-browse"

python3 "$U" show --app catalog-commerce-browse --modules filters-and-tags >"$OUT" 2>"$ERR"
rc_is 0 $? "show returns targeted archetype + module"
has "$OUT" "Myntra"
has "$OUT" "16-500+ options"
no "$OUT" "## App Archetype: \`agentic-chat-artifact\`"

python3 "$U" show --app nope >"$OUT" 2>"$ERR"
rc_is 2 $? "show rejects unknown archetype with exit 2"
has "$ERR" "unknown archetype"

python3 "$U" show --modules nope >"$OUT" 2>"$ERR"
rc_is 2 $? "show rejects unknown module with exit 2"
has "$ERR" "unknown module"

# ---------- 4. resolve (token-efficient routing) ----------
python3 "$U" resolve "Redesign Idea Library filters with 50 tags like Myntra" >"$OUT" 2>"$ERR"
rc_is 0 $? "resolve: Myntra high-cardinality filter query"
has "$OUT" "catalog-commerce-browse"
has "$OUT" "filters-and-tags"
[ "$(wc -c < "$OUT")" -lt 6000 ] && ok "resolve stays compact (<6000 chars)" || bad "resolve output bloated"

python3 "$U" resolve "Build a multi-agent Showrunner workspace like T3 and Cursor" >"$OUT" 2>"$ERR"
rc_is 0 $? "resolve: agentic workspace query"
has "$OUT" "agentic-workspace-ide"
has "$OUT" "agentic-control-hitl"
[ "$(wc -c < "$OUT")" -lt 6000 ] && ok "resolve agentic stays compact (<6000 chars)" || bad "resolve agentic bloated"

# New v2 archetypes & modules
python3 "$U" resolve "Design a React Native consumer feed with bottom sheets and pull to refresh" >"$OUT" 2>"$ERR"
rc_is 0 $? "resolve: mobile consumer feed query"
has "$OUT" "mobile-consumer-feed"
has "$OUT" "lists-feeds-and-media"
[ "$(wc -c < "$OUT")" -lt 6000 ] && ok "resolve mobile feed stays compact (<6000 chars)" || bad "resolve mobile feed bloated"

python3 "$U" resolve "Build a Chrome extension side panel and Shadow DOM overlay" >"$OUT" 2>"$ERR"
rc_is 0 $? "resolve: browser extension overlay query"
has "$OUT" "browser-extension-overlay"
has "$OUT" "chrome.sidePanel"
[ "$(wc -c < "$OUT")" -lt 6000 ] && ok "resolve extension stays compact (<6000 chars)" || bad "resolve extension bloated"

python3 "$U" resolve "Build an admin CRM data table with bulk actions and select all" >"$OUT" 2>"$ERR"
rc_is 0 $? "resolve: data table & bulk actions query"
has "$OUT" "dense-workspace-tracker"
has "$OUT" "tables-and-bulk-actions"
[ "$(wc -c < "$OUT")" -lt 6000 ] && ok "resolve table stays compact (<6000 chars)" || bad "resolve table bloated"

python3 "$U" resolve "Add onboarding and zero-result empty states for a blank workspace" >"$OUT" 2>"$ERR"
rc_is 0 $? "resolve: onboarding & empty states query"
has "$OUT" "onboarding-and-empty-states"
has "$OUT" "Zero-match filter"
[ "$(wc -c < "$OUT")" -lt 6000 ] && ok "resolve empty states stays compact (<6000 chars)" || bad "resolve empty states bloated"

# Standalone web queries must not misroute to browser-extension-overlay
for web_q in \
  "Add a file extension filter to the upload modal" \
  "Build a photo lightbox overlay for the image viewer" \
  "Create a Notion-style side panel for task details"; do
  python3 "$U" resolve "$web_q" >"$OUT" 2>"$ERR"
  no "$OUT" "App Archetype: \`browser-extension-overlay\`"
done

# ---------- 4b. Layer 2 --visuals is strictly opt-in ----------
python3 "$U" resolve "Redesign Idea Library filters with 50 tags like Myntra" >"$OUT" 2>"$ERR"
no "$OUT" "Visual References (Layer 2"
has "$OUT" "--visuals"
python3 "$U" resolve "Redesign Idea Library filters with 50 tags like Myntra" --json >"$OUT" 2>"$ERR"
python3 - "$OUT" <<'PY' && ok "default resolve --json omits visual_refs" || bad "default resolve --json leaked visual_refs"
import json, sys
d = json.load(open(sys.argv[1]))
assert "visual_refs" not in (d["archetype"] or {}), d["archetype"]
assert all("visual_refs" not in m for m in d["modules"]), d["modules"]
PY

python3 "$U" resolve "Redesign Idea Library filters with 50 tags like Myntra" --visuals >"$OUT" 2>"$ERR"
rc_is 0 $? "resolve --visuals includes Layer 2 visual pointers"
has "$OUT" "Visual References (Layer 2"
has "$OUT" "Mobbin"

# Deduplication by URL across archetype + modules
python3 "$U" resolve "Build an admin CRM data table with bulk actions and select all" --visuals >"$OUT" 2>"$ERR"
python3 - "$OUT" <<'PY' && ok "--visuals deduplicates identical URLs across archetype/module" || bad "--visuals repeated duplicate URLs"
import re, sys
text = open(sys.argv[1]).read()
sec = text.split("## Visual References (Layer 2", 1)[1]
urls = re.findall(r"https?://[^\s)]+", sec)
assert len(urls) == len(set(urls)), urls
PY

python3 "$U" show --app agentic-chat-artifact --modules agentic-control-hitl --json >"$OUT" 2>"$ERR"
rc_is 0 $? "default show --json succeeds"
python3 - "$OUT" <<'PY' && ok "default show --json omits visual_refs" || bad "default show --json leaked visual_refs"
import json, sys
d = json.load(open(sys.argv[1]))
assert "visual_refs" not in (d["archetype"] or {}), d["archetype"]
assert all("visual_refs" not in m for m in d["modules"]), d["modules"]
PY

python3 "$U" show --app agentic-chat-artifact --modules agentic-control-hitl --visuals --json >"$OUT" 2>"$ERR"
rc_is 0 $? "show --visuals --json succeeds"
python3 - "$OUT" <<'PY' && ok "show --visuals --json includes visual_refs" || bad "show --visuals --json missing visual_refs"
import json, sys
d = json.load(open(sys.argv[1]))
assert d["archetype"].get("visual_refs"), d["archetype"]
assert any(m.get("visual_refs") for m in d["modules"]), d["modules"]
PY

python3 "$U" resolve --taste "Redesign Idea Library filters with 50 tags like Myntra" >"$OUT" 2>"$ERR"
rc_is 0 $? "resolve: --taste before positional query does not swallow query"
has "$OUT" "catalog-commerce-browse"

# ---------- 5. DESIGN.md taste parsing (bullet and table formats) ----------
cat > "$TMP/DESIGN.md" <<'MD'
# Design Taste Log
| ID | Rule |
|---|---|
| T1 | Ship redesigns as a switchable preview beside current UI |
| T2 | Never blur sibling cards on hover |

- **T3 — Copy truth:** Labels must match backend behaviour
MD
python3 "$U" taste "$TMP/DESIGN.md" --json >"$OUT" 2>"$ERR"
rc_is 0 $? "taste parses table and bullet T<n> rules"
python3 - "$OUT" <<'PY' && ok "taste JSON carries T1, T2, T3 in order" || bad "taste JSON mismatch"
import json, sys
d = json.load(open(sys.argv[1]))
assert [r["id"] for r in d["rules"]] == ["T1", "T2", "T3"], d
PY

# Canonical design_taste 4-column ## Taste log must not be shadowed by earlier tables or fences
cat > "$TMP/CANON_DESIGN.md" <<'MD'
# Design system
## Typography Scale
| Token | Size | Role |
|---|---|---|
| T1 | 48px / 1.1 | Hero display |

```css
T2: 2rem;
```

## Taste log
| id | rule | why | source |
|---|---|---|---|
| T1 | Never blur sibling cards on hover | Flickers while scanning 200 items | user, 2026-12-29 |
| T2 | Keep search sticky | Scrolls off screen | user, 2026-12-29 |
MD
python3 "$U" taste "$TMP/CANON_DESIGN.md" --json >"$OUT" 2>"$ERR"
rc_is 0 $? "taste delegates to canonical design_taste ## Taste log without shadowing"
python3 - "$OUT" <<'PY' && ok "canonical Taste log keeps exact rule column without typography shadowing" || bad "canonical Taste log shadowed or merged"
import json, sys
d = json.load(open(sys.argv[1]))
assert d["rules"] == [
    {"id": "T1", "rule": "Never blur sibling cards on hover"},
    {"id": "T2", "rule": "Keep search sticky"},
], d
PY

# Fallback bullet/2-col ## Taste log must also stay scoped to ## Taste log and ignore earlier tables/fences
cat > "$TMP/FALLBACK_DESIGN.md" <<'MD'
# Design system
## Typography Scale
| T1 | 48px | Display |

## Taste log
```css
T2: 2rem;
```
- **T1:** Use 1px hairlines instead of nested cards
| T2 | Keep destructive actions separated |
MD
python3 "$U" taste "$TMP/FALLBACK_DESIGN.md" --json >"$OUT" 2>"$ERR"
rc_is 0 $? "fallback ## Taste log ignores earlier typography table and code fence"
python3 - "$OUT" <<'PY' && ok "fallback ## Taste log extracts exact T1/T2 rules" || bad "fallback ## Taste log mismatch"
import json, sys
d = json.load(open(sys.argv[1]))
assert d["rules"] == [
    {"id": "T1", "rule": "Use 1px hairlines instead of nested cards"},
    {"id": "T2", "rule": "Keep destructive actions separated"},
], d
PY

python3 "$U" resolve --design "$TMP/CANON_DESIGN.md" "Redesign filters with 50 tags" >"$OUT" 2>"$ERR"
rc_is 0 $? "resolve --design loads explicit DESIGN.md taste rules"
has "$OUT" "Never blur sibling cards on hover"

python3 "$U" resolve --design "$TMP/CANON_DESIGN.md" --no-taste "Redesign filters with 50 tags" >"$OUT" 2>"$ERR"
rc_is 0 $? "resolve --no-taste suppresses taste rules"
no "$OUT" "Never blur sibling cards on hover"

# ---------- 6. Project-local override in <records root>/ux_patterns.json ----------
PROJ="$TMP/proj"; mkdir -p "$PROJ/docs/engineering"
git -C "$PROJ" init -q && git -C "$PROJ" commit -q --allow-empty -m init
cat > "$PROJ/docs/engineering/ux_patterns.json" <<'JSON'
{
  "archetypes": [{
    "id": "custom-pos",
    "world": "traditional",
    "name": "Point of Sale",
    "summary": "Fast touch register",
    "triggers": ["pos", "register"],
    "when_to_use": "In-store checkout",
    "avoid_when": "Long web forms",
    "attention_rule": "Big touch keys only",
    "journey": ["Scan", "Charge"],
    "default_modules": ["async-and-destructive"],
    "decision_rules": [{"condition": "Tap", "rule": ">=56px targets"}, {"condition": "Fail", "rule": "Offline queue"}],
    "anti_patterns": ["Tiny hover menus"],
    "references": [{"name": "Open UI", "url": "https://open-ui.org/", "why": "Control ergonomics"}],
    "visual_refs": [{"label": "POS", "url": "https://example.com/pos"}, "not-a-dict"]
  }]
}
JSON
(cd "$PROJ" && python3 "$U" resolve "Build a fast POS register screen") >"$OUT" 2>"$ERR"
rc_is 0 $? "project override archetype resolves inside consumer repo"
has "$OUT" "custom-pos"
(cd "$PROJ" && python3 "$U" show --app custom-pos --visuals) >"$OUT" 2>"$ERR"
rc_is 0 $? "unlinted malformed visual_refs in project override does not crash --visuals"
has "$OUT" "https://example.com/pos"

echo
echo "ux-pattern: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]
