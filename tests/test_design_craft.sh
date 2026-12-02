#!/usr/bin/env bash
# Regression suite for skills/design-craft (design_theme + design_slop_check).
# Asserts BOTH detection on seeded AI-slop defects AND zero false positives on
# clean Framer/flagship web, React, Expo/RN, SwiftUI, and live-DOM CDP inputs.
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
PASS=0; FAIL=0

ok()  { PASS=$((PASS+1)); printf '  ok   %-64s\n' "$1"; }
bad() { FAIL=$((FAIL+1)); printf '  FAIL %-64s\n' "$1"; [ -s "$TMP/out" ] && sed 's/^/       /' "$TMP/out" | head -8; }

run_theme() { "$ROOT/bin/100x" design_theme "$@" >"$TMP/out" 2>&1; }
run_slop()  { "$ROOT/bin/100x" design_slop_check "$@" >"$TMP/out" 2>&1; }

# ---------------------------------------------------------------------------
# 1. design_theme: verify, list, deal, show, init
# ---------------------------------------------------------------------------
run_theme verify && ok "design_theme verify passes WCAG & anti-slop math on all 18 themes" \
  || bad "design_theme verify failed"

run_theme deal --surface landing --domain hospitality --json \
  && python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); assert len(d)==3 and all("landing" in t["surfaces"] for t in d)' "$TMP/out" \
  && ok "design_theme deal returns 3 landing themes" \
  || bad "design_theme deal landing failed"

run_theme deal --surface mobile-expo --domain fintech --json \
  && python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); assert len(d)==3 and any(t["id"]=="fintech-trust-mobile" for t in d)' "$TMP/out" \
  && ok "design_theme deal matches mobile-expo fintech theme" \
  || bad "design_theme deal mobile-expo failed"

run_theme init editorial-paper --out "$TMP/DESIGN.md" --css "$TMP/tokens.css" \
  && grep -q "Editorial Paper" "$TMP/DESIGN.md" \
  && grep -q "oklch(" "$TMP/tokens.css" \
  && ok "design_theme init writes DESIGN.md and OKLCH tokens.css" \
  || bad "design_theme init failed"

# Every single theme in catalog.json must pass design_slop_check --strict with 0 findings
if python3 - "$ROOT" "$TMP" <<'PY' >"$TMP/out" 2>&1
import json, pathlib, subprocess, sys
root, tmp = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
cat = json.loads((root / "skills/design-craft/themes/catalog.json").read_text())
errs = []
for t in cat["themes"]:
    tid = t["id"]
    md, css = tmp / f"all_{tid}.md", tmp / f"all_{tid}.css"
    subprocess.run([str(root / "bin/100x"), "design_theme", "init", tid, "--out", str(md), "--css", str(css), "--force"], check=True, stdout=subprocess.DEVNULL)
    r = subprocess.run([str(root / "bin/100x"), "design_slop_check", "--files", str(css), "--strict"], capture_output=True, text=True)
    if r.returncode != 0:
        errs.append(f"{tid}: {r.stdout.strip()}")
if errs:
    print("\n".join(errs))
    sys.exit(1)
PY
then
  ok "all 18 catalog themes pass design_slop_check --strict (0 findings)"
else
  bad "one or more catalog themes failed design_slop_check --strict"
fi

run_slop --list && grep -q "slop-ai-gradient-palette" "$TMP/out" && grep -q "dom-contrast-aa" "$TMP/out" \
  && ok "design_slop_check --list prints static and CDP rules" \
  || bad "design_slop_check --list failed"

# ---------------------------------------------------------------------------
# 2. Seeded-defect detection (each rule must reject bad input)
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

# 2a. Purple gradient + gradient text
cat >"$TMP/bad_grad.tsx" <<'EOF'
export function Hero() {
  return <h1 className="bg-gradient-to-r from-indigo-500 to-purple-600 bg-clip-text text-transparent">Launch</h1>;
}
EOF
expect_detect "purple gradient text" slop-ai-gradient-palette "$TMP/bad_grad.tsx"

# 2b. Glow orb
cat >"$TMP/bad_glow.tsx" <<'EOF'
export function Glow() {
  return <div className="absolute inset-0 blur-3xl shadow-indigo-500" />;
}
EOF
expect_detect "blur-3xl glow orb" slop-glow-halo "$TMP/bad_glow.tsx"

# 2c. Monoculture display font
cat >"$TMP/bad_font.css" <<'EOF'
:root { --font-display: 'Inter', sans-serif; }
h1 { font-family: 'Poppins', sans-serif; }
EOF
expect_detect "monoculture display font" slop-overused-font "$TMP/bad_font.css"

# 2d. Stock slate-950 + indigo-500 & pure #000 outside tokens
cat >"$TMP/bad_swatch.tsx" <<'EOF'
export const Box = () => <section className="bg-slate-950 text-indigo-500">Hi</section>;
EOF
expect_detect "slate-950 + indigo-500 swatch" slop-pure-absolute-stock-swatch "$TMP/bad_swatch.tsx"

# 2e. Glassmorphism spam & shadow-2xl flat cards
cat >"$TMP/bad_glass.tsx" <<'EOF'
export const Grid = () => (
  <div>
    <div className="card backdrop-blur-md bg-white/20 shadow-2xl rounded-xl">A</div>
    <div className="card backdrop-blur-md bg-white/20 shadow-xl rounded-xl">B</div>
  </div>
);
EOF
expect_detect "glassmorphism & shadow-2xl cards" slop-glassmorphism-heavy-shadow "$TMP/bad_glass.tsx"

# 2f. Banned AI copy cliches
cat >"$TMP/bad_copy.html" <<'EOF'
<html><body><h1>Supercharge and revolutionize your workflow</h1><p>In today's fast-paced digital world, unlock the power of seamless synergy.</p></body></html>
EOF
expect_detect "AI buzzwords & stock phrases" slop-banned-copy-cliches "$TMP/bad_copy.html"

# 2g. Fake metrics + AI cast + pravatar
cat >"$TMP/bad_metrics.html" <<'EOF'
<html><head><title>Acme Cloud</title></head><body><h1>Nexus</h1><p>Trusted by 50,000+ teams with 99.9% uptime and 10x faster deploys.</p><img src="https://i.pravatar.cc/100" alt="Jane Doe" /></body></html>
EOF
expect_detect "fake metrics, AI cast & pravatar" slop-fake-metrics-cast "$TMP/bad_metrics.html"

# 2h. Eyebrow kicker spam
cat >"$TMP/bad_eyebrow.html" <<'EOF'
<html><body><span class="eyebrow uppercase tracking-widest text-xs">FEATURES</span><h2>Built for speed</h2></body></html>
EOF
expect_detect "eyebrow kicker spam" slop-eyebrow-kicker-spam "$TMP/bad_eyebrow.html"

# 2i. Emoji as UI icon
cat >"$TMP/bad_emoji.tsx" <<'EOF'
export const Cta = () => <button>🚀 Launch now</button>;
EOF
expect_detect "emoji in button chrome" slop-emoji-as-icon "$TMP/bad_emoji.tsx"

# 2j. Nested cards + colored side stripe on rounded card
cat >"$TMP/bad_cards.html" <<'EOF'
<html><body>
  <div class="pricing-card"><div class="feature-card border-l-4 border-indigo-500 rounded-xl">Inner</div></div>
</body></html>
EOF
expect_detect "nested cards & rounded side-stripe" slop-nested-cards-side-stripe "$TMP/bad_cards.html"

# 2k. Missing img src, placeholder host, fake phone, drawn browser bar
cat >"$TMP/bad_assets.html" <<'EOF'
<html><body>
  <div class="browser-chrome traffic-light"></div>
  <img alt="hero" />
  <img src="https://placehold.co/600x400" alt="stub" />
  <p>Call us at 555-0199</p>
</body></html>
EOF
expect_detect "placeholder assets & browser chrome" slop-placeholder-assets-contacts "$TMP/bad_assets.html"

# 2l. Raw hex sprawl outside tokens
cat >"$TMP/bad_hex.css" <<'EOF'
.a { color: #123456; }
.b { color: #234567; }
.c { color: #345678; }
.d { color: #456789; }
.e { color: #56789a; }
.f { color: #6789ab; }
EOF
expect_detect "un-tokenized raw hex sprawl" slop-token-drift-hex-sprawl "$TMP/bad_hex.css"

# 2m. transition: all, animate-bounce, decorative pulsing dot, missing reduced-motion
cat >"$TMP/bad_motion.tsx" <<'EOF'
export const Pill = () => (
  <div className="transition-all animate-bounce">
    <span className="w-2 h-2 rounded-full animate-pulse bg-emerald-500" />
  </div>
);
EOF
expect_detect "transition-all, bounce & pulsing dot" slop-motion-bounce-pulse "$TMP/bad_motion.tsx"

# 2n. outline: none, overflow-x: hidden on body, 100vw, hero 100vh, reveal trap
cat >"$TMP/bad_a11y.css" <<'EOF'
body { overflow-x: hidden; width: 100vw; }
a:focus { outline: none; }
.hero { min-height: 100vh; }
.reveal { opacity: 0; }
EOF
expect_detect "focus/overflow/vh/reveal traps" slop-a11y-focus-overflow-static "$TMP/bad_a11y.css"

# 2o. Gray text on solid chromatic background
cat >"$TMP/bad_gray.tsx" <<'EOF'
export const BadBadge = () => <span className="bg-blue-600 text-slate-400 px-2">Beta</span>;
EOF
expect_detect "gray text on solid chromatic bg" slop-gray-on-color "$TMP/bad_gray.tsx"

# 2p. React Native stretched-web anti-patterns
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

# 2q. Glued CTA arrow & repeated Learn more & primitive-pile SVG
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
# 3. False-positive guardrails (clean inputs MUST pass with 0 findings)
# ---------------------------------------------------------------------------

# 3a. Ternary-arm splitting & hover variants MUST NOT trigger slop-gray-on-color
cat >"$TMP/clean_ternary.tsx" <<'EOF'
export function Tab({ active }: { active: boolean }) {
  return <button className={active ? "bg-blue-600 text-white" : "text-slate-400 hover:bg-blue-600"}>Overview</button>;
}
EOF
expect_clean "ternary-arm & hover state separation" slop-gray-on-color "$TMP/clean_ternary.tsx"

# 3b. Square blockquote left border MUST NOT trigger nested-cards-side-stripe
cat >"$TMP/clean_quote.html" <<'EOF'
<html><body>
  <div class="card-grid"><article class="pricing-card"><blockquote class="border-l-4 border-amber-600 rounded-none">Solid engineering.</blockquote></article></div>
</body></html>
EOF
expect_clean "square blockquote & card-grid container" slop-nested-cards-side-stripe "$TMP/clean_quote.html"

# 3c. Literal trade nouns MUST NOT trigger slop-banned-copy-cliches
cat >"$TMP/clean_trade.html" <<'EOF'
<html><body>
  <h1>Wool &amp; Climb Shop</h1>
  <p>Our seamless knit socks and climbing harness fit cleanly; unlock the door at 08:00 from the elevated walkway.</p>
</body></html>
EOF
expect_clean "literal trade nouns (seamless knit, climbing harness, unlock door)" slop-banned-copy-cliches "$TMP/clean_trade.html"

# 3d. Skeleton loader & role=status dot MUST NOT trigger slop-motion-bounce-pulse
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

# 3e. Bar-chart SVG MUST NOT trigger primitive-pile illustration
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

# 3f. Clean Expo/RN screen MUST pass native checks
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

# 3g. Clean Framer-inspired editorial landing page passes ALL 17 static rules under --strict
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
  ok "clean Framer editorial page passes ALL 17 static rules (--strict)"
else
  bad "clean Framer editorial page triggered false positive"
fi

# ---------------------------------------------------------------------------
# 4. Optional live-DOM Chrome CDP verification (when Chrome is installed)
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
  body { margin: 0; background: #ffffff; color: #cccccc; font-family: sans-serif; }
  .wide { width: 900px; }
  .tiny { font-size: 9px; color: #111111; }
</style></head>
<body>
  <div class="wide"><h1>Low contrast</h1><p class="tiny">Micro text</p></div>
</body></html>
EOF
  if run_slop --html "$TMP/bad_cdp.html" --only dom-contrast-aa,dom-mobile-overflow-390,dom-type-hierarchy-ratio; then
    bad "live Chrome CDP sweep missed seeded contrast/overflow/tiny-text defects"
  elif grep -q "dom-contrast-aa" "$TMP/out" && grep -q "dom-mobile-overflow-390" "$TMP/out" && grep -q "dom-type-hierarchy-ratio" "$TMP/out"; then
    ok "live Chrome CDP sweep caught contrast, 390px overflow & <11px text"
  else
    bad "live Chrome CDP sweep missed one of contrast/overflow/tiny-text"
  fi
fi

echo
echo "design-craft: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]
