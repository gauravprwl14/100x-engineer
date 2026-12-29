#!/usr/bin/env python3
"""Deterministic anti-AI-slop checker (19 static rules + 5 optional Chrome CDP rules).

Pure Python 3 stdlib + optional local Chrome binary (zero external dependencies).
Self-contained under skills/design-craft/scripts/ so the design-craft skill can be
detached cleanly to another plugin or repository.

    slop_check.py                                 # diff-scoped vs HEAD (in git repo)
    slop_check.py --base origin/main              # diff-scoped vs branch (includes dirty tree)
    slop_check.py --files src/ app/               # standalone files/dirs (no git required)
    slop_check.py --only slop-ai-gradient-palette,slop-gray-on-color
    slop_check.py --surface landing|web-app|mobile
    slop_check.py --url http://127.0.0.1:3000     # run 5 live-DOM Chrome CDP checks (loopback only)
    slop_check.py --html index.html               # serve single file from memory + static & CDP checks
    slop_check.py --strict                        # advisory findings also exit 1
    slop_check.py --list                          # list all 24 rules
    slop_check.py --json                          # JSON report

Exit 0 when clean (or advisory-only without --strict), 1 on blocking findings (or any
finding under --strict), 2 on invalid arguments, unreachable --url, or unresolved --base.
"""
import argparse
import base64
import http.server
import json
import os
import pathlib
import re
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from html.parser import HTMLParser

RULES = {
    "slop-ai-gradient-palette": ("static", "blocking", "Purple/indigo/cyan AI gradients & gradient text"),
    "slop-glow-halo": ("static", "advisory", "Zero-offset chromatic glow shadows, dark radial halos, blur(>40px) orbs"),
    "slop-overused-font": ("static", "advisory", "Monoculture display fonts (Inter/Poppins/Space Grotesk/Geist) or >3 families"),
    "slop-pure-absolute-stock-swatch": ("static", "advisory", "Raw #000/#fff outside tokens, slate-950+indigo/blue-600 (#0F172A+#2563EB), zero-chroma OKLCH"),
    "slop-glassmorphism-heavy-shadow": ("static", "advisory", "backdrop-blur glass spam, shadow-xl/2xl flat cards, hard offset shadows"),
    "slop-banned-copy-cliches": ("static", "blocking", "AI buzzwords, stock marketing phrases, chatbot/lorem residue"),
    "slop-fake-metrics-cast": ("static", "blocking", "Fabricated 99.9%/10x/50,000+ claims, AI cast names, fake avatar URLs"),
    "slop-eyebrow-kicker-spam": ("static", "blocking", "Eyebrow/kicker chips above headings, tracked-caps micro-labels, 01/02 badges"),
    "slop-emoji-as-icon": ("static", "blocking", "Emoji standing in for UI icons in headings/buttons/cards/placeholders"),
    "slop-nested-cards-side-stripe": ("static", "blocking", "Nested cards inside cards; chromatic side-stripe border on rounded cards"),
    "slop-noun-in-a-box-grid": ("static", "advisory", "3+ equal-weight feature cards each stacking an icon over heading + blurb"),
    "slop-tilted-text-gimmick": ("static", "advisory", "Tilted/rotated headings or text cards hurting 2-second scannability"),
    "slop-placeholder-assets-contacts": ("static", "blocking", "Missing/empty <img src>, placeholder image hosts, fake phones, drawn browser chrome"),
    "slop-token-drift-hex-sprawl": ("static", "advisory", "Un-tokenized raw hex sprawl outside :root/tokens/DESIGN.md"),
    "slop-motion-bounce-pulse": ("static", "mixed", "transition: all / missing reduced-motion (blocking); bounce easing & pulsing dots (advisory)"),
    "slop-a11y-focus-overflow-static": ("static", "mixed", "100vw, hero vh, opacity:0 reveal trap (blocking); outline/overflow-x-hidden delegated to a11y/ui_baseline (advisory)"),
    "slop-gray-on-color": ("static", "blocking", "Mid-gray text on solid chromatic fills (ternary-arm & state-variant aware)"),
    "slop-native-web-antipatterns": ("static", "mixed", "RN ScrollView+.map(), missing safe areas, hover-only states, fixed >=360px widths, SwiftUI fixed font"),
    "slop-copy-cadence-punctuation": ("static", "mixed", "Multi-dot meta, glued CTA arrows, repeated Learn more, rebuttal cadence, em-dash density, primitive-pile SVGs"),
    "dom-contrast-aa": ("cdp", "blocking", "Computed WCAG 2.1 AA text/button contrast (<4.5:1 / <3:1), oklch()-aware"),
    "dom-mobile-overflow-390": ("cdp", "blocking", "Horizontal overflow or clipped spill at 390px & undersized tap targets"),
    "dom-type-hierarchy-ratio": ("cdp", "mixed", "Flat H1/body hierarchy (<1.5x), <11px functional text (blocking), tight leading (<1.3x)"),
    "dom-empty-zero-visuals": ("cdp", "blocking", "Broken/zero-size images, hidden-at-rest text, uncaught JS runtime errors"),
    "dom-accent-sprawl-fold": ("cdp", "mixed", "H1/primary CTA below 1280x800 fold (blocking on landing), >8% accent sprawl (advisory)"),
}

UI_EXTS = {".html", ".htm", ".css", ".scss", ".jsx", ".tsx", ".vue", ".svelte", ".astro", ".swift", ".js", ".ts"}
MARKUP_EXTS = {".html", ".htm", ".jsx", ".tsx", ".vue", ".svelte", ".astro"}
CSS_EXTS = {".css", ".scss"}
TEST_PATH_RX = re.compile(
    r"(?:^|/)(?:__tests__|__mocks__|fixtures|e2e|node_modules|dist|build|\.next)/|\.(?:test|spec|stories)\.[jt]sx?$"
)
MAX_FILE_BYTES = 2_000_000
LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}
MAX_CDP_PAYLOAD = 16 * 1024 * 1024
CDP_DEADLINE_SECS = 20.0

CHROME_CANDIDATES = [
    os.environ.get("CHROME_PATH", ""),
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    shutil.which("google-chrome") or "",
    shutil.which("chromium") or "",
    shutil.which("chromium-browser") or "",
]

TAG_START_RX = re.compile(r"<([A-Za-z][A-Za-z0-9_.:-]*)(?=[\s/>])")
STYLE_TAG_RX = re.compile(r"<style\b[^>]*>(.*?)</style>", re.I | re.S)

AI_PURPLE_HEX_RX = re.compile(r"#(?:7c3aed|8b5cf6|a855f7|9333ea|7e22ce|6d28d9|6366f1|764ba2|667eea)\b", re.I)
TW_PURPLE_FROM_RX = re.compile(r"\bfrom-(?:purple|violet|indigo|fuchsia)-\d+\b")
TW_PURPLE_TO_RX = re.compile(r"\bto-(?:purple|violet|indigo|blue|sky|cyan|pink|fuchsia|rose)-\d+\b")
OVERUSED_FONTS = {
    "inter", "roboto", "opensans", "lato", "montserrat", "poppins", "arial",
    "helvetica", "helveticaneue", "fraunces", "instrumentsans", "instrumentserif",
    "geist", "geistsans", "geistmono", "monasans", "plusjakartasans", "spacegrotesk", "recoleta",
}
BUZZWORD_RX = re.compile(
    r"\b(delve[sd]?|tapestry|testament to|multifaceted|paradigm|myriad|plethora|"
    r"meticulous(?:ly)?|interplay|garner|elevate[sd]?|elevating|unlock(?:s|ing)?|"
    r"unleash(?:es|ed|ing)?|empower(?:s|ed|ing)?|supercharge[sd]?|turbocharge[sd]?|"
    r"seamless(?:ly)?|effortless(?:ly)?|cutting[- ]edge|revolutioni[sz]e[sd]?|"
    r"revolutionary|transformative|holistic|next[- ]level|next[- ]gen(?:eration)?|"
    r"world[- ]class|best[- ]in[- ]class|industry[- ]leading|enterprise[- ]grade|"
    r"mission[- ]critical|game[- ]chang(?:er|ing)|state[- ]of[- ]the[- ]art|synergy|"
    r"reimagin(?:e|ed|ing)|future[- ]proof(?:ed)?|streamline[sd]?|unparalleled|"
    r"unrivalled|unrivaled|nestled|boasts)\b",
    re.I,
)
STOCK_PHRASE_RX = re.compile(
    r"(in today'?s (?:fast-paced|digital|modern|ever-changing|busy)|"
    r"unlock the (?:power|potential)|harness the power|the future of [a-z]+ is (?:here|now)|"
    r"say goodbye to|whether you'?re an? |look no further|"
    r"join (?:thousands|millions|hundreds) of|trusted by (?:leading|teams|businesses|companies|brands|the world)|"
    r"imagine a world|ready to (?:transform|take your|elevate|level up)|one-stop shop|"
    r"take (?:it|your [a-z]+|things) to the next level|"
    r"(?:it'?s|this is|we'?re|we are) not just (?:a|an|another)\b|"
    r"built for the modern|powered by ai\b|everything you need to|all in one place|"
    r"we'?ve got you covered|the possibilities are endless|at your fingertips|"
    r"\b[a-z]+ made (?:simple|easy)\b|"
    r"lorem ipsum|\[(your |company |brand |business )?(?:company|brand|business|product) name\]|"
    r"\[insert\b|\bcertainly!|\bi hope this helps\b|\bas an ai\b|\bgreat question!)",
    re.I,
)
LITERAL_TRADE_EXEMPT_RX = [
    re.compile(r"\bunlocks?\s+(?:the\s+|your\s+|a\s+)?(?:door|bike|car|phone|scooter|locker|gate|box|room)s?\b", re.I),
    re.compile(r"\bseamless\s+(?:knit|garments?|socks?|tights|pipes?|steel|gutters?|flooring|underwear)\b", re.I),
    re.compile(r"\belevated\s+(?:train|track|walkway|platform|terrace|deck|heart[- ]rate|position|ground|garden|view|railway)\b", re.I),
    re.compile(r"\bbespoke\s+(?:tailoring|suits?|shirts?|shoes|joinery|furniture|cabinetry)\b", re.I),
]
FAKE_METRIC_RX = re.compile(
    r"(\b\d+(?:\.\d+)?\s*[x×]\s*(?:faster|more|better|cheaper|quicker)\b|"
    r"\b99\.9+\s*%(?:\s*uptime)?\b|"
    r"\b[\d,]{4,}\s*\+\s*(?:teams|users|customers|developers|companies|businesses|clients|creators|members|happy)\b|"
    r"\b\d+(?:\.\d+)?\s*[kKmM]\+\s*(?:teams|users|customers|developers|companies)\b|"
    r"\btrusted by\s+[\d,.]+\s*[kKmM]?\+|"
    r"\b(?:9[5-9]|100)%\s+(?:of\s+)?(?:customers|clients|users|satisfaction|satisfied)\b|"
    r"\bsaves?\s+\d+\s+hours?\b)",
    re.I,
)
PLACEHOLDER_CAST_RX = re.compile(r"\b(jane doe|john doe|john smith|example user)\b", re.I)
AI_COMPANY_CAST_RX = re.compile(r"\b(Acme|Nexus|Fieldnote|Kestrel|Halcyon|Brightloop|Northwind|Lumen|Nimbus|Zenith|Apex|Vertex)\b")
FAKE_AVATAR_RX = re.compile(r"(i\.pravatar\.cc|pravatar\.cc|api\.dicebear\.com|dicebear\.com|randomuser\.me|thispersondoesnotexist\.com|ui-avatars\.com)", re.I)
EMOJI_RX = re.compile(r"[\U0001F300-\U0001FAFF\u2600-\u26FF\u2700-\u27BF]")
SAFE_SYMBOLS = set("©®™←→↑↓↔↕⇐⇒✓✔✕✖✗✘★☆•·—–§¶†‡°±×÷")
PLACEHOLDER_IMG_RX = re.compile(r"(placehold\.co|via\.placeholder\.com|dummyimage\.com|source\.unsplash\.com/random|picsum\.photos)", re.I)
FAKE_PHONE_RX = re.compile(r"(\b555[-.\s]?01\d\d\b|\b123[-.\s]?456[-.\s]?7890\b|\b000[-.\s]?000\b)")
BROWSER_CHROME_RX = re.compile(r"\b(?:(?:browser|window|mac|osx)[-_]?(?:bar|chrome|dots|controls)|traffic[-_]?light|window[-_]?(?:dots|buttons))\b", re.I)
VOID_TAGS = frozenset({"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"})
CARD_CONTAINER_TAGS = frozenset({"div", "article", "section", "aside", "li", "main"})


def sh(args, cwd=None):
    return subprocess.run(args, capture_output=True, text=True, cwd=cwd)


def find_git_root(start="."):
    r = sh(["git", "rev-parse", "--show-toplevel"], cwd=start)
    return pathlib.Path(r.stdout.strip()) if r.returncode == 0 else None


def _has_head(root):
    return sh(["git", "rev-parse", "--verify", "HEAD"], cwd=root).returncode == 0


def _git_diff_ref(root, base):
    if base:
        chk = sh(["git", "rev-parse", "--verify", base], cwd=root)
        if chk.returncode != 0:
            sys.stderr.write(f"design_slop_check: cannot resolve --base {base!r}\n")
            sys.exit(2)
        return base
    return "HEAD" if _has_head(root) else None


def resolve_git_files(root, base):
    """Collect changed + untracked UI files (including dirty tree and unborn HEAD)."""
    ref = _git_diff_ref(root, base)
    raw_paths = []
    if ref is not None:
        # Comparing ref directly against working tree includes both committed and dirty edits
        r = sh(["git", "diff", "--name-status", "-z", ref], cwd=root)
        tokens = [t for t in r.stdout.split("\x00") if t]
        idx = 0
        while idx < len(tokens):
            status = tokens[idx]
            idx += 1
            if status.startswith(("R", "C")) and idx + 1 < len(tokens):
                raw_paths.append(tokens[idx + 1])
                idx += 2
            elif idx < len(tokens):
                if not status.startswith("D"):
                    raw_paths.append(tokens[idx])
                idx += 1
    else:
        r = sh(["git", "diff", "--cached", "--name-only", "-z"], cwd=root)
        raw_paths.extend(t for t in r.stdout.split("\x00") if t)
    un = sh(["git", "ls-files", "--others", "--exclude-standard", "-z"], cwd=root)
    raw_paths.extend(t for t in un.stdout.split("\x00") if t)

    seen, out = set(), []
    for rel in raw_paths:
        if TEST_PATH_RX.search(rel.replace("\\", "/")):
            continue
        p = root / rel
        if p.exists() and p.is_file() and p.suffix.lower() in UI_EXTS:
            key = str(p.resolve())
            if key not in seen:
                seen.add(key)
                out.append(p)
    return out


def compute_touched_lines(path, root, base):
    """Return set of added/modified line numbers in git diff, or None for whole-file scan."""
    ref = _git_diff_ref(root, base)
    if ref is None:
        return None
    try:
        rel = str(path.resolve().relative_to(root.resolve()))
    except ValueError:
        return None
    # Untracked files have no diff against ref -> scan entire file
    tr = sh(["git", "ls-files", "--error-unmatch", "--", rel], cwd=root)
    if tr.returncode != 0:
        return None
    r = sh(["git", "diff", "--unified=0", ref, "--", rel], cwd=root)
    if not r.stdout:
        return None
    touched = set()
    for line in r.stdout.splitlines():
        if line.startswith("@@"):
            m = re.search(r"\+(\d+)(?:,(\d+))?", line)
            if m:
                start = int(m.group(1))
                count = int(m.group(2)) if m.group(2) is not None else 1
                if count > 0:
                    touched.update(range(start, start + count))
    return touched


def collect_explicit_files(paths):
    out, seen = [], set()
    for raw in paths:
        p = pathlib.Path(raw)
        if not p.exists():
            sys.stderr.write(f"design_slop_check: path not found: {raw}\n")
            sys.exit(2)
        candidates = [p] if p.is_file() else [f for f in p.rglob("*") if f.is_file()]
        for f in candidates:
            if f.suffix.lower() in UI_EXTS and not TEST_PATH_RX.search(str(f).replace("\\", "/")):
                key = str(f.resolve())
                if key not in seen:
                    seen.add(key)
                    out.append(f)
    return out


def _blank_preserve_newlines(match_or_str):
    text = match_or_str.group(0) if hasattr(match_or_str, "group") else match_or_str
    return re.sub(r"[^\n]", " ", text)


def strip_comments_preserve_lines(text, ext):
    out = re.sub(r"/\*.*?\*/", _blank_preserve_newlines, text, flags=re.S)
    out = re.sub(r"<!--.*?-->", _blank_preserve_newlines, out, flags=re.S)
    if ext in {".js", ".ts", ".jsx", ".tsx", ".swift"}:
        out = re.sub(r"(?<!:)//[^\n]*", lambda m: " " * len(m.group(0)), out)
    return out


def line_of(text, idx):
    return text.count("\n", 0, max(0, idx)) + 1


def parse_design_md_allowlist(root):
    """Parse hex colors from DESIGN.md, ignoring sections under negative headings."""
    allowed = set()
    found = False
    for name in ("DESIGN.md", "design.md"):
        p = root / name
        if not p.exists():
            continue
        found = True
        in_negative = False
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.startswith("#"):
                h = line.lower()
                in_negative = any(w in h for w in ("avoid", "don't", "dont", "anti-pattern", "deprecated", "never", "ban"))
            elif not in_negative:
                for hx in re.findall(r"#[0-9a-fA-F]{3,8}\b", line):
                    allowed.add(hx.lower())
    return found, allowed


def _parse_css_region(region, offset):
    out = []
    i, n = 0, len(region)
    stack = []
    seg_start = 0
    while i < n:
        c = region[i]
        if c == "{":
            sel = region[seg_start:i].strip()
            stack.append((sel, i + 1, seg_start))
            seg_start = i + 1
        elif c == "}":
            if stack:
                sel, body_start, sel_start = stack.pop()
                body = region[body_start:i]
                if sel and not sel.startswith(("@media", "@supports", "@keyframes")):
                    out.append((sel, body, offset + sel_start))
            seg_start = i + 1
        i += 1
    return out


def extract_css_blocks(text, ext):
    """Yield (selector, body, start_idx) from CSS files or strictly inside <style> blocks."""
    if ext in CSS_EXTS:
        return _parse_css_region(text, 0)
    out = []
    for m in STYLE_TAG_RX.finditer(text):
        out.extend(_parse_css_region(m.group(1), m.start(1)))
    return out


def extract_opening_tags(text):
    """O(N) scanner yielding (tag_name, attr_str, start_idx), skipping TS generic params."""
    out = []
    i, n = 0, len(text)
    while i < n:
        pos = text.find("<", i)
        if pos == -1:
            break
        m = TAG_START_RX.match(text, pos)
        if not m:
            # Handle generic JSX tags like `<Button<Props> className="...">`
            gm = re.match(r"<([A-Z][A-Za-z0-9_.-]*)<([^>\n]{1,120})>(?=[\s/>])", text[pos:pos + 160])
            if not gm:
                i = pos + 1
                continue
            tag = gm.group(1)
            j = pos + len(gm.group(0))
        else:
            tag = m.group(1)
            j = m.end()
        brace = 0
        quote = None
        while j < n:
            ch = text[j]
            if quote:
                if ch == "\\" and j + 1 < n:
                    j += 2
                    continue
                if ch == quote:
                    quote = None
            else:
                if ch in ("'", '"', "`"):
                    quote = ch
                elif ch == "{":
                    brace += 1
                elif ch == "}":
                    brace = max(0, brace - 1)
                elif ch == ">" and brace == 0:
                    attr_start = m.end() if m else (pos + len(gm.group(0)))
                    out.append((tag, text[attr_start:j], pos))
                    i = j + 1
                    break
            j += 1
        else:
            break
    return out


def _extract_balanced_braces(text, open_pos):
    depth = 0
    quote = None
    i, n = open_pos, len(text)
    while i < n:
        ch = text[i]
        if quote:
            if ch == "\\" and i + 1 < n:
                i += 2
                continue
            if ch == quote:
                quote = None
        else:
            if ch in ("'", '"', "`"):
                quote = ch
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return text[open_pos + 1:i], i + 1
        i += 1
    return text[open_pos + 1:], n


def exclusive_class_scopes(attr_str):
    """Extract class token groups: strings, template literals, cn()/clsx(), object maps, ternaries."""
    scopes = []
    for m in re.finditer(r"\bclass(?:Name)?\s*=\s*", attr_str):
        pos = m.end()
        if pos >= len(attr_str):
            continue
        ch = attr_str[pos]
        if ch in ("'", '"'):
            end = attr_str.find(ch, pos + 1)
            if end != -1:
                scopes.append(attr_str[pos + 1:end])
        elif ch == "{":
            expr, _ = _extract_balanced_braces(attr_str, pos)
            # Extract static parts of template literals plus each ternary/object-key branch separately
            if "`" in expr:
                # Static chunks outside ${...}
                static_chunks = re.sub(r"\$\{[^}]*\}", " ", expr)
                for tpl in re.findall(r"`([^`]*)`", static_chunks):
                    if tpl.strip():
                        scopes.append(tpl)
                # Quoted branches inside ${...}
                for interp in re.findall(r"\$\{([^}]*)\}", expr):
                    for lit in re.findall(r'["\']([^"\']+)["\']', interp):
                        scopes.append(lit)
            elif "?" in expr and ":" in expr:
                for lit in re.findall(r'["\'`]([^"\'`]+)["\'`]', expr):
                    scopes.append(lit)
            else:
                # Handles cn("a", {"bg-blue-600 text-slate-400": active}) and plain strings
                lits = re.findall(r'["\'`]([^"\'`]+)["\'`]', expr)
                if lits:
                    if "{" in expr and ":" in expr:
                        # Object map keys are independent scopes
                        scopes.extend(lits)
                    else:
                        scopes.append(" ".join(lits))
    return scopes


def strip_visible_prose(text, ext):
    """Extract visible prose while preserving exact newline offsets."""
    t = strip_comments_preserve_lines(text, ext)
    for tag in ("script", "style", "svg", "code", "pre", "template"):
        t = re.sub(rf"<{tag}\b[^>]*>.*?</{tag}>", _blank_preserve_newlines, t, flags=re.I | re.S)
    if ext in {".jsx", ".tsx"}:
        t = re.sub(r"(?m)^\s*(?:import|export\s+type|const|let|var|type|interface)\b.*$", _blank_preserve_newlines, t)
    plain = re.sub(r"<[^>]+>", _blank_preserve_newlines, t)
    plain = plain.replace("&nbsp;", " ")
    plain = re.sub(r"&mdash;|&#8212;", "—", plain)
    return plain


def is_ignored_inline(raw_text, line_no, rule_id, tier):
    """Advisory rules may be waived with `slop-ignore: <rule_id> -- <reason >=24 chars>`."""
    if tier == "blocking":
        return False
    lines = raw_text.splitlines()
    window = "\n".join(lines[max(0, line_no - 2):min(len(lines), line_no + 1)])
    m = re.search(rf"slop-ignore:\s*{re.escape(rule_id)}\s*--\s*(.+?)(?:\*/|-->|$)", window)
    if m and len(m.group(1).strip()) >= 24:
        return True
    if f'data-slop-ignore="{rule_id}"' in window:
        return True
    return False


def norm_font(name):
    return re.sub(r"[\s_-]+", "", name.strip().strip("\"'").lower())


class CardNestingParser(HTMLParser):
    """Detect nested cards inside cards while exempting inputs/buttons, void/self-closing tags, and [data-ui]."""
    CARD_WORD = re.compile(r"(?:^|-)card(?:--[\w-]+)?$", re.I)
    CONTAINER_WORD = re.compile(r"(?:grid|list|rail|row|wrap|deck|group|stack|container|section|scroller|track)", re.I)

    def __init__(self):
        super().__init__()
        self.stack = []
        self.in_ui_mock = 0
        self.hits = []

    def _is_card(self, tag, attrs_dict):
        if tag.lower() not in CARD_CONTAINER_TAGS:
            return False
        cls = attrs_dict.get("class") or attrs_dict.get("classname") or ""
        tokens = cls.split()
        has_card_cls = any(self.CARD_WORD.search(t) and not self.CONTAINER_WORD.search(t) for t in tokens)
        has_tw_card = (
            any(re.fullmatch(r"rounded-(?:md|lg|xl|2xl|3xl)", t) for t in tokens)
            and any(t == "border" or t.startswith("border-") or t.startswith("shadow-") for t in tokens)
            and any(re.fullmatch(r"p-[3-8]", t) for t in tokens)
        )
        return has_card_cls or has_tw_card

    def handle_startendtag(self, tag, attrs):
        ad = {k.lower(): (v or "") for k, v in attrs}
        card = self._is_card(tag, ad) and self.in_ui_mock == 0
        if card and any(c for _, c, _ in self.stack):
            self.hits.append(self.getpos()[0])

    def handle_starttag(self, tag, attrs):
        tl = tag.lower()
        ad = {k.lower(): (v or "") for k, v in attrs}
        is_mock = "data-ui" in ad or "app-frame" in ad.get("class", "")
        if tl in VOID_TAGS:
            return
        if is_mock:
            self.in_ui_mock += 1
        card = self._is_card(tl, ad) and self.in_ui_mock == 0
        if card and any(c for _, c, _ in self.stack):
            self.hits.append(self.getpos()[0])
        self.stack.append((tl, card, is_mock))

    def handle_endtag(self, tag):
        tl = tag.lower()
        for idx in range(len(self.stack) - 1, -1, -1):
            t, _, is_mock = self.stack[idx]
            if is_mock:
                self.in_ui_mock = max(0, self.in_ui_mock - 1)
            self.stack.pop()
            if t == tl:
                break


class NounInBoxParser(HTMLParser):
    """Detect 3+ sibling cards each stacking a decorative icon over a heading + blurb."""
    EXEMPT_TAGS = frozenset({"nav", "footer", "table"})
    INTERACTIVE_TAGS = frozenset({"button", "a"})
    ICON_CLS_RX = re.compile(r"\b(?:icon[-_]?(?:box|badge|wrap|circle|coin)|feature[-_]?icon)\b", re.I)
    CHART_CLS_RX = re.compile(r"\b(?:chart|sparkline|graph|plot)\b", re.I)
    GRID3_RX = re.compile(r"\b(?:(?:sm|md|lg|xl):)?grid-cols-3\b")
    BOX_BORDER_RX = re.compile(r"^border(?:-(?!0$|none$|[tblrxyse](?:-|$))\w+)?$")
    BOX_ROUNDED_RX = re.compile(r"^rounded(?:-(?!none$)\w+)?$")
    BOX_SHADOW_RX = re.compile(r"^shadow(?:-(?!none$)\w+)?$")

    def __init__(self):
        super().__init__()
        self.stack = []
        self.exempt_depth = 0
        self.hits = []

    def _is_card_candidate(self, tag, ad, parent_grid3):
        if tag not in CARD_CONTAINER_TAGS:
            return False
        cls = ad.get("class") or ad.get("classname") or ""
        toks = cls.split()
        has_card = any(re.search(r"(?:^|-)card(?:--[\w-]+)?$", t, re.I) for t in toks)
        has_box = (
            any(self.BOX_ROUNDED_RX.match(t) for t in toks)
            and any(self.BOX_BORDER_RX.match(t) or self.BOX_SHADOW_RX.match(t) for t in toks)
        )
        return has_card or has_box or parent_grid3

    def _is_sparkline_svg(self, ad, cls):
        if self.CHART_CLS_RX.search(cls):
            return True
        vb = ad.get("viewbox", "")
        m = re.match(r"\s*[\d.-]+\s+[\d.-]+\s+([\d.]+)\s+([\d.]+)", vb)
        if m:
            w, h = float(m.group(1)), float(m.group(2))
            if h > 0 and w > h * 2.0:
                return True
        return False

    def _record_icon_if_card(self, tl, ad, cls):
        if self.exempt_depth > 0:
            return
        if any(n["tag"] in self.INTERACTIVE_TAGS for n in self.stack):
            return
        card_anc = next((n for n in reversed(self.stack) if n["is_card"]), None)
        if card_anc is None:
            return
        if tl == "svg":
            if not self._is_sparkline_svg(ad, cls):
                card_anc["has_icon"] = True
        elif self.ICON_CLS_RX.search(cls):
            card_anc["has_icon"] = True

    def handle_startendtag(self, tag, attrs):
        tl = tag.lower()
        ad = {k.lower(): (v or "") for k, v in attrs}
        cls = ad.get("class") or ad.get("classname") or ""
        self._record_icon_if_card(tl, ad, cls)

    def handle_starttag(self, tag, attrs):
        tl = tag.lower()
        if tl in VOID_TAGS:
            return
        ad = {k.lower(): (v or "") for k, v in attrs}
        cls = ad.get("class") or ad.get("classname") or ""
        exempt = tl in self.EXEMPT_TAGS or "data-ui" in ad or "app-frame" in cls
        if exempt:
            self.exempt_depth += 1
        parent = self.stack[-1] if self.stack else None
        in_card = any(n["is_card"] for n in self.stack)
        is_grid3 = bool(self.GRID3_RX.search(cls))
        is_card = (
            self.exempt_depth == 0
            and not in_card
            and self._is_card_candidate(tl, ad, bool(parent and parent["is_grid3"]))
        )
        node = {
            "tag": tl, "line": self.getpos()[0], "exempt": exempt,
            "is_grid3": is_grid3, "is_card": is_card,
            "has_icon": False, "icon_before_heading": False, "has_heading": False, "has_p": False,
            "noun_cards": 0,
        }
        if self.exempt_depth == 0:
            self._record_icon_if_card(tl, ad, cls)
            card_anc = next((n for n in reversed(self.stack) if n["is_card"]), None)
            if card_anc is not None:
                if tl in {"h2", "h3", "h4"}:
                    if card_anc["has_icon"]:
                        card_anc["icon_before_heading"] = True
                    card_anc["has_heading"] = True
                elif tl == "p":
                    card_anc["has_p"] = True
        self.stack.append(node)

    def handle_endtag(self, tag):
        tl = tag.lower()
        if tl in VOID_TAGS or not any(n["tag"] == tl for n in self.stack):
            return
        for idx in range(len(self.stack) - 1, -1, -1):
            node = self.stack.pop()
            if node["exempt"]:
                self.exempt_depth = max(0, self.exempt_depth - 1)
            if node["noun_cards"] >= 3:
                self.hits.append((node["line"], node["noun_cards"]))
            if node["is_card"] and node["icon_before_heading"] and node["has_heading"] and node["has_p"] and self.stack:
                self.stack[-1]["noun_cards"] += 1
            if node["tag"] == tl:
                break


# --- Per-rule static helpers (decomposed from check_file) ---

def _check_gradients(clean, css_blocks, tags, add):
    for sel, body, pos in css_blocks:
        if re.search(r"(?:-webkit-)?background-clip\s*:\s*text\b", body) and "gradient(" in body:
            add("slop-ai-gradient-palette", "blocking", line_of(clean, pos),
                f"gradient text (`background-clip: text` + gradient) in `{sel}`")
        if "gradient(" in body and "repeating-" not in body and AI_PURPLE_HEX_RX.search(body):
            add("slop-ai-gradient-palette", "blocking", line_of(clean, pos),
                f"AI-slop purple/indigo hex inside gradient in `{sel}`")
    for tag, attr, pos in tags:
        if re.search(r"\b(?:logo|brand)\b", attr, re.I):
            continue
        for scope in exclusive_class_scopes(attr):
            toks = [t for t in scope.split() if not re.match(r"^(?:hover|focus|active|disabled|group-hover):", t)]
            joined = " ".join(toks)
            if "bg-clip-text" in toks and re.search(r"\bbg-(?:gradient-to|linear|radial|conic)", joined):
                add("slop-ai-gradient-palette", "blocking", line_of(clean, pos),
                    f"Tailwind gradient text (`bg-clip-text` + gradient) on <{tag}>")
            if TW_PURPLE_FROM_RX.search(joined) and TW_PURPLE_TO_RX.search(joined):
                add("slop-ai-gradient-palette", "blocking", line_of(clean, pos),
                    f"AI-slop purple/indigo-to-blue/pink/cyan gradient on <{tag}>")
            if tag.lower() in {"h1", "h2", "h3"} and re.search(r"\btext-(?:purple|violet|indigo)-\d+\b", joined):
                add("slop-ai-gradient-palette", "blocking", line_of(clean, pos),
                    f"Stock purple/indigo display heading on <{tag}>")


def _check_glow(clean, css_blocks, tags, add):
    for sel, body, pos in css_blocks:
        if ":focus" in sel:
            continue
        m = re.search(r"filter\s*:\s*blur\(\s*(\d+(?:\.\d+)?)px\s*\)", body)
        if m and float(m.group(1)) > 40 and re.search(r"position\s*:\s*(?:absolute|fixed)", body):
            add("slop-glow-halo", "advisory", line_of(clean, pos),
                f"Floating blurred glow orb (`blur({m.group(1)}px)`) in `{sel}`")
        if re.search(r"box-shadow\s*:\s*0(?:px)?\s+0(?:px)?\s+(?:[1-9]\d+)px\s+[^;]*(?:#[0-9a-f]{3,6}|rgba?\(|oklch\()", body, re.I):
            if not re.search(r"box-shadow\s*:\s*0(?:px)?\s+0(?:px)?\s+\d+px\s+rgba?\(\s*(?:0\s*,\s*0\s*,\s*0|255\s*,\s*255\s*,\s*255)", body):
                add("slop-glow-halo", "advisory", line_of(clean, pos),
                    f"Zero-offset chromatic glow `box-shadow` in `{sel}`")
    for tag, attr, pos in tags:
        for scope in exclusive_class_scopes(attr):
            toks = scope.split()
            joined = " ".join(toks)
            if any(t in ("absolute", "fixed") for t in toks) and re.search(r"\bblur-(?:2xl|3xl|\[(?:[4-9]\d|\d{3,})px\])\b", joined):
                add("slop-glow-halo", "advisory", line_of(clean, pos),
                    f"Floating decorative `blur-2xl/3xl` glow orb on <{tag}>")
            if re.search(r"\bshadow-(?:purple|violet|indigo|cyan|pink|fuchsia)-\d+\b", joined):
                add("slop-glow-halo", "advisory", line_of(clean, pos),
                    f"Chromatic colored drop-shadow glow on <{tag}>")


def _check_fonts(clean, css_blocks, surface, add):
    if surface == "mobile":
        return
    declared_display, declared_all = [], []
    for sel, body, pos in css_blocks:
        for fm in re.finditer(r"(--font-[a-z-]+|font-family)\s*:\s*([^;]+);", body):
            prop, val = fm.group(1), fm.group(2)
            first = norm_font(val.split(",")[0])
            if first and first not in {"sansserif", "serif", "monospace", "systemui", "uisansserif", "uimonospace", "inherit"} and not first.startswith("var("):
                declared_all.append((first, line_of(clean, pos + fm.start())))
                if any(k in prop for k in ("display", "heading", "title", "hero")) or re.search(r"\bh[1-3]\b|\.display\b|\.hero", sel):
                    declared_display.append((first, line_of(clean, pos + fm.start())))
    distinct_fonts = {f for f, _ in declared_all}
    non_mono_display = [f for f, _ in declared_display if f not in OVERUSED_FONTS]
    if len(distinct_fonts) > 3:
        add("slop-overused-font", "advisory", declared_all[0][1],
            f"{len(distinct_fonts)} distinct font families declared (cap: 3)")
    for f, ln in declared_display:
        if f in OVERUSED_FONTS:
            add("slop-overused-font", "advisory", ln,
                f"Monoculture display font `{f}` on heading/display role")
    if not non_mono_display:
        for m in re.finditer(r"fonts\.googleapis\.com/css2?\?[^\"'\s)]*family=([^&\"'\s)]+)", clean):
            fam_raw = m.group(1).split(":")[0].replace("+", " ")
            nf = norm_font(fam_raw)
            if nf in OVERUSED_FONTS and len(re.findall(r"family=", m.group(0))) == 1:
                add("slop-overused-font", "advisory", line_of(clean, m.start()),
                    f"Single monoculture Google Font `{fam_raw}` with no distinct display pairing")


def _check_swatches_glass(clean, css_blocks, tags, has_design_md, add):
    has_slate_dark = bool(re.search(r"\bbg-(?:slate|gray|zinc)-(?:900|950)\b", clean))
    m_ind = re.search(r"\b(?:bg|text|from|border|ring)-(?:indigo|violet|purple)-(?:500|600)\b", clean)
    if has_slate_dark and m_ind and not has_design_md:
        add("slop-pure-absolute-stock-swatch", "advisory", line_of(clean, m_ind.start()),
            "Stock Tailwind AI palette combo (`bg-slate/gray-950` + `indigo/violet/purple-500/600`)")
    has_slate_only = bool(re.search(r"(?<![:\w-])bg-slate-(?:900|950)\b", clean))
    m_blue = re.search(r"(?<![:\w-])(?:bg|text|from|border)-blue-(?:500|600)\b", clean)
    if has_slate_only and m_blue and not has_design_md:
        add("slop-pure-absolute-stock-swatch", "advisory", line_of(clean, m_blue.start()),
            "Default AI Slate + Electric Blue combo (`bg-slate-900/950` + `blue-500/600`)")
    if not has_design_md and re.search(r"#0f172a\b", clean, re.I):
        m_eb = re.search(r"#2563eb\b", clean, re.I)
        if m_eb:
            add("slop-pure-absolute-stock-swatch", "advisory", line_of(clean, m_eb.start()),
                "Default AI Slate + Electric Blue hex combo (`#0F172A` + `#2563EB`)")
    for sel, body, pos in css_blocks:
        if not sel.startswith(":root") and "@theme" not in sel:
            for m in re.finditer(r"(?:^|[\s;])(color|background(?:-color)?|border-color)\s*:\s*(#000000|#000|#ffffff|#fff)\b", body, re.I):
                add("slop-pure-absolute-stock-swatch", "advisory", line_of(clean, pos + m.start()),
                    f"Pure absolute `{m.group(2)}` outside token block in `{sel}` (use tinted OKLCH token)")
        if re.search(r"box-shadow\s*:\s*[4-9]px\s+[4-9]px\s+0(?:px)?\b", body):
            add("slop-glassmorphism-heavy-shadow", "advisory", line_of(clean, pos),
                f"Hard offset shadow (`>=4px 0` blur) in `{sel}`")
    glass_hits = []
    for tag, attr, pos in tags:
        if tag.lower() in {"header", "nav", "dialog"} or re.search(r"\b(?:modal|dialog|popover|dropdown|menu|toast|nav|header)\b", attr, re.I):
            continue
        for scope in exclusive_class_scopes(attr):
            if re.search(r"\bbackdrop-blur", scope) and re.search(r"\bbg-(?:white|black|slate-900|slate-950|gray-900|zinc-900)/[1-8]\d\b", scope):
                glass_hits.append((tag, line_of(clean, pos)))
            if re.search(r"\bshadow-(?:xl|2xl)\b", scope) and re.search(r"\b(?:card|tile|feature|plan|rounded-(?:lg|xl|2xl))\b", attr, re.I):
                add("slop-glassmorphism-heavy-shadow", "advisory", line_of(clean, pos),
                    f"Heavy drop shadow (`shadow-xl/2xl`) on flat card <{tag}> (prefer tonal shift or subtle hairline)")
    if len(glass_hits) >= 2:
        add("slop-glassmorphism-heavy-shadow", "advisory", glass_hits[0][1],
            f"Glassmorphism spam (`backdrop-blur` + translucent fill on {len(glass_hits)} non-overlay elements)")


def _check_copy_metrics(raw, clean, prose, brand, add):
    brand_words = set(re.findall(r"[a-z]+", brand.lower())) if brand else set()
    raw_lines = raw.splitlines()
    for m in FAKE_AVATAR_RX.finditer(clean):
        add("slop-fake-metrics-cast", "blocking", line_of(clean, m.start()),
            f"Fake-human avatar service `{m.group(0)}`")
    if not prose:
        return
    for m in BUZZWORD_RX.finditer(prose):
        word = m.group(0).lower()
        ctx = prose[max(0, m.start() - 10):min(len(prose), m.end() + 30)]
        if any(rx.search(ctx) for rx in LITERAL_TRADE_EXEMPT_RX):
            continue
        if word in brand_words:
            add("slop-banned-copy-cliches", "advisory", line_of(prose, m.start()),
                f"Buzzword `{m.group(0)}` matches client brand name (review context)")
            continue
        add("slop-banned-copy-cliches", "blocking", line_of(prose, m.start()),
            f"Banned AI marketing buzzword `{m.group(0)}`")
    for m in STOCK_PHRASE_RX.finditer(prose):
        add("slop-banned-copy-cliches", "blocking", line_of(prose, m.start()),
            f"Banned AI stock phrase / template residue `{m.group(0).strip()}`")
    for m in FAKE_METRIC_RX.finditer(prose):
        ln = line_of(prose, m.start())
        window = "\n".join(raw_lines[max(0, ln - 2):min(len(raw_lines), ln + 1)]) if raw_lines else ""
        if 'data-verified="brief"' in window or "verified: brief" in window:
            continue
        add("slop-fake-metrics-cast", "blocking", ln,
            f"Unsourced fabricated SaaS proof metric `{m.group(0).strip()}` (remove or tag `data-verified=\"brief\"`)")
    for m in PLACEHOLDER_CAST_RX.finditer(prose):
        add("slop-fake-metrics-cast", "blocking", line_of(prose, m.start()),
            f"Placeholder cast name `{m.group(0)}`")
    for hm in re.finditer(r"<(?:title|h1)\b[^>]*>(.*?)</(?:title|h1)>", clean, re.I | re.S):
        cm = AI_COMPANY_CAST_RX.search(hm.group(1))
        if cm and cm.group(1).lower() not in brand_words:
            add("slop-fake-metrics-cast", "blocking", line_of(clean, hm.start()),
                f"Overused AI placeholder company name `{cm.group(1)}` in heading/title")


def _check_eyebrow_emoji(clean, ext, is_emoji_file, add):
    if ext not in MARKUP_EXTS:
        return
    kicker_rx = re.compile(
        r"<(p|span|div|small)\b([^>]*)>([^<]{1,65})</\1>\s*(?:<hr\b[^>]*/?>\s*)?<h[1-3]\b",
        re.I | re.S,
    )
    for m in kicker_rx.finditer(clean):
        attr, text_inner = m.group(2), m.group(3).strip()
        if not text_inner or len(text_inner.split()) > 7:
            continue
        if re.search(r"\b(?:breadcrumb|logo|wordmark|brand|date|byline|status)\b", attr, re.I):
            continue
        has_cls = bool(re.search(r"\b(?:eyebrow|kicker|overline|superhead|strapline|pre-?title|section-?label|tagline)\b", attr, re.I))
        letters = re.sub(r"[^A-Za-z]", "", text_inner)
        sig_count = sum([
            bool(re.search(r"\buppercase\b", attr)) or (bool(letters) and sum(1 for c in letters if c.isupper()) >= max(3, int(len(letters) * 0.7))),
            bool(re.search(r"\btracking-(?:wider|widest)\b", attr)),
            bool(re.search(r"\btext-(?:xs|sm)\b", attr)),
            bool(re.search(r"\brounded-full\b", attr) and re.search(r"\b(?:bg-|border)\b", attr)),
        ])
        generic_ann = bool(re.fullmatch(r"(?:features?|benefits?|introducing|new|how it works?|our (?:process|story|work|team)|why us|pricing|faq|testimonials?|trusted by|about us|services?|solutions?)", text_inner, re.I))
        if has_cls or sig_count >= 2 or generic_ann:
            add("slop-eyebrow-kicker-spam", "blocking", line_of(clean, m.start()),
                f"Eyebrow/kicker spam `{text_inner}` above heading")
    if is_emoji_file:
        return
    for m in re.finditer(r"<(h[1-6]|button|a|label|th|summary|dt|span|div)\b([^>]*)>([^<]{1,80})</\1>", clean, re.I):
        tag, attr, inner = m.group(1).lower(), m.group(2), m.group(3).strip()
        em = EMOJI_RX.search(inner)
        if em and em.group(0) not in SAFE_SYMBOLS:
            if tag in {"h1", "h2", "h3", "h4", "h5", "h6", "button", "a", "label", "th", "summary", "dt"} or len(inner) <= 4 or re.search(r"\b(?:icon|card|step|tier|feature|badge|avatar)\b", attr, re.I):
                add("slop-emoji-as-icon", "blocking", line_of(clean, m.start()),
                    f"Emoji `{em.group(0)}` used as UI chrome/icon inside <{tag}> (use a real vector icon)")
    for m in re.finditer(r'\b(?:placeholder|icon|leadingIcon)\s*=\s*["\'{]([^"\'}]{1,60})["\'}]', clean):
        em = EMOJI_RX.search(m.group(1))
        if em and em.group(0) not in SAFE_SYMBOLS:
            add("slop-emoji-as-icon", "blocking", line_of(clean, m.start()),
                f"Emoji `{em.group(0)}` inside UI attribute `{m.group(0)[:36]}`")


def _check_cards_side_stripe(clean, ext, css_blocks, tags, add):
    if ext in MARKUP_EXTS:
        parser = CardNestingParser()
        parser.feed(clean)
        for ln in parser.hits:
            add("slop-nested-cards-side-stripe", "blocking", ln,
                "Card nested inside another card (flatten hierarchy with hairlines or tonal wells)")
    for tag, attr, pos in tags:
        if tag.lower() in {"blockquote", "pre", "code", "nav", "table", "tr", "td"}:
            continue
        for scope in exclusive_class_scopes(attr):
            toks = [t for t in scope.split() if not re.match(r"^(?:hover|focus|active|aria-|data-):", t)]
            joined = " ".join(toks)
            if "animate-spin" in toks:
                continue
            if re.search(r"\bborder-[lrse]-[2-9]\b", joined) and re.search(r"\bborder-(?:red|orange|amber|yellow|green|emerald|teal|cyan|sky|blue|indigo|violet|purple|fuchsia|pink|rose)-\d+\b", joined) and re.search(r"\brounded(?:-(?:sm|md|lg|xl|2xl|3xl))?\b", joined) and "rounded-none" not in toks:
                add("slop-nested-cards-side-stripe", "blocking", line_of(clean, pos),
                    f"Colored side-stripe accent border on rounded <{tag}>")
    for sel, body, pos in css_blocks:
        if re.search(r"blockquote|pre|code|nav|table|:hover|:focus|:active|\.active|\.selected|aria-current", sel, re.I):
            continue
        if re.search(r"border-(?:left|right|inline-start|inline-end)(?:-width)?\s*:\s*(?:[2-9]|\d{2,})px\s+solid\s+(?!transparent|currentColor|inherit)", body, re.I) and re.search(r"border-radius\s*:\s*(?:[4-9]|\d{2,})px", body, re.I):
            add("slop-nested-cards-side-stripe", "blocking", line_of(clean, pos),
                f"Colored side-stripe border on rounded card in `{sel}`")


def _check_noun_box_and_tilt(clean, ext, css_blocks, tags, add):
    tactile_3d_rx = re.compile(r'data-tactile\s*=\s*["\']?3d["\']?|preserve-3d', re.I)
    preserve3d_targets = set()
    for sel, body, _ in css_blocks:
        if re.search(r"transform-style\s*:\s*preserve-3d\b", body, re.I):
            for sub in sel.split(","):
                target = re.split(r"[\s>+~]+", sub.strip())[-1] if sub.strip() else ""
                if target:
                    preserve3d_targets.add(target.lower())
    if ext in MARKUP_EXTS:
        np = NounInBoxParser()
        np.feed(clean)
        for ln, cnt in np.hits:
            add("slop-noun-in-a-box-grid", "advisory", ln,
                f"Noun-in-a-box grid ({cnt} sibling cards stacking decorative icons over headings + blurbs; use hairline rows or interactive switcher)")
        for tag, attr, pos in tags:
            tl = tag.lower()
            if tl not in {"h1", "h2", "h3", "h4", "div", "article", "section", "blockquote", "p", "span"}:
                continue
            if re.search(r"\b(?:icon|chevron|caret|arrow|spinner|lucide|close)\b", attr, re.I):
                continue
            if tactile_3d_rx.search(attr):
                continue
            for scope in exclusive_class_scopes(attr):
                resting = [t for t in scope.split() if ":" not in t]
                if any(f".{t.lower()}" in preserve3d_targets for t in resting):
                    continue
                m_rot = next(
                    (t for t in resting if re.fullmatch(r"-?rotate-(?:1|2|3|6|12|\[-?(?:[1-9]|1[0-5])(?:\.\d+)?deg\])", t)),
                    None,
                )
                if m_rot and (tl in {"h1", "h2", "h3", "h4", "blockquote"} or re.search(r"\b(?:card|title|heading|hero|badge|pill|quote|callout)\b", attr, re.I)):
                    add("slop-tilted-text-gimmick", "advisory", line_of(clean, pos),
                        f"Tilted text/card gimmick (`{m_rot}`) on <{tag}> hurts 2-second scannability")
    for sel, body, pos in css_blocks:
        if re.search(r"transform-style\s*:\s*preserve-3d\b", body, re.I):
            continue
        m_css_rot = re.search(r"transform\s*:[^;]*rotate\(\s*(-?(?:[1-9]|1[0-5])(?:\.\d+)?deg)\s*\)", body, re.I)
        if not m_css_rot:
            continue
        for sub in sel.split(","):
            if re.search(r":hover|:focus|:active", sub, re.I) or tactile_3d_rx.search(sub):
                continue
            target = re.split(r"[\s>+~]+", sub.strip())[-1] if sub.strip() else ""
            if not target or target.lower() in preserve3d_targets or re.search(r"svg|icon|chevron|caret|arrow|spinner|close", target, re.I):
                continue
            if re.search(r"\b(?:h[1-4]|title|heading|card|hero|badge|pill|quote|callout)\b", target, re.I):
                add("slop-tilted-text-gimmick", "advisory", line_of(clean, pos),
                    f"Tilted text/card gimmick (`rotate({m_css_rot.group(1)})`) in `{sub.strip()}` hurts 2-second scannability")
                break


def _check_assets_hex(clean, prose, rel, tags, has_design_md, design_allowed_hex, add):
    for tag, attr, pos in tags:
        if tag.lower() == "img":
            has_src = bool(re.search(r"\b(?:src|srcset|ngSrc|data-src)\s*=\s*(?:\{[^}]+\}|\"[^\"]+\"|'[^']+')|\{\.\.\.|\{src\}", attr, re.I))
            empty_src = bool(re.search(r"\bsrc\s*=\s*(?:\"\"|''|\"#\"|'#')", attr, re.I))
            if not has_src or empty_src:
                add("slop-placeholder-assets-contacts", "blocking", line_of(clean, pos),
                    "<img> missing or empty `src` attribute")
    for m in PLACEHOLDER_IMG_RX.finditer(clean):
        add("slop-placeholder-assets-contacts", "blocking", line_of(clean, m.start()),
            f"Placeholder image service `{m.group(0)}`")
    for m in BROWSER_CHROME_RX.finditer(clean):
        add("slop-placeholder-assets-contacts", "blocking", line_of(clean, m.start()),
            f"Hand-drawn OS/browser window chrome (`{m.group(0)}`)")
    if prose:
        for m in FAKE_PHONE_RX.finditer(prose):
            add("slop-placeholder-assets-contacts", "blocking", line_of(prose, m.start()),
                f"Fake placeholder phone number `{m.group(0)}`")
    if not re.search(r"(?:tokens?|theme|palette|tailwind\.config)", rel, re.I):
        stripped = re.sub(r":root\s*\{[^}]*\}", _blank_preserve_newlines, clean, flags=re.S)
        stripped = re.sub(r"@theme\s*\{[^}]*\}", _blank_preserve_newlines, stripped, flags=re.S)
        stripped = re.sub(r"<svg\b[^>]*>.*?</svg>", _blank_preserve_newlines, stripped, flags=re.I | re.S)
        raw_hexes = {}
        for m in re.finditer(r"#[0-9a-fA-F]{6}\b", stripped):
            hx = m.group(0).lower()
            if has_design_md and hx in design_allowed_hex:
                continue
            raw_hexes.setdefault(hx, line_of(stripped, m.start()))
        if len(raw_hexes) >= 6:
            add("slop-token-drift-hex-sprawl", "advisory", min(raw_hexes.values()),
                f"{len(raw_hexes)} distinct un-tokenized raw hex literals outside `:root`/tokens (centralize in `DESIGN.md` / `:root`)")


def _check_motion_a11y(clean, rel, css_blocks, tags, project_ctx, add):
    for m in re.finditer(r"\b(?:transition(?:-property)?\s*:\s*all\b|transition-all\b)", clean):
        add("slop-motion-bounce-pulse", "blocking", line_of(clean, m.start()),
            "`transition: all` / `transition-all` thrashes layout (transition `transform` / `opacity` / `color` explicitly)")
    for m in re.finditer(r"\banimate-bounce\b|animation(?:-name)?\s*:[^;{}]*(?:bounce|elastic|wobble|jiggle)", clean, re.I):
        add("slop-motion-bounce-pulse", "advisory", line_of(clean, m.start()),
            f"Bouncy/elastic UI animation (`{m.group(0).strip()}`)")
    for m in re.finditer(r"cubic-bezier\(\s*([-\d.]+)\s*,\s*([-\d.]+)\s*,\s*([-\d.]+)\s*,\s*([-\d.]+)\s*\)", clean):
        y1, y2 = float(m.group(2)), float(m.group(4))
        if y1 < -0.05 or y1 > 1.05 or y2 < -0.05 or y2 > 1.05:
            add("slop-motion-bounce-pulse", "advisory", line_of(clean, m.start()),
                f"Overshoot `cubic-bezier({m.group(1)}, {m.group(2)}, {m.group(3)}, {m.group(4)})`")
    for tag, attr, pos in tags:
        if re.search(r'role\s*=\s*["\']status["\']|aria-live\s*=|skeleton|placeholder', attr, re.I):
            continue
        for scope in exclusive_class_scopes(attr):
            toks = scope.split()
            if any(t in ("animate-pulse", "animate-ping") for t in toks) and "rounded-full" in toks:
                if any(re.fullmatch(r"[wh]-(?:1|1\.5|2|2\.5|3|4)", t) for t in toks):
                    add("slop-motion-bounce-pulse", "advisory", line_of(clean, pos),
                        f"Decorative pulsing status dot on <{tag}> (omit or add `role=\"status\"` for live telemetry)")
    if re.search(r"@keyframes\b|\banimate-(?!none\b)[a-z-]+", clean):
        project_ctx["has_motion"].append((rel, 1))
    if re.search(r"prefers-reduced-motion|motion-reduce:|motion-safe:", clean):
        project_ctx["has_reduced_motion"] = True

    for sel, body, pos in css_blocks:
        if re.search(r"outline\s*:\s*(?:none|0)\b", body) and not re.search(r"box-shadow|border|ring", body):
            add("slop-a11y-focus-overflow-static", "advisory", line_of(clean, pos),
                f"`outline: none` without replacement focus ring in `{sel}` (also enforced by `a11y_check`)")
        if re.search(r"(?:^|,)\s*(?:html|body)\b", sel) and re.search(r"overflow-x\s*:\s*hidden\b", body):
            add("slop-a11y-focus-overflow-static", "advisory", line_of(clean, pos),
                f"`overflow-x: hidden` on `{sel}` breaks sticky positioning (also checked by `ui_baseline_check`)")
        if re.search(r"(?:min-)?width\s*:\s*100vw\b", body) and "calc(" not in body:
            add("slop-a11y-focus-overflow-static", "blocking", line_of(clean, pos),
                f"`width: 100vw` in `{sel}` causes horizontal scrollbar overflow (use `100%`)")
        if re.search(r"\bhero\b", sel, re.I) and re.search(r"(?:min-)?height\s*:\s*\d+vh\b", body):
            add("slop-a11y-focus-overflow-static", "blocking", line_of(clean, pos),
                f"Hero `{sel}` uses unstable `vh` (use `svh` or `dvh`)")
        if re.search(r"\b(?:reveal|fade-in|aos|in-view|appear|stagger)\b", sel, re.I) and not re.search(r"\.js\b|data-js|starting-style|tooltip|popover|modal|dialog|menu|hover|focus", sel, re.I):
            if re.search(r"opacity\s*:\s*0(?:\s*;|$)", body) and "animation" not in body:
                add("slop-a11y-focus-overflow-static", "blocking", line_of(clean, pos),
                    f"Reveal trap: `{sel}` sets `opacity: 0` at rest without `.js` / `@starting-style` guard")
    for tag, attr, pos in tags:
        if tag.lower() in {"html", "body"} and re.search(r"\boverflow-x-hidden\b", attr):
            add("slop-a11y-focus-overflow-static", "advisory", line_of(clean, pos),
                f"`overflow-x-hidden` on <{tag}> breaks sticky positioning (also checked by `ui_baseline_check`)")


def _check_gray_on_color(clean, ext, tags, add):
    if ext not in MARKUP_EXTS:
        return
    gray_text_rx = re.compile(r"^text-(?:gray|slate|zinc|neutral|stone)-(?:100|200|300|400|500|600)$")
    solid_bg_rx = re.compile(r"^bg-(?:red|orange|amber|yellow|lime|green|emerald|teal|cyan|sky|blue|indigo|violet|purple|fuchsia|pink|rose)-(?:200|300|400|500|600|700|800|900|950)$")
    for tag, attr, pos in tags:
        for scope in exclusive_class_scopes(attr):
            resting = [t for t in scope.split() if ":" not in t]
            g_tok = next((t for t in resting if gray_text_rx.match(t)), None)
            b_tok = next((t for t in resting if solid_bg_rx.match(t)), None)
            if g_tok and b_tok:
                add("slop-gray-on-color", "blocking", line_of(clean, pos),
                    f"Gray text `{g_tok}` on solid chromatic fill `{b_tok}` on <{tag}>")


def _check_native(clean, rel, is_rn, is_swift, add):
    if is_rn:
        for m in re.finditer(r"<ScrollView\b(?![^>]*\bhorizontal\b)[^>]*>[\s\S]{0,1200}\.map\s*\(", clean):
            if not re.search(r"\b(?:FlatList|FlashList|SectionList|LegendList)\b", clean):
                add("slop-native-web-antipatterns", "blocking", line_of(clean, m.start()),
                    "Unvirtualized `<ScrollView>` + `.map()` in React Native (use `FlashList` or `FlatList`)")
        if re.search(r"(?:Screen\.tsx$|/(?:app|screens)/[^/]+\.tsx$)", rel) and re.search(r"<(?:View|ScrollView)\b", clean):
            if not re.search(r"\b(?:SafeAreaView|useSafeAreaInsets|SafeAreaProvider|contentInsetAdjustmentBehavior)\b", clean):
                add("slop-native-web-antipatterns", "blocking", 1,
                    "React Native screen root lacks safe-area handling (`SafeAreaView`, `useSafeAreaInsets`, or `contentInsetAdjustmentBehavior`)")
        for m in re.finditer(r"\b(?:onMouseEnter|onMouseLeave)\b|cursor\s*:\s*['\"]pointer['\"]|\bhover:[a-z0-9-]+", clean):
            if "active:" not in clean and "Pressable" not in clean:
                add("slop-native-web-antipatterns", "blocking", line_of(clean, m.start()),
                    f"Web hover/pointer affordance `{m.group(0)}` in React Native without touch press state")
        for m in re.finditer(r"\bwidth\s*:\s*([3-9]\d{2}|[1-9]\d{3,})\b", clean):
            if int(m.group(1)) >= 360 and "maxWidth" not in clean[max(0, m.start() - 20):m.end()]:
                add("slop-native-web-antipatterns", "advisory", line_of(clean, m.start()),
                    f"Hardcoded pixel `width: {m.group(1)}` in React Native (use `'100%'`, `flex: 1`, or `useWindowDimensions`)")
    if is_swift:
        for m in re.finditer(r"ScrollView[\s\S]{0,200}VStack[\s\S]{0,200}ForEach\b", clean):
            add("slop-native-web-antipatterns", "blocking", line_of(clean, m.start()),
                "SwiftUI `ScrollView` + eager `VStack` + `ForEach` (use `LazyVStack` or `List`)")
        for m in re.finditer(r"\.font\(\s*\.system\(\s*size\s*:\s*\d+", clean):
            add("slop-native-web-antipatterns", "advisory", line_of(clean, m.start()),
                "SwiftUI hardcoded `.font(.system(size: ...))` breaks Dynamic Type (use semantic text styles or `@ScaledMetric`)")


def _check_cadence_svg(clean, ext, prose, surface, add):
    if ext not in MARKUP_EXTS:
        return
    learn_more_hits = []
    for m in re.finditer(r"<(a|button)\b[^>]*>([^<]{1,80})</\1>", clean, re.I):
        txt = m.group(2).strip()
        if re.search(r"(?:→|->|›|»|⟶)\s*$", txt):
            tier = "blocking" if surface == "landing" else "advisory"
            add("slop-copy-cadence-punctuation", tier, line_of(clean, m.start()),
                f"Glued arrow in <{m.group(1)}> label `{txt}` (use clean verb + object)")
        if re.fullmatch(r"(?:learn more|read more|find out more|click here|see more)", txt, re.I):
            learn_more_hits.append(line_of(clean, m.start()))
    if len(learn_more_hits) >= 2:
        add("slop-copy-cadence-punctuation", "blocking" if surface == "landing" else "advisory",
            learn_more_hits[0], f"Generic link label (`Learn more`/`Read more`) repeated {len(learn_more_hits)} times")
    for m in re.finditer(r"<(?:p|span|div|li)\b[^>]*>([^<]{4,140})</(?:p|span|div|li)>", clean, re.I):
        if len(re.findall(r"\s[·•]\s", m.group(1))) >= 2:
            add("slop-copy-cadence-punctuation", "advisory", line_of(clean, m.start()),
                f"Multi-dot meta string `{m.group(1).strip()[:50]}`")
    if prose:
        em_count = prose.count("—")
        if em_count >= 8 and len(prose) <= em_count * 500:
            add("slop-copy-cadence-punctuation", "advisory", 1,
                f"Em-dash saturation ({em_count} em-dashes in {len(prose)} chars)")
        rebuttals = re.findall(r"\bNot an? [a-z][^.!?]{1,40}[.!]\s+[A-Z][^.!?]{1,60}[.!]", prose)
        if len(rebuttals) >= 3:
            add("slop-copy-cadence-punctuation", "advisory", 1,
                f"Aphoristic rebuttal cadence repeated {len(rebuttals)} times")
    for m in re.finditer(r"<svg\b([^>]*)>(.*?)</svg>", clean, re.I | re.S):
        attrs, inner = m.group(1), m.group(2)
        is_schematic_diagram = (
            bool(re.search(r"\bdata-(?:diagram|spatial)\b", attrs, re.I))
            or (
                bool(re.search(r"<(?:line|path)\b", inner, re.I))
                and bool(re.search(r"""\btabindex\s*=|\brole\s*=\s*(?:["']button["']|\{\s*["']button["']\s*\})|<a\b""", inner, re.I))
            )
        )
        if is_schematic_diagram:
            continue
        vb = re.search(r'viewBox\s*=\s*["\']\s*[\d.-]+\s+[\d.-]+\s+([\d.]+)\s+([\d.]+)', attrs)
        w = float(vb.group(1)) if vb else float((re.search(r'\bwidth\s*=\s*["\'](\d+)', attrs) or [None, "0"])[1])
        h = float(vb.group(2)) if vb else float((re.search(r'\bheight\s*=\s*["\'](\d+)', attrs) or [None, "0"])[1])
        if w >= 200 and h >= 200 and "<pattern" not in inner.lower():
            no_defs = re.sub(r"<defs\b[^>]*>.*?</defs>", "", inner, flags=re.I | re.S)
            rects = re.findall(r"<rect\b[^>]*>", no_defs, re.I)
            other_prims = re.findall(r"<(?:circle|ellipse|polygon)\b[^>]*>", no_defs, re.I)
            total_prims = len(rects) + len(other_prims)
            fills = {f.lower() for f in re.findall(r'\bfill\s*=\s*["\']([^"\']+)["\']', no_defs) if f.lower() not in ("none", "currentcolor", "transparent")}
            rect_widths = [float(rw) for r in rects for rw in re.findall(r'\bwidth\s*=\s*["\']([\d.]+)', r)]
            is_bar_chart = (
                len(rects) >= total_prims * 0.5
                and len(other_prims) < total_prims * 0.25
                and len(rect_widths) >= 3
                and (max(rect_widths) - min(rect_widths)) <= 1.5
            )
            if total_prims >= 8 and len(fills) >= 3 and not is_bar_chart:
                add("slop-copy-cadence-punctuation", "advisory", line_of(clean, m.start()),
                    f"Shape-assembled inline SVG illustration ({total_prims} primitives, {len(fills)} fills)")


def check_file(path, cfg, touched, project_ctx):
    findings = []
    rel = str(path.relative_to(cfg["root"])) if cfg["root"] and str(path).startswith(str(cfg["root"])) else str(path)
    try:
        size = path.stat().st_size
    except OSError:
        return findings
    if size > MAX_FILE_BYTES:
        findings.append({
            "rule": "file-too-large",
            "tier": "advisory",
            "file": rel,
            "line": 1,
            "message": f"over {MAX_FILE_BYTES // 1_000_000} MB ({size} bytes) — NOT scanned",
        })
        return findings

    raw = path.read_text(encoding="utf-8", errors="replace")
    ext = path.suffix.lower()
    clean = strip_comments_preserve_lines(raw, ext)
    enabled = cfg["enabled"]

    def add(rule_id, tier, line_no, msg):
        if enabled and rule_id not in enabled:
            return
        if touched is not None and line_no > 0 and line_no not in touched:
            return
        if is_ignored_inline(raw, line_no, rule_id, tier):
            return
        findings.append({"rule": rule_id, "tier": tier, "file": rel, "line": line_no, "message": msg})

    is_rn = ext in {".tsx", ".jsx", ".ts", ".js"} and bool(re.search(r"""from\s+['"](?:react-native|expo(?:-|/|$))""", clean))
    is_swift = ext == ".swift" and "SwiftUI" in clean
    is_emoji_file = bool(re.search(r"(?:emoji[-_]?picker|reaction[-_]?(?:bar|picker)|chat[-_]?message)", rel, re.I))
    css_blocks = extract_css_blocks(clean, ext)
    tags = extract_opening_tags(clean) if ext in MARKUP_EXTS else []
    prose = strip_visible_prose(raw, ext) if ext in MARKUP_EXTS else ""

    _check_gradients(clean, css_blocks, tags, add)
    _check_glow(clean, css_blocks, tags, add)
    _check_fonts(clean, css_blocks, cfg["surface"], add)
    _check_swatches_glass(clean, css_blocks, tags, cfg["has_design_md"], add)
    _check_copy_metrics(raw, clean, prose, cfg["brand"], add)
    _check_eyebrow_emoji(clean, ext, is_emoji_file, add)
    _check_cards_side_stripe(clean, ext, css_blocks, tags, add)
    _check_noun_box_and_tilt(clean, ext, css_blocks, tags, add)
    _check_assets_hex(clean, prose, rel, tags, cfg["has_design_md"], cfg["design_allowed_hex"], add)
    _check_motion_a11y(clean, rel, css_blocks, tags, project_ctx, add)
    _check_gray_on_color(clean, ext, tags, add)
    _check_native(clean, rel, is_rn, is_swift, add)
    _check_cadence_svg(clean, ext, prose, cfg["surface"], add)
    return findings


def _project_has_reduced_motion(root):
    for ext in ("*.css", "*.scss"):
        for f in root.rglob(ext):
            if TEST_PATH_RX.search(str(f).replace("\\", "/")):
                continue
            try:
                if f.stat().st_size <= MAX_FILE_BYTES and "prefers-reduced-motion" in f.read_text(errors="replace"):
                    return True
            except OSError:
                continue
    return False


# --- Optional Pure-Python Stdlib Chrome CDP Client (5 Live-DOM Rules) ---

def find_chrome():
    for c in CHROME_CANDIDATES:
        if c and os.path.isfile(c) and os.access(c, os.X_OK):
            return c
    return None


def validate_loopback_url(url):
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise ValueError(f"--url scheme must be http or https (got {parsed.scheme!r})")
    host = (parsed.hostname or "").lower()
    if host not in LOOPBACK_HOSTS:
        raise ValueError(f"--url host must be loopback (127.0.0.1, localhost, or ::1; got {host!r})")
    return url


class SimpleCDP:
    """RFC 6455 stdlib WebSocket client (loopback-only, bounded frames, fragmented reassembly)."""

    def __init__(self, ws_url, deadline=None):
        parsed = urllib.parse.urlparse(ws_url)
        host = (parsed.hostname or "").lower()
        if parsed.scheme != "ws" or host not in LOOPBACK_HOSTS or not parsed.port:
            raise RuntimeError(f"Refusing non-loopback CDP WebSocket URL: {ws_url}")
        self.deadline = deadline or (time.monotonic() + CDP_DEADLINE_SECS)
        self.sock = socket.create_connection((host, parsed.port), timeout=10)
        key = base64.b64encode(os.urandom(16)).decode()
        path = parsed.path + (f"?{parsed.query}" if parsed.query else "")
        req = (
            f"GET {path} HTTP/1.1\r\n"
            f"Host: {host}:{parsed.port}\r\n"
            f"Upgrade: websocket\r\n"
            f"Connection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\n"
            f"Sec-WebSocket-Version: 13\r\n\r\n"
        )
        self.sock.sendall(req.encode())
        buf = b""
        while b"\r\n\r\n" not in buf:
            self._check_deadline()
            chunk = self.sock.recv(4096)
            if not chunk:
                raise RuntimeError("CDP WebSocket handshake closed")
            buf += chunk
            if len(buf) > 65536:
                raise RuntimeError("CDP handshake response exceeded 64 KB")
        if b"101 " not in buf.split(b"\r\n", 1)[0]:
            raise RuntimeError("CDP WebSocket handshake failed")
        self._extra = buf.split(b"\r\n\r\n", 1)[1]
        self._id = 0
        self.events = []

    def _check_deadline(self):
        rem = self.deadline - time.monotonic()
        if rem <= 0:
            raise TimeoutError("CDP operation exceeded wall-clock deadline")
        self.sock.settimeout(min(5.0, rem))

    def _recv_exact(self, n):
        while len(self._extra) < n:
            self._check_deadline()
            chunk = self.sock.recv(65536)
            if not chunk:
                raise RuntimeError("CDP socket closed")
            self._extra += chunk
        out, self._extra = self._extra[:n], self._extra[n:]
        return out

    def _send_text(self, payload):
        data = payload.encode("utf-8")
        mask = os.urandom(4)
        header = bytearray([0x81])
        n = len(data)
        if n < 126:
            header.append(0x80 | n)
        elif n < 65536:
            header.append(0x80 | 126)
            header.extend(struct.pack("!H", n))
        else:
            header.append(0x80 | 127)
            header.extend(struct.pack("!Q", n))
        header.extend(mask)
        masked = bytes(b ^ mask[i % 4] for i, b in enumerate(data))
        self.sock.sendall(bytes(header) + masked)

    def _recv_message(self):
        chunks = []
        total = 0
        while True:
            b1, b2 = self._recv_exact(2)
            fin = bool(b1 & 0x80)
            opcode = b1 & 0x0F
            masked = bool(b2 & 0x80)
            length = b2 & 0x7F
            if length == 126:
                length = struct.unpack("!H", self._recv_exact(2))[0]
            elif length == 127:
                length = struct.unpack("!Q", self._recv_exact(8))[0]
            if length > MAX_CDP_PAYLOAD or total + length > MAX_CDP_PAYLOAD:
                raise RuntimeError(f"CDP frame exceeded {MAX_CDP_PAYLOAD} byte cap")
            mask_key = self._recv_exact(4) if masked else None
            payload = self._recv_exact(length)
            if mask_key:
                payload = bytes(b ^ mask_key[i % 4] for i, b in enumerate(payload))
            if opcode == 0x8:
                raise RuntimeError("CDP closed")
            if opcode == 0x9:
                self.sock.sendall(bytes([0x8A, 0x80]) + b"\x00\x00\x00\x00")
                continue
            if opcode == 0xA:
                continue
            if opcode in (0x1, 0x0):
                chunks.append(payload)
                total += len(payload)
                if fin:
                    return b"".join(chunks).decode("utf-8", errors="replace")

    def call(self, method, params=None):
        self._id += 1
        cid = self._id
        self._send_text(json.dumps({"id": cid, "method": method, "params": params or {}}))
        while True:
            msg = json.loads(self._recv_message())
            if msg.get("id") == cid:
                if "error" in msg:
                    raise RuntimeError(f"CDP {method}: {msg['error']}")
                return msg.get("result", {})
            if "method" in msg:
                self.events.append(msg)

    def close(self):
        if self.sock.fileno() != -1:
            self.sock.close()


CDP_AUDIT_JS = r"""(() => {
  const cv = document.createElement("canvas");
  cv.width = 1; cv.height = 1;
  const ctx = cv.getContext("2d", { willReadFrequently: true });
  const toRGBA = (cssColor) => {
    if (!cssColor || cssColor === "transparent") return [0, 0, 0, 0];
    ctx.clearRect(0, 0, 1, 1);
    ctx.fillStyle = "#000000";
    ctx.fillStyle = cssColor;
    ctx.fillRect(0, 0, 1, 1);
    const d = ctx.getImageData(0, 0, 1, 1).data;
    return [d[0], d[1], d[2], d[3] / 255];
  };
  const lum = ([r, g, b]) => {
    const lin = c => { c /= 255; return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4; };
    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b);
  };
  const ratio = (c1, c2) => {
    const l1 = lum(c1), l2 = lum(c2);
    return (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
  };
  const isDarkScheme = (getComputedStyle(document.documentElement).colorScheme || "").includes("dark");
  const defaultCanvas = isDarkScheme ? [18, 18, 18, 1] : [255, 255, 255, 1];
  const resolveBg = (el) => {
    let cur = el;
    while (cur && cur !== document.documentElement) {
      const cs = getComputedStyle(cur);
      if (cs.backgroundImage && cs.backgroundImage.includes("url(")) return null;
      const rgba = toRGBA(cs.backgroundColor);
      if (rgba[3] >= 0.9) return rgba;
      cur = cur.parentElement;
    }
    const bodyBg = toRGBA(getComputedStyle(document.body).backgroundColor);
    if (bodyBg[3] >= 0.9) return bodyBg;
    const htmlBg = toRGBA(getComputedStyle(document.documentElement).backgroundColor);
    return htmlBg[3] >= 0.9 ? htmlBg : defaultCanvas;
  };

  const w = window.innerWidth, h = window.innerHeight;
  const maxScrollW = Math.max(
    document.documentElement.scrollWidth,
    document.body ? document.body.scrollWidth : 0
  );
  const overflowPx = Math.max(0, maxScrollW - Math.min(w, 390 <= w ? w : 390));

  const contrastFails = [], seenPairs = new Set(), tinyTexts = [], tightLeadings = [];
  let h1Size = 0, bodySizes = [], hiddenChars = 0, totalChars = 0;

  for (const el of document.querySelectorAll("h1,h2,h3,p,a,button,label,li,td,th,span")) {
    const cs = getComputedStyle(el);
    if (cs.display === "none") continue;
    const rect = el.getBoundingClientRect();
    const directText = Array.from(el.childNodes).filter(n => n.nodeType === 3).map(n => n.textContent.trim()).join(" ").trim();
    if (!directText) continue;
    if (el.closest("[aria-hidden='true'],dialog:not([open]),[hidden]")) continue;
    totalChars += directText.length;
    if (parseFloat(cs.opacity) === 0 || cs.visibility === "hidden") {
      hiddenChars += directText.length;
      continue;
    }
    if (rect.width < 2 || rect.height < 2) continue;
    const fs = parseFloat(cs.fontSize);
    const fw = parseInt(cs.fontWeight, 10) || 400;
    const lh = parseFloat(cs.lineHeight);
    const tag = el.tagName.toLowerCase();
    if (tag === "h1" && fs > h1Size) h1Size = fs;
    if (tag === "p" && directText.length > 20) {
      bodySizes.push(fs);
      if (lh && fs < 24 && rect.height >= lh * 1.5 && (lh / fs) < 1.3) {
        tightLeadings.push({ ratio: Number((lh / fs).toFixed(2)), text: directText.slice(0, 30) });
      }
    }
    if (fs <= 10.9 && !el.closest("code,pre,sup,sub,footer")) {
      tinyTexts.push({ tag, fs: Number(fs.toFixed(1)), text: directText.slice(0, 30) });
    }
    if (!el.matches(":disabled,[aria-disabled='true']")) {
      const fg = toRGBA(cs.color);
      const bg = resolveBg(el);
      if (bg && fg[3] >= 0.9) {
        const cr = ratio(fg, bg);
        const need = (fs >= 24 || (fs >= 18.67 && fw >= 700)) ? 3.0 : 4.5;
        if (cr < need - 0.05) {
          const key = `${fg.slice(0,3)}-${bg.slice(0,3)}-${need}`;
          if (!seenPairs.has(key)) {
            seenPairs.add(key);
            contrastFails.push({ tag, ratio: Number(cr.toFixed(2)), need, text: directText.slice(0, 30) });
          }
        }
      }
    }
  }

  const brokenImgs = [];
  for (const img of document.querySelectorAll("img")) {
    const cs = getComputedStyle(img);
    if (cs.display === "none" || cs.visibility === "hidden") continue;
    const r = img.getBoundingClientRect();
    if (!img.complete || img.naturalWidth === 0 || r.width < 2 || r.height < 2) {
      brokenImgs.push(img.getAttribute("src") || "<missing-src>");
    }
  }

  // Accent viewport sprawl when --color-accent is declared (16px grid across fold)
  let accentPct = 0;
  const rawAcc = getComputedStyle(document.documentElement).getPropertyValue("--color-accent").trim();
  if (rawAcc && w >= 1000) {
    const acc = toRGBA(rawAcc);
    if (acc[3] >= 0.9) {
      const cells = new Set();
      const totalCells = Math.ceil(w / 16) * Math.ceil(h / 16);
      for (const el of document.querySelectorAll("*")) {
        const r = el.getBoundingClientRect();
        if (r.width < 4 || r.height < 4 || r.bottom < 0 || r.top > h) continue;
        const bg = toRGBA(getComputedStyle(el).backgroundColor);
        if (bg[3] >= 0.8 && (Math.abs(bg[0]-acc[0]) + Math.abs(bg[1]-acc[1]) + Math.abs(bg[2]-acc[2])) <= 30) {
          const x0 = Math.max(0, Math.floor(r.left / 16)), x1 = Math.min(Math.ceil(w / 16), Math.ceil(r.right / 16));
          const y0 = Math.max(0, Math.floor(r.top / 16)), y1 = Math.min(Math.ceil(h / 16), Math.ceil(r.bottom / 16));
          for (let gx = x0; gx < x1; gx++) for (let gy = y0; gy < y1; gy++) cells.add(gx * 1000 + gy);
        }
      }
      accentPct = Math.round((cells.size / Math.max(1, totalCells)) * 100);
    }
  }

  const h1El = document.querySelector("h1");
  const h1Rect = h1El ? h1El.getBoundingClientRect() : null;
  const firstCta = document.querySelector("main a, main button, section a, section button");
  const ctaRect = firstCta ? firstCta.getBoundingClientRect() : null;

  const smallTaps = [];
  if (w <= 420) {
    for (const e of document.querySelectorAll("a,button,input,summary,[role='button']")) {
      const r = e.getBoundingClientRect();
      if (r.width > 0 && r.height > 0 && (r.height < 32 || r.width < 24)) {
        smallTaps.push({ tag: e.tagName.toLowerCase(), w: Math.round(r.width), h: Math.round(r.height) });
      }
    }
  }

  bodySizes.sort((a, b) => a - b);
  const bodyMed = bodySizes.length ? bodySizes[Math.floor(bodySizes.length / 2)] : 16;
  return {
    href: location.href,
    w, h, overflowPx,
    contrastFails: contrastFails.slice(0, 8),
    tinyTexts: tinyTexts.slice(0, 5),
    tightLeadings: tightLeadings.slice(0, 4),
    h1Size, bodyMed,
    hiddenPct: totalChars ? Math.round((hiddenChars / totalChars) * 100) : 0,
    brokenImgs: brokenImgs.slice(0, 5),
    accentPct,
    h1BelowFold: h1Rect ? h1Rect.bottom > h : false,
    ctaBelowFold: ctaRect ? ctaRect.bottom > h : false,
    smallTaps: smallTaps.slice(0, 5),
  };
})()"""


def run_cdp_checks(url, enabled, surface):
    validate_loopback_url(url)
    findings = []
    chrome = find_chrome()
    if not chrome:
        sys.stderr.write("NOTE: live-DOM CDP checks skipped (no local Chrome/Chromium binary found)\n")
        return findings

    def add(rule_id, tier, msg):
        if enabled and rule_id not in enabled:
            return
        findings.append({"rule": rule_id, "tier": tier, "file": url, "line": 0, "message": msg})

    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]

    with tempfile.TemporaryDirectory(prefix="slop-cdp-") as user_dir:
        proc = subprocess.Popen(
            [
                chrome,
                "--headless=new",
                "--disable-gpu",
                "--no-first-run",
                "--no-default-browser-check",
                "--host-resolver-rules=MAP * ~NOTFOUND , EXCLUDE 127.0.0.1 , EXCLUDE localhost , EXCLUDE ::1",
                f"--remote-debugging-port={port}",
                f"--user-data-dir={user_dir}",
                "about:blank",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        cdp = None
        try:
            ws_url = None
            for _ in range(40):
                try:
                    with urllib.request.urlopen(f"http://127.0.0.1:{port}/json/list", timeout=1) as resp:
                        tabs = json.loads(resp.read().decode())
                        page = next((t for t in tabs if t.get("type") == "page" and t.get("webSocketDebuggerUrl")), None)
                        if page:
                            ws_url = page["webSocketDebuggerUrl"]
                            break
                except (OSError, urllib.error.URLError, json.JSONDecodeError):
                    time.sleep(0.15)
            if not ws_url:
                raise RuntimeError("Chrome CDP endpoint did not become ready")

            cdp = SimpleCDP(ws_url)
            cdp.call("Page.enable")
            cdp.call("Runtime.enable")
            cdp.call("Emulation.setEmulatedMedia", {"features": [{"name": "prefers-reduced-motion", "value": "reduce"}]})
            cdp.call("Emulation.setDeviceMetricsOverride", {"width": 1280, "height": 800, "deviceScaleFactor": 1, "mobile": False})
            nav = cdp.call("Page.navigate", {"url": url})
            if nav.get("errorText"):
                raise RuntimeError(f"navigation failed for {url}: {nav['errorText']}")
            time.sleep(1.0)
            res_desk = cdp.call("Runtime.evaluate", {"expression": CDP_AUDIT_JS, "returnByValue": True})
            desk = res_desk.get("result", {}).get("value") or {}
            if str(desk.get("href", "")).startswith("chrome-error://"):
                raise RuntimeError(f"unreachable URL {url} (Chrome error page)")

            # Collect uncaught JS runtime exceptions
            for ev in cdp.events:
                if ev.get("method") == "Runtime.exceptionThrown":
                    details = ev.get("params", {}).get("exceptionDetails", {})
                    add("dom-empty-zero-visuals", "blocking", f"Uncaught JS exception: {details.get('text', 'runtime error')}")

            cdp.call("Emulation.setDeviceMetricsOverride", {"width": 390, "height": 844, "deviceScaleFactor": 2, "mobile": True})
            cdp.call("Page.reload", {"ignoreCache": True})
            time.sleep(0.7)
            res_mob = cdp.call("Runtime.evaluate", {"expression": CDP_AUDIT_JS, "returnByValue": True})
            mob = res_mob.get("result", {}).get("value") or {}

            for cf in desk.get("contrastFails", []):
                add("dom-contrast-aa", "blocking",
                    f"WCAG AA contrast {cf['ratio']}:1 < {cf['need']}:1 on <{cf['tag']}> `{cf['text']}`")
            mob_overflow = max(mob.get("overflowPx", 0), max(0, mob.get("w", 390) - 390))
            if mob_overflow > 1:
                add("dom-mobile-overflow-390", "blocking",
                    f"Horizontal overflow of {mob_overflow}px at 390px viewport")
            if mob.get("smallTaps"):
                t = mob["smallTaps"][0]
                add("dom-mobile-overflow-390", "advisory",
                    f"Undersized tap target <{t['tag']}> ({t['w']}x{t['h']}px) at 390px viewport")
            for tt in desk.get("tinyTexts", []):
                add("dom-type-hierarchy-ratio", "blocking",
                    f"Undersized functional text {tt['fs']}px (<11px) on <{tt['tag']}> `{tt['text']}`")
            for tl in desk.get("tightLeadings", []):
                add("dom-type-hierarchy-ratio", "advisory",
                    f"Tight body leading {tl['ratio']} (<1.3) on `{tl['text']}`")
            h1_sz, body_sz = desk.get("h1Size", 0), desk.get("bodyMed", 16)
            min_ratio = 2.0 if surface == "landing" else 1.5
            if h1_sz and body_sz and (h1_sz / body_sz) < min_ratio:
                add("dom-type-hierarchy-ratio", "advisory",
                    f"Flat type hierarchy: H1 {h1_sz}px / body {body_sz}px = {h1_sz / body_sz:.2f}x (< {min_ratio}x)")
            for img in desk.get("brokenImgs", []):
                add("dom-empty-zero-visuals", "blocking", f"Broken or zero-size image `{img}`")
            if desk.get("hiddenPct", 0) >= 15:
                add("dom-empty-zero-visuals", "blocking",
                    f"{desk['hiddenPct']}% of document text is hidden at rest (`opacity: 0`) under reduced motion")
            if desk.get("accentPct", 0) > 8:
                add("dom-accent-sprawl-fold", "advisory",
                    f"Accent color covers {desk['accentPct']}% of the 1280x800 fold (>8% restrained cap)")
            if surface == "landing":
                if desk.get("h1BelowFold"):
                    add("dom-accent-sprawl-fold", "blocking", "Hero <h1> sits below the 1280x800 fold")
                if desk.get("ctaBelowFold"):
                    add("dom-accent-sprawl-fold", "blocking", "Hero primary CTA sits below the 1280x800 fold")
        finally:
            if cdp:
                cdp.close()
            proc.terminate()
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.kill()
    return findings


def serve_html_temp(html_path):
    """Serve ONLY the single requested HTML file from memory (404 for every other path)."""
    target = pathlib.Path(html_path).resolve()
    payload = target.read_bytes()
    allowed_paths = {"/", f"/{target.name}"}

    class SingleFileHandler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            req_path = urllib.parse.urlparse(self.path).path
            if req_path not in allowed_paths:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, *a):
            pass

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), SingleFileHandler)
    port = srv.server_address[1]
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    return srv, f"http://127.0.0.1:{port}/{target.name}"


def main(argv=None):
    ap = argparse.ArgumentParser(description="Deterministic anti-AI-slop checker (static + optional Chrome CDP).")
    ap.add_argument("--base", default="", help="Git base ref for diff-scoped checking (e.g. origin/main)")
    ap.add_argument("--files", nargs="+", default=[], help="Explicit files or directories to scan (works outside git)")
    ap.add_argument("--html", default="", help="Local HTML file to scan statically AND via local Chrome CDP")
    ap.add_argument("--url", default="", help="Loopback URL (http://127.0.0.1:<port>) for Chrome CDP checks")
    ap.add_argument("--only", default="", help="Comma-separated rule IDs to run")
    ap.add_argument("--surface", choices=("landing", "web-app", "mobile"), default="landing")
    ap.add_argument("--brand", default="", help="Client brand name to exempt from buzzword/cast false positives")
    ap.add_argument("--strict", action="store_true", help="Treat advisory findings as failures (exit 1)")
    ap.add_argument("--list", action="store_true", help="List all 22 rule IDs and exit")
    ap.add_argument("--json", action="store_true", help="Output JSON report")
    args = ap.parse_args(argv)

    if args.list:
        for rid, (layer, tier, desc) in RULES.items():
            print(f"{rid:34}  [{layer:6} / {tier:8}]  {desc}")
        return 0

    enabled = set()
    if args.only:
        enabled = {r.strip() for r in args.only.split(",") if r.strip()}
        unknown = enabled - set(RULES)
        if unknown:
            sys.stderr.write(f"design_slop_check: unknown rule(s): {', '.join(sorted(unknown))}\n")
            return 2

    if args.url:
        try:
            validate_loopback_url(args.url)
        except ValueError as exc:
            sys.stderr.write(f"design_slop_check: {exc}\n")
            return 2

    root = find_git_root() or pathlib.Path.cwd()
    has_design_md, design_allowed_hex = parse_design_md_allowlist(root)

    files = []
    git_diff_mode = False
    if args.files:
        files.extend(collect_explicit_files(args.files))
    if args.html:
        files.extend(collect_explicit_files([args.html]))
    if not args.files and not args.html and not args.url:
        git_root = find_git_root()
        if not git_root:
            sys.stderr.write("design_slop_check: not in a git repo; pass --files, --html, or --url\n")
            return 2
        git_diff_mode = True
        root = git_root
        files = resolve_git_files(git_root, args.base)

    cfg = {
        "root": root,
        "enabled": enabled,
        "surface": args.surface,
        "brand": args.brand,
        "has_design_md": has_design_md,
        "design_allowed_hex": design_allowed_hex,
    }
    all_findings = []
    project_ctx = {"has_motion": [], "has_reduced_motion": False}
    for f in files:
        touched = compute_touched_lines(f, root, args.base) if git_diff_mode else None
        all_findings.extend(check_file(f, cfg, touched, project_ctx))

    if project_ctx["has_motion"] and not project_ctx["has_reduced_motion"]:
        has_repo_guard = git_diff_mode and _project_has_reduced_motion(root)
        if not has_repo_guard and (not enabled or "slop-motion-bounce-pulse" in enabled):
            rel0, ln0 = project_ctx["has_motion"][0]
            all_findings.append({
                "rule": "slop-motion-bounce-pulse",
                "tier": "blocking",
                "file": rel0,
                "line": ln0,
                "message": "Animations/keyframes declared with no `prefers-reduced-motion` / `motion-reduce:` fallback",
            })

    srv = None
    target_url = args.url
    try:
        if args.html and not target_url:
            srv, target_url = serve_html_temp(args.html)
        if target_url:
            all_findings.extend(run_cdp_checks(target_url, enabled, args.surface))
    except (ValueError, RuntimeError, TimeoutError, OSError) as exc:
        sys.stderr.write(f"design_slop_check: CDP error: {exc}\n")
        return 2
    finally:
        if srv:
            srv.shutdown()

    blocking = [f for f in all_findings if f["tier"] == "blocking"]
    advisory = [f for f in all_findings if f["tier"] != "blocking"]

    if args.json:
        print(json.dumps({
            "files_scanned": len(files),
            "blocking_count": len(blocking),
            "advisory_count": len(advisory),
            "findings": all_findings,
        }, indent=2))
    else:
        for f in all_findings:
            loc = f"{f['file']}:{f['line']}" if f["line"] else f["file"]
            print(f"{f['tier'].upper():8}  {f['rule']:34}  {loc}  {f['message']}")
        if not all_findings:
            print(f"ok: 0 slop findings across {len(files)} file(s)" + (f" + CDP({target_url})" if target_url else ""))
        else:
            print(f"\nslop_check: {len(blocking)} blocking, {len(advisory)} advisory across {len(files)} file(s)")

    if blocking or (args.strict and advisory):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
