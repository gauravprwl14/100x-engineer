#!/usr/bin/env bash
# Regression suite for skills/design-craft (design_theme + design_slop_check).
# Asserts detection on seeded AI-slop defects, zero false positives on clean inputs,
# workspace/symlink/loopback/HTTP security guards, git diff touched-line scoping,
# and live headless-Chrome CDP checks (including oklch() contrast).
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
PASS=0; FAIL=0

ok()  { PASS=$((PASS+1)); printf '  ok   %-66s\n' "$1"; }
bad() { FAIL=$((FAIL+1)); printf '  FAIL %-66s\n' "$1"; [ -s "$TMP/out" ] && sed 's/^/       /' "$TMP/out" | head -8; }

run_theme() { "$ROOT/bin/100x" design_theme "$@" >"$TMP/out" 2>&1; }
run_slop()  { "$ROOT/bin/100x" design_slop_check "$@" >"$TMP/out" 2>&1; }

# ---------------------------------------------------------------------------
# 1. design_theme: verify, list, deal, init, security guards, all catalog themes strict
# ---------------------------------------------------------------------------
run_theme verify && ok "design_theme verify passes WCAG & bg-chroma math on all catalog themes" \
  || bad "design_theme verify failed"

run_theme deal --surface landing --domain hospitality --json \
  && python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); assert len(d)==3 and all("landing" in t["surfaces"] for t in d)' "$TMP/out" \
  && ok "design_theme deal returns 3 landing themes" \
  || bad "design_theme deal landing failed"

run_theme deal --surface mobile-expo --domain fintech --json \
  && python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); assert len(d)==3 and any(t["id"]=="fintech-trust-mobile" for t in d)' "$TMP/out" \
  && ok "design_theme deal matches mobile-expo fintech theme" \
  || bad "design_theme deal mobile-expo failed"

# resolve: the project's DESIGN.md wins; with none, the surface default applies
mkdir -p "$TMP/nodesign/src/deep" "$TMP/hasdesign/src/deep" && printf '# DESIGN.md\n' >"$TMP/hasdesign/DESIGN.md" && git -C "$TMP/hasdesign" init -q
( cd "$TMP/nodesign/src/deep" && "$ROOT/bin/100x" design_theme resolve --surface web-app ) >"$TMP/out" 2>&1 \
  && grep -q '^source: default' "$TMP/out" && grep -q 'crisp-saas-light' "$TMP/out" \
  && ok "design_theme resolve falls back to the surface default when no DESIGN.md exists" \
  || bad "design_theme resolve default"
( cd "$TMP/nodesign" && "$ROOT/bin/100x" design_theme resolve --surface mobile-expo ) >"$TMP/out" 2>&1 \
  && grep -q 'ios-crisp-light' "$TMP/out" && ok "design_theme resolve picks a mobile default for a mobile surface" \
  || bad "design_theme resolve mobile default"
( cd "$TMP/hasdesign/src/deep" && "$ROOT/bin/100x" design_theme resolve --surface web-app ) >"$TMP/out" 2>&1 \
  && grep -q '^source: project' "$TMP/out" && ! grep -q 'crisp-saas-light' "$TMP/out" \
  && ok "design_theme resolve prefers a DESIGN.md found in a parent folder" \
  || bad "design_theme resolve project override"
# a DESIGN.md outside the project (a non-git parent, or above the git root) must not win
mkdir -p "$TMP/strayA/b" && printf '# stray\n' >"$TMP/strayA/DESIGN.md"
( cd "$TMP/strayA/b" && "$ROOT/bin/100x" design_theme resolve --surface web-app ) >"$TMP/out" 2>&1 \
  && grep -q '^source: default' "$TMP/out" && grep -q 'not inside a git repository' "$TMP/out" \
  && ok "design_theme resolve ignores a DESIGN.md in a parent folder outside git" || bad "resolve non-git parent"
mkdir -p "$TMP/strayB/repo/sub" && printf '# stray\n' >"$TMP/strayB/DESIGN.md" && git -C "$TMP/strayB/repo" init -q
( cd "$TMP/strayB/repo/sub" && "$ROOT/bin/100x" design_theme resolve --surface web-app ) >"$TMP/out" 2>&1 \
  && grep -q '^source: default' "$TMP/out" && ok "design_theme resolve ignores a DESIGN.md above the git root" || bad "resolve above git root"
( cd "$TMP/nodesign" && PATH=/nonexistent /usr/bin/python3 "$ROOT/scripts/design_theme.py" resolve --surface web-app ) >"$TMP/out" 2>&1 \
  && grep -q '^source: default' "$TMP/out" && ! grep -q Traceback "$TMP/out" \
  && ok "design_theme resolve works with git missing" || bad "resolve without git"
python3 - "$ROOT/skills/design-craft/themes/catalog.json" "$TMP/badcat.json" <<'PY'
import json, sys
c = json.load(open(sys.argv[1])); c["defaults"]["web-app"] = "ios-crisp-light"; json.dump(c, open(sys.argv[2], "w"))
PY
"$ROOT/bin/100x" design_theme --catalog "$TMP/badcat.json" verify >"$TMP/out" 2>&1; rc=$?
[ "$rc" -eq 1 ] && grep -q 'defaults.web-app' "$TMP/out" && ok "design_theme verify rejects a default built for another surface" || bad "verify default check (rc=$rc)"

# init inside a clean workspace directory (with --dry-run, real write, escape & symlink refusal)
mkdir -p "$TMP/proj"
( cd "$TMP/proj" && "$ROOT/bin/100x" design_theme init editorial-paper --out DESIGN.md --css tokens.css --dry-run ) >"$TMP/out" 2>&1 \
  && [ ! -e "$TMP/proj/DESIGN.md" ] \
  && ok "design_theme init --dry-run writes nothing" \
  || bad "design_theme init --dry-run failed"

( cd "$TMP/proj" && "$ROOT/bin/100x" design_theme init editorial-paper --out DESIGN.md --css tokens.css ) >"$TMP/out" 2>&1 \
  && grep -q "Editorial Paper" "$TMP/proj/DESIGN.md" \
  && grep -q "oklch(" "$TMP/proj/tokens.css" \
  && ok "design_theme init writes DESIGN.md and OKLCH tokens.css in workspace" \
  || bad "design_theme init failed"

printf '%s\n' '' '## Taste log' '' '### Lists' '' '| id | rule | why | source |' '|---|---|---|---|' '| T1 | Filters stay visible while the list scrolls | filters scrolled away | user |' '' '### Forms' '' '| T2 | Errors say what to do next | dead end | user |' >>"$TMP/proj/DESIGN.md"
( cd "$TMP/proj" && "$ROOT/bin/100x" design_theme init editorial-paper --out DESIGN.md --force ) >"$TMP/out" 2>&1 \
  && grep -q "| T1 | Filters stay visible" "$TMP/proj/DESIGN.md" && grep -q "| T2 | Errors say" "$TMP/proj/DESIGN.md" && grep -q "kept the Taste log" "$TMP/out" \
  && ok "design_theme init --force keeps an existing Taste log" \
  || bad "design_theme init --force dropped the Taste log"
if ( cd "$TMP/proj" && "$ROOT/bin/100x" design_theme init editorial-paper --out ../escape.md ) >"$TMP/out" 2>&1; then
  bad "design_theme init allowed ../escape.md traversal"
else
  ok "design_theme init refuses ../ path traversal"
fi

ln -s "$TMP/outside_target.md" "$TMP/proj/link.md"
if ( cd "$TMP/proj" && "$ROOT/bin/100x" design_theme init editorial-paper --out link.md --force ) >"$TMP/out" 2>&1; then
  bad "design_theme init followed dangling symlink"
else
  ok "design_theme init refuses dangling symlink"
fi

# Every single theme in catalog.json must pass design_slop_check --strict with 0 findings
mkdir -p "$TMP/all_themes"
if python3 - "$ROOT" "$TMP/all_themes" <<'PY' >"$TMP/out" 2>&1
import json, pathlib, subprocess, sys
root, work = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
cat = json.loads((root / "skills/design-craft/themes/catalog.json").read_text())
errs = []
for t in cat["themes"]:
    tid = t["id"]
    md, css = f"{tid}.md", f"{tid}.css"
    subprocess.run([str(root / "bin/100x"), "design_theme", "init", tid, "--out", md, "--css", css, "--force"], cwd=work, check=True, stdout=subprocess.DEVNULL)
    r = subprocess.run([str(root / "bin/100x"), "design_slop_check", "--files", str(work / css), "--strict"], capture_output=True, text=True)
    if r.returncode != 0:
        errs.append(f"{tid}: {r.stdout.strip()}")
if errs:
    print("\n".join(errs))
    sys.exit(1)
PY
then
  ok "all catalog themes (21) pass design_slop_check --strict (0 findings)"
else
  bad "one or more catalog themes failed design_slop_check --strict"
fi

run_slop --list && grep -q "slop-ai-gradient-palette" "$TMP/out" && grep -q "dom-contrast-aa" "$TMP/out" \
  && ok "design_slop_check --list prints static and CDP rules" \
  || bad "design_slop_check --list failed"

# ---------------------------------------------------------------------------
# 2. Seeded-defect detection (all 19 static rules)
# ---------------------------------------------------------------------------
expect_detect() {
  local label="$1" rule="$2" file="$3"; shift 3
  if run_slop --files "$file" --only "$rule" --strict "$@"; then
    bad "detect $label ($rule): missed"
  elif grep -q "$rule" "$TMP/out"; then
    ok "detect $label ($rule)"
  else
    bad "detect $label ($rule): exited non-zero without citing rule"
  fi
}

expect_clean() {
  local label="$1" rule="$2" file="$3"; shift 3
  if run_slop --files "$file" --only "$rule" --strict "$@"; then
    ok "clean  $label ($rule)"
  else
    bad "clean  $label ($rule): false positive"
  fi
}

cat >"$TMP/bad_grad.tsx" <<'EOF'
export function Hero() {
  return <h1 className="bg-gradient-to-r from-indigo-500 to-purple-600 bg-clip-text text-transparent">Launch</h1>;
}
EOF
expect_detect "purple gradient text" slop-ai-gradient-palette "$TMP/bad_grad.tsx"

cat >"$TMP/bad_glow.tsx" <<'EOF'
export function Glow() {
  return <div className="absolute inset-0 blur-3xl shadow-indigo-500" />;
}
EOF
expect_detect "blur-3xl glow orb" slop-glow-halo "$TMP/bad_glow.tsx"

cat >"$TMP/bad_font.css" <<'EOF'
:root { --font-display: 'Inter', sans-serif; }
h1 { font-family: 'Poppins', sans-serif; }
EOF
expect_detect "monoculture display font" slop-overused-font "$TMP/bad_font.css"

cat >"$TMP/bad_swatch.tsx" <<'EOF'
export const Box = () => <section className="bg-slate-950 text-indigo-500">Hi</section>;
EOF
expect_detect "slate-950 + indigo-500 swatch" slop-pure-absolute-stock-swatch "$TMP/bad_swatch.tsx"

cat >"$TMP/bad_slate_blue.css" <<'EOF'
.hero { background: #0F172A; }
.cta { background: #2563EB; }
EOF
expect_detect "default AI #0F172A + #2563EB swatch" slop-pure-absolute-stock-swatch "$TMP/bad_slate_blue.css"

cat >"$TMP/clean_tinted_blue.css" <<'EOF'
.hero { background: #14171d; }
.cta { background: #0069a6; }
EOF
expect_clean "tinted neutral + ocean blue" slop-pure-absolute-stock-swatch "$TMP/clean_tinted_blue.css"

cat >"$TMP/bad_tw_slate_blue.tsx" <<'EOF'
export const Hero = () => <section className="bg-slate-950"><button className="bg-blue-600 text-white">Go</button></section>;
EOF
expect_detect "Tailwind bg-slate-950 + bg-blue-600" slop-pure-absolute-stock-swatch "$TMP/bad_tw_slate_blue.tsx"

cat >"$TMP/clean_zinc_focus_ring.tsx" <<'EOF'
export const Form = () => (
  <form>
    <input className="border focus:ring-blue-500" />
    <button className="bg-zinc-900 text-white">Save</button>
  </form>
);
EOF
expect_clean "bg-zinc-900 button + focus:ring-blue-500 input" slop-pure-absolute-stock-swatch "$TMP/clean_zinc_focus_ring.tsx"

cat >"$TMP/bad_noun_grid.html" <<'EOF'
<html><body>
  <div class="grid grid-cols-3 gap-6">
    <div class="card border rounded-lg p-6"><div class="w-10 h-10 rounded-lg border"><svg width="20" height="20"></svg></div><h3>Fast</h3><p>Runs locally.</p></div>
    <div class="card border rounded-lg p-6"><div class="w-10 h-10 rounded-lg border"><svg width="20" height="20"></svg></div><h3>Safe</h3><p>Blocks drift.</p></div>
    <div class="card border rounded-lg p-6"><div class="w-10 h-10 rounded-lg border"><svg width="20" height="20"></svg></div><h3>Clean</h3><p>Zero bloat.</p></div>
  </div>
</body></html>
EOF
expect_detect "3-col noun-in-a-box icon-coin grid" slop-noun-in-a-box-grid "$TMP/bad_noun_grid.html"

cat >"$TMP/clean_editorial_rows.html" <<'EOF'
<html><body>
  <div class="grid grid-cols-3 gap-6">
    <div class="stat"><svg viewBox="0 0 120 30"></svg><h3>94.2%</h3><p>Receipt pass rate</p></div>
    <div class="stat"><svg viewBox="0 0 120 30"></svg><h3>4.8s</h3><p>Median gate latency</p></div>
    <div class="stat"><svg viewBox="0 0 120 30"></svg><h3>17</h3><p>Blocked pushes</p></div>
  </div>
  <section>
    <article class="border-b py-4"><button aria-label="Expand"><svg width="16" height="16"></svg></button><h3>Row 1</h3><p>Hairline row.</p></article>
    <article class="border-b py-4"><button aria-label="Expand"><svg width="16" height="16"></svg></button><h3>Row 2</h3><p>Hairline row.</p></article>
    <article class="border-b py-4"><button aria-label="Expand"><svg width="16" height="16"></svg></button><h3>Row 3</h3><p>Hairline row.</p></article>
  </section>
</body></html>
EOF
expect_clean "sparkline stat strip & hairline rows with action button" slop-noun-in-a-box-grid "$TMP/clean_editorial_rows.html"

cat >"$TMP/bad_tilt.tsx" <<'EOF'
export const Hero = () => <h2 className="rotate-[-2deg] font-bold">Edgy heading</h2>;
EOF
expect_detect "tilted heading gimmick (arbitrary angle)" slop-tilted-text-gimmick "$TMP/bad_tilt.tsx"

cat >"$TMP/clean_chevron.tsx" <<'EOF'
export const Toggle = () => (
  <div>
    <span className="chevron rotate-180">v</span>
    <span className="badge rotate-[90deg]">|</span>
  </div>
);
EOF
expect_clean "rotated chevron & 90deg utility" slop-tilted-text-gimmick "$TMP/clean_chevron.tsx"

cat >"$TMP/clean_css_descendant.css" <<'EOF'
.card .dial { transform: rotate(12deg); }
.card .close { transform: rotate(12deg); }
EOF
expect_clean "CSS descendant dial & close rotation inside .card" slop-tilted-text-gimmick "$TMP/clean_css_descendant.css"

cat >"$TMP/bad_flat_css_tilt.css" <<'EOF'
.hero-card { transform: rotate(-3deg); }
EOF
expect_detect "flat 2D CSS tilted card" slop-tilted-text-gimmick "$TMP/bad_flat_css_tilt.css"

cat >"$TMP/clean_tactile_3d.html" <<'EOF'
<html><head><style>
  .book-card { transform-style: preserve-3d; transform: rotate(-4deg); }
  [data-tactile="3d"] .box-card { transform: rotate(3deg); }
  .iso-card { transform-style: preserve-3d; }
  .iso-card { transform: rotate(-5deg); }
</style></head><body>
  <article data-tactile="3d" class="book-card -rotate-3"><h3>Field Guide</h3></article>
  <div class="card [transform-style:preserve-3d] rotate-2">Boxed Kit</div>
</body></html>
EOF
expect_clean "preserve-3d & data-tactile=3d physical objects" slop-tilted-text-gimmick "$TMP/clean_tactile_3d.html"

cat >"$TMP/bad_glass.tsx" <<'EOF'
export const Grid = () => (
  <div>
    <div className="card backdrop-blur-md bg-white/20 shadow-2xl rounded-xl">A</div>
    <div className="card backdrop-blur-md bg-white/20 shadow-xl rounded-xl">B</div>
  </div>
);
EOF
expect_detect "glassmorphism & shadow-2xl cards" slop-glassmorphism-heavy-shadow "$TMP/bad_glass.tsx"

cat >"$TMP/bad_copy.html" <<'EOF'
<html><body><h1>Supercharge and revolutionize your workflow</h1><p>In today's fast-paced digital world, unlock the power of seamless synergy.</p></body></html>
EOF
expect_detect "AI buzzwords & stock phrases" slop-banned-copy-cliches "$TMP/bad_copy.html"

cat >"$TMP/bad_metrics.html" <<'EOF'
<html><head><title>Acme Cloud</title></head><body><h1>Nexus</h1><p>Trusted by 50,000+ teams with 99.9% uptime and 10x faster deploys.</p><img src="https://i.pravatar.cc/100" alt="Jane Doe" /></body></html>
EOF
expect_detect "fake metrics, AI cast & pravatar" slop-fake-metrics-cast "$TMP/bad_metrics.html"

cat >"$TMP/bad_eyebrow.html" <<'EOF'
<html><body><span class="eyebrow uppercase tracking-widest text-xs">FEATURES</span><h2>Built for speed</h2></body></html>
EOF
expect_detect "eyebrow kicker spam" slop-eyebrow-kicker-spam "$TMP/bad_eyebrow.html"

cat >"$TMP/bad_emoji.tsx" <<'EOF'
export const Cta = () => <button>🚀 Launch now</button>;
EOF
expect_detect "emoji in button chrome" slop-emoji-as-icon "$TMP/bad_emoji.tsx"

cat >"$TMP/bad_cards.html" <<'EOF'
<html><body>
  <div class="pricing-card"><div class="feature-card border-l-4 border-indigo-500 rounded-xl">Inner</div></div>
</body></html>
EOF
expect_detect "nested cards & rounded side-stripe" slop-nested-cards-side-stripe "$TMP/bad_cards.html"

cat >"$TMP/bad_assets.html" <<'EOF'
<html><body>
  <div class="browser-chrome traffic-light"></div>
  <img alt="hero" />
  <img src="https://placehold.co/600x400" alt="stub" />
  <p>Call us at 555-0199</p>
</body></html>
EOF
expect_detect "placeholder assets & browser chrome" slop-placeholder-assets-contacts "$TMP/bad_assets.html"

cat >"$TMP/bad_hex.css" <<'EOF'
.a { color: #123456; }
.b { color: #234567; }
.c { color: #345678; }
.d { color: #456789; }
.e { color: #56789a; }
.f { color: #6789ab; }
EOF
expect_detect "un-tokenized raw hex sprawl" slop-token-drift-hex-sprawl "$TMP/bad_hex.css"

cat >"$TMP/bad_motion.tsx" <<'EOF'
export const Pill = () => (
  <div className="transition-all animate-bounce">
    <span className="w-2 h-2 rounded-full animate-pulse bg-emerald-500" />
  </div>
);
EOF
expect_detect "transition-all, bounce & pulsing dot" slop-motion-bounce-pulse "$TMP/bad_motion.tsx"

cat >"$TMP/bad_a11y.css" <<'EOF'
body { width: 100vw; }
.hero { min-height: 100vh; }
.reveal { opacity: 0; }
EOF
expect_detect "100vw, hero vh & opacity:0 reveal traps" slop-a11y-focus-overflow-static "$TMP/bad_a11y.css"

cat >"$TMP/bad_gray.tsx" <<'EOF'
export const BadBadge = () => <span className="bg-blue-600 text-slate-400 px-2">Beta</span>;
EOF
expect_detect "gray text on solid chromatic bg" slop-gray-on-color "$TMP/bad_gray.tsx"

# Template-literal & generic JSX tag coverage (25-SCN-302)
cat >"$TMP/bad_tpl_generic.tsx" <<'EOF'
export const GenericBad = () => (
  <Button<Props> className={`bg-blue-600 text-slate-400 ${'px-2'}`}>Save</Button>
);
EOF
expect_detect "template-literal & generic JSX className" slop-gray-on-color "$TMP/bad_tpl_generic.tsx"

cat >"$TMP/EventsScreen.tsx" <<'EOF'
import { View, ScrollView, Text } from 'react-native';
export function EventsScreen({ items }: any) {
  return (
    <View style={{ width: 420 }} className="hover:bg-slate-800">
      <ScrollView>{items.map((x: any) => <Text key={x.id}>{x.title}</Text>)}</ScrollView>
    </View>
  );
}
EOF
expect_detect "RN ScrollView.map, no SafeArea, hover, fixed width" slop-native-web-antipatterns "$TMP/EventsScreen.tsx" --surface mobile

cat >"$TMP/bad_cadence.html" <<'EOF'
<html><body>
  <a href="/a">Learn more</a>
  <a href="/b">Learn more</a>
  <button>Get started →</button>
  <svg viewBox="0 0 300 300">
    <circle cx="10" cy="10" r="5" fill="#111"/><circle cx="20" cy="20" r="5" fill="#222"/>
    <ellipse cx="30" cy="30" rx="5" ry="2" fill="#333"/><polygon points="0,0 5,5 0,5" fill="#444"/>
    <rect x="0" y="0" width="10" height="10" fill="#111"/><rect x="10" y="0" width="25" height="10" fill="#222"/>
    <rect x="35" y="0" width="40" height="10" fill="#333"/><rect x="75" y="0" width="12" height="10" fill="#444"/>
  </svg>
</body></html>
EOF
expect_detect "glued arrows, Learn more & primitive SVG" slop-copy-cadence-punctuation "$TMP/bad_cadence.html" --surface landing

# ---------------------------------------------------------------------------
# 3. False-positive guardrails, waivers, line preservation & git diff scoping
# ---------------------------------------------------------------------------
cat >"$TMP/clean_ternary.tsx" <<'EOF'
export function Tab({ active }: { active: boolean }) {
  return <button className={active ? "bg-blue-600 text-white" : "text-slate-400 hover:bg-blue-600"}>Overview</button>;
}
EOF
expect_clean "ternary-arm & hover state separation" slop-gray-on-color "$TMP/clean_ternary.tsx"

# CardNestingParser: Tailwind inputs/buttons & self-closing cards MUST NOT false-positive (25-SCN-304)
cat >"$TMP/clean_card_inputs.tsx" <<'EOF'
export function FormCard() {
  return (
    <div>
      <div className="card" />
      <div className="pricing-card rounded-xl border p-6">
        <input className="rounded-lg border p-3" />
        <button className="rounded-lg border p-3">Save</button>
      </div>
    </div>
  );
}
EOF
expect_clean "Tailwind inputs/buttons in card & self-closing card" slop-nested-cards-side-stripe "$TMP/clean_card_inputs.tsx"

cat >"$TMP/clean_quote.html" <<'EOF'
<html><body>
  <div class="card-grid"><article class="pricing-card"><blockquote class="border-l-4 border-amber-600 rounded-none">Solid engineering.</blockquote></article></div>
</body></html>
EOF
expect_clean "square blockquote & card-grid container" slop-nested-cards-side-stripe "$TMP/clean_quote.html"

cat >"$TMP/clean_trade.html" <<'EOF'
<html><body>
  <h1>Wool &amp; Climb Shop</h1>
  <p>Our seamless knit socks and climbing harness fit cleanly; unlock the door at 08:00 from the elevated walkway.</p>
</body></html>
EOF
expect_clean "literal trade nouns (seamless knit, climbing harness, unlock door)" slop-banned-copy-cliches "$TMP/clean_trade.html"

# Multi-line style block + data-verified="brief" preserves exact line numbers (25-BUG-02)
cat >"$TMP/clean_verified_metric.html" <<'EOF'
<html>
<head>
  <style>
    body { color: #222222; }
    main { padding: 16px; }
  </style>
</head>
<body>
  <p data-verified="brief">Measured 99.95% uptime across 2025 status logs.</p>
</body>
</html>
EOF
expect_clean "data-verified=brief after multi-line <style> block" slop-fake-metrics-cast "$TMP/clean_verified_metric.html"

# Inline waiver: advisory waived with >=24 char reason; blocking cannot be waived
cat >"$TMP/waiver_ok.css" <<'EOF'
/* slop-ignore: slop-glow-halo -- client hardware brand spec mandates subtle ring */
.orb { position: absolute; filter: blur(60px); }
EOF
expect_clean "advisory slop-ignore with >=24-char reason" slop-glow-halo "$TMP/waiver_ok.css"

cat >"$TMP/waiver_blocked.tsx" <<'EOF'
/* slop-ignore: slop-gray-on-color -- trying to bypass a blocking rule should fail */
export const X = () => <span className="bg-blue-600 text-slate-400">Hi</span>;
EOF
expect_detect "blocking rule refuses slop-ignore waiver" slop-gray-on-color "$TMP/waiver_blocked.tsx"

cat >"$TMP/clean_motion.tsx" <<'EOF'
export function Loading() {
  return (
    <div className="motion-reduce:transition-none">
      <div className="h-4 w-32 animate-pulse rounded bg-stone-200" />
      <span role="status" className="w-2 h-2 rounded-full animate-pulse bg-emerald-600" />
    </div>
  );
}
EOF
expect_clean "skeleton loader & role=status live dot" slop-motion-bounce-pulse "$TMP/clean_motion.tsx"

cat >"$TMP/clean_barchart.html" <<'EOF'
<html><body>
  <svg viewBox="0 0 300 220" aria-label="Monthly revenue">
    <rect x="10" y="120" width="20" height="80" fill="#1b4332"/>
    <rect x="40" y="100" width="20" height="100" fill="#2d6a4f"/>
    <rect x="70" y="80" width="20" height="120" fill="#40916c"/>
    <rect x="100" y="60" width="20" height="140" fill="#1b4332"/>
    <rect x="130" y="90" width="20" height="110" fill="#2d6a4f"/>
    <rect x="160" y="50" width="20" height="150" fill="#40916c"/>
    <rect x="190" y="40" width="20" height="160" fill="#1b4332"/>
    <rect x="220" y="70" width="20" height="130" fill="#2d6a4f"/>
  </svg>
</body></html>
EOF
expect_clean "bar-chart SVG exemption" slop-copy-cadence-punctuation "$TMP/clean_barchart.html"

cat >"$TMP/clean_schematic_svg.html" <<'EOF'
<html><body>
  <svg data-diagram="constellation" viewBox="0 0 400 300" aria-label="Architecture constellation">
    <line x1="40" y1="40" x2="200" y2="120" stroke="#333"/>
    <circle cx="40" cy="40" r="14" fill="#1b4332"/><circle cx="200" cy="120" r="14" fill="#8a1e31"/>
    <circle cx="320" cy="80" r="14" fill="#234a66"/><circle cx="120" cy="220" r="14" fill="#d13010"/>
    <rect x="20" y="160" width="32" height="18" fill="#1b4332"/><rect x="80" y="160" width="48" height="18" fill="#8a1e31"/>
    <rect x="160" y="200" width="60" height="18" fill="#234a66"/><rect x="260" y="200" width="24" height="18" fill="#d13010"/>
  </svg>
  <svg viewBox="0 0 400 300" aria-label="Interactive node graph">
    <path d="M40 40 L200 120" stroke="#333" fill="none"/>
    <g role="button" tabindex="0"><circle cx="40" cy="40" r="14" fill="#1b4332"/></g>
    <a href="#runtime"><circle cx="200" cy="120" r="14" fill="#8a1e31"/></a>
    <circle cx="320" cy="80" r="14" fill="#234a66"/><circle cx="120" cy="220" r="14" fill="#d13010"/>
    <rect x="20" y="160" width="32" height="18" fill="#1b4332"/><rect x="80" y="160" width="48" height="18" fill="#8a1e31"/>
    <rect x="160" y="200" width="60" height="18" fill="#234a66"/><rect x="260" y="200" width="24" height="18" fill="#d13010"/>
  </svg>
</body></html>
EOF
expect_clean "interactive & data-diagram schematic SVG exemption" slop-copy-cadence-punctuation "$TMP/clean_schematic_svg.html"

cat >"$TMP/bad_static_cartoon_svg.html" <<'EOF'
<html><body>
  <svg viewBox="0 0 320 280">
    <path d="M20 20 Q60 60 100 20" stroke="#222" fill="none"/>
    <circle cx="50" cy="50" r="12" fill="#111"/><circle cx="90" cy="50" r="12" fill="#222"/>
    <ellipse cx="70" cy="90" rx="22" ry="10" fill="#333"/><polygon points="10,10 30,20 10,30" fill="#444"/>
    <rect x="10" y="120" width="22" height="14" fill="#111"/><rect x="50" y="120" width="44" height="14" fill="#222"/>
    <rect x="110" y="120" width="64" height="14" fill="#333"/><rect x="190" y="120" width="18" height="14" fill="#444"/>
  </svg>
</body></html>
EOF
expect_detect "static non-interactive primitive-pile cartoon SVG" slop-copy-cadence-punctuation "$TMP/bad_static_cartoon_svg.html"

cat >"$TMP/CleanEventsScreen.tsx" <<'EOF'
import { View, Pressable, Text } from 'react-native';
import { FlashList } from '@shopify/flash-list';
import { SafeAreaView } from 'react-native-safe-area-context';
export function CleanEventsScreen({ items }: any) {
  return (
    <SafeAreaView style={{ flex: 1 }}>
      <FlashList data={items} renderItem={({ item }: any) => (
        <Pressable onPress={() => {}}><View><Text>{item.title}</Text></View></Pressable>
      )} />
    </SafeAreaView>
  );
}
EOF
expect_clean "clean Expo FlashList + SafeAreaView + Pressable" slop-native-web-antipatterns "$TMP/CleanEventsScreen.tsx" --surface mobile

# Git diff mode: touched_lines ignores untouched legacy slop, catches dirty edits on --base, skips __tests__/
mkdir -p "$TMP/gitrepo/src" "$TMP/gitrepo/__tests__"
(
  cd "$TMP/gitrepo"
  git init -q
  git config user.email "t@example.com"; git config user.name "T"
  cat >src/Page.tsx <<'EOF'
export function Page() {
  return (
    <main>
      <span className="bg-blue-600 text-slate-400">Legacy untouched</span>
      <p>Clean line</p>
    </main>
  );
}
EOF
  git add src/Page.tsx && git commit -q -m "base"
  # Edit only line 5 cleanly (legacy line 4 untouched) + add dirty __tests__ file
  sed 's/Clean line/Updated clean line/' src/Page.tsx > src/Page.tmp && mv src/Page.tmp src/Page.tsx
  echo 'export const T = () => <button>🚀 Test fixture</button>;' > __tests__/Page.test.tsx
)
if ( cd "$TMP/gitrepo" && "$ROOT/bin/100x" design_slop_check --base HEAD ) >"$TMP/out" 2>&1; then
  ok "git diff mode ignores untouched legacy line & skips __tests__/"
else
  bad "git diff mode flagged untouched legacy line or __tests__/"
fi

# Now add dirty slop edit on line 5 — --base HEAD must catch uncommitted dirty edit
( cd "$TMP/gitrepo" && sed 's/Updated clean line/<button>🚀 Dirty slop<\/button>/' src/Page.tsx > src/Page.tmp && mv src/Page.tmp src/Page.tsx )
if ( cd "$TMP/gitrepo" && "$ROOT/bin/100x" design_slop_check --base HEAD ) >"$TMP/out" 2>&1; then
  bad "git diff --base missed uncommitted dirty edit"
elif grep -q "slop-emoji-as-icon" "$TMP/out"; then
  ok "git diff --base catches uncommitted dirty edit"
else
  bad "git diff --base exited without citing slop-emoji-as-icon"
fi

# Security: serve_html_temp exposes ONLY target file (404 for sibling .env) + --url refuses non-loopback
mkdir -p "$TMP/httpcheck"
echo "SECRET=1" > "$TMP/httpcheck/.env"
echo "<html><body><h1>Ok</h1></body></html>" > "$TMP/httpcheck/index.html"
if python3 - "$ROOT" "$TMP/httpcheck/index.html" <<'PY' >"$TMP/out" 2>&1
import sys, urllib.error, urllib.request
sys.path.insert(0, f"{sys.argv[1]}/skills/design-craft/scripts")
import slop_check
srv, url = slop_check.serve_html_temp(sys.argv[2])
try:
    base = url.rsplit("/", 1)[0]
    assert urllib.request.urlopen(url, timeout=3).status == 200
    try:
        urllib.request.urlopen(f"{base}/.env", timeout=3)
        sys.exit(1)
    except urllib.error.HTTPError as e:
        assert e.code == 404
finally:
    srv.shutdown()
PY
then
  ok "serve_html_temp serves single HTML file and returns 404 for sibling .env"
else
  bad "serve_html_temp exposed sibling .env"
fi

if run_slop --url "https://example.com"; then
  bad "--url accepted non-loopback host"
else
  ok "--url rejects non-loopback host (exit 2)"
fi

# Clean Framer editorial page passes ALL 19 static rules under --strict
cat >"$TMP/clean_framer.html" <<'EOF'
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Fieldbook Roasters — Lisbon</title>
  <style>
    :root {
      color-scheme: light;
      --color-bg: oklch(97.7% 0.0098 87.5);
      --color-surface-1: oklch(94.4% 0.0156 86.4);
      --color-border: oklch(84.1% 0.0248 85.8);
      --color-ink: oklch(20.6% 0.0050 67.5);
      --color-ink-muted: oklch(45.1% 0.0157 82.4);
      --color-accent: oklch(42.1% 0.1424 16.4);
      --color-accent-ink: oklch(98.9% 0.0057 84.6);
      --font-display: 'Newsreader', Georgia, serif;
      --font-body: 'Instrument Sans', system-ui, sans-serif;
    }
    html, body { margin: 0; overflow-x: clip; background: var(--color-bg); color: var(--color-ink); font-family: var(--font-body); }
    main { max-width: 1120px; margin: 0 auto; padding: 48px 24px; }
    .hero { min-height: 70svh; display: flex; flex-direction: column; justify-content: center; gap: 20px; }
    h1 { font-family: var(--font-display); font-size: clamp(2.5rem, 5vw, 4.25rem); line-height: 1.05; letter-spacing: -0.025em; margin: 0; }
    p { font-size: 1.0625rem; line-height: 1.55; max-width: 60ch; color: var(--color-ink-muted); margin: 0; }
    .cta { display: inline-block; width: fit-content; padding: 14px 24px; background: var(--color-accent); color: var(--color-accent-ink); text-decoration: none; border-radius: 4px; font-weight: 500; transition: transform 150ms cubic-bezier(0.23, 1, 0.32, 1); }
    .cta:active { transform: scale(0.97); }
    :focus-visible { outline: 2px solid var(--color-accent); outline-offset: 2px; }
    @media (prefers-reduced-motion: reduce) { .cta { transition: none; } }
  </style>
</head>
<body>
  <main>
    <section class="hero">
      <h1>Small-batch coffee roasted in Lisbon every Tuesday.</h1>
      <p>Single-origin lots from Huila and Nyeri, packed within twelve hours of the drum and shipped across Portugal.</p>
      <a class="cta" href="/roasts">Order Tuesday's roast</a>
    </section>
  </main>
</body>
</html>
EOF
if run_slop --files "$TMP/clean_framer.html" --surface landing --strict; then
  ok "clean Framer editorial page passes ALL 19 static rules (--strict)"
else
  bad "clean Framer editorial page triggered false positive"
fi

# ---------------------------------------------------------------------------
# 4. Optional live-DOM Chrome CDP verification (including oklch() contrast)
# ---------------------------------------------------------------------------
if [ -x "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" ] || command -v google-chrome >/dev/null 2>&1 || command -v chromium >/dev/null 2>&1; then
  if run_slop --html "$TMP/clean_framer.html" --surface landing --strict; then
    ok "live Chrome CDP sweep passes clean Framer page (0 findings)"
  else
    bad "live Chrome CDP sweep false-positived on clean Framer page"
  fi

  cat >"$TMP/bad_cdp.html" <<'EOF'
<!doctype html>
<html><head><meta name="viewport" content="width=device-width, initial-scale=1" />
<style>
  :root { --bg: oklch(97% 0.01 85); --fg: oklch(82% 0.01 85); }
  body { margin: 0; background: var(--bg); color: var(--fg); font-family: sans-serif; }
  .wide { width: 900px; }
  .tiny { font-size: 9px; color: oklch(20% 0.01 85); }
</style></head>
<body>
  <div class="wide"><h1>Low oklch contrast</h1><p class="tiny">Micro text</p></div>
</body></html>
EOF
  if run_slop --html "$TMP/bad_cdp.html" --only dom-contrast-aa,dom-mobile-overflow-390,dom-type-hierarchy-ratio; then
    bad "live Chrome CDP sweep missed oklch contrast/overflow/tiny-text defects"
  elif grep -q "dom-contrast-aa" "$TMP/out" && grep -q "dom-mobile-overflow-390" "$TMP/out" && grep -q "dom-type-hierarchy-ratio" "$TMP/out"; then
    ok "live Chrome CDP sweep caught oklch contrast, 390px overflow & <11px text"
  else
    bad "live Chrome CDP sweep missed one of oklch contrast/overflow/tiny-text"
  fi
fi

# ---------------------------------------------------------------------------
# 5. safety_audit covers skills/design-craft/scripts/ with 0 forbidden calls
# ---------------------------------------------------------------------------
if "$ROOT/bin/100x" safety_audit >"$TMP/out" 2>&1; then
  ok "safety_audit passes including skills/design-craft/scripts/*.py"
else
  bad "safety_audit failed"
fi

echo
echo "design-craft: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]
