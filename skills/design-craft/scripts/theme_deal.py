#!/usr/bin/env python3
"""Deal, inspect, verify, and initialize OKLCH Theme DNAs from themes/catalog.json.

Self-contained Python 3 stdlib tool (zero external dependencies). Lives inside
skills/design-craft/scripts/ so the entire design-craft skill can be detached to
another plugin or repository without broken imports.

    theme_deal.py list [--surface S] [--polarity light|dark] [--domain D] [--json]
    theme_deal.py deal --surface landing|web-app|mobile-expo|mobile-native [--domain D] [--polarity P] [--count 3] [--json]
    theme_deal.py show <theme-id> [--json]
    theme_deal.py init <theme-id> [--out DESIGN.md] [--css tokens.css] [--dry-run] [--force]
    theme_deal.py verify [--json]
"""
import argparse
import json
import os
import pathlib
import re
import subprocess
import sys

SKILL_ROOT = pathlib.Path(__file__).resolve().parent.parent
DEFAULT_CATALOG = SKILL_ROOT / "themes" / "catalog.json"
VALID_SURFACES = ("landing", "web-app", "mobile-expo", "mobile-native")
MIN_BG_CHROMA = 0.0015


def load_catalog(path=DEFAULT_CATALOG):
    try:
        data = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        sys.stderr.write(f"design_theme: cannot load catalog {path}: {exc}\n")
        sys.exit(2)
    return data


def hex_to_rgb(hx):
    s = hx.strip().lstrip("#")
    if len(s) == 3:
        s = "".join(c * 2 for c in s)
    if len(s) != 6 or not re.fullmatch(r"[0-9a-fA-F]{6}", s):
        raise ValueError(f"invalid hex color: {hx!r}")
    return int(s[0:2], 16) / 255.0, int(s[2:4], 16) / 255.0, int(s[4:6], 16) / 255.0


def relative_luminance(hx):
    r, g, b = hex_to_rgb(hx)

    def lin(c):
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)


def contrast_ratio(c1, c2):
    l1, l2 = relative_luminance(c1), relative_luminance(c2)
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def parse_oklch(text):
    m = re.search(r"oklch\(\s*([\d.]+)(%?)\s+([\d.]+)\s+([\d.]+)", text or "")
    if not m:
        return None
    l_val = float(m.group(1))
    if m.group(2) == "%":
        l_val /= 100.0
    return l_val, float(m.group(3)), float(m.group(4))


def _resolve_workspace_root():
    try:
        r = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"],
            capture_output=True,
            text=True,
        )
    except OSError:   # git not installed: behave as outside a repository
        return pathlib.Path.cwd().resolve(), False
    if r.returncode == 0 and r.stdout.strip():
        return pathlib.Path(r.stdout.strip()).resolve(), True
    return pathlib.Path.cwd().resolve(), False


def _safe_write_target(raw_path, base_dir, label):
    """Ensure write target stays inside base_dir and never follows symlinks."""
    raw = pathlib.Path(raw_path)
    if ".." in raw.parts:
        sys.stderr.write(f"design_theme: refusing {label} {raw_path!r} (contains '..')\n")
        return None
    candidate = raw if raw.is_absolute() else (pathlib.Path.cwd() / raw)
    # Walk every existing component from candidate up to base_dir to reject symlinks
    cur = candidate
    while True:
        if cur.is_symlink():
            sys.stderr.write(f"design_theme: refusing {label} {raw_path!r} (symlink at {cur})\n")
            return None
        if cur == cur.parent:
            break
        if cur.exists() and cur.resolve() == base_dir:
            break
        cur = cur.parent
    resolved = candidate.resolve()
    try:
        resolved.relative_to(base_dir)
    except ValueError:
        sys.stderr.write(
            f"design_theme: refusing {label} {raw_path!r} — resolves outside workspace root {base_dir}\n"
        )
        return None
    return resolved


def _safe_write_file(target, content, force, dry_run):
    if target.is_symlink():
        sys.stderr.write(f"design_theme: refusing symlink {target}\n")
        return 2
    if target.exists() and not force:
        sys.stderr.write(f"design_theme: {target} already exists (pass --force to overwrite)\n")
        return 1
    if dry_run:
        action = "overwrite" if target.exists() else "create"
        print(f"dry-run: would {action} {target} ({len(content)} bytes)")
        return 0
    target.parent.mkdir(parents=True, exist_ok=True)
    flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(str(target), flags, 0o644)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(content)
    except OSError as exc:
        sys.stderr.write(f"design_theme: failed writing {target}: {exc}\n")
        return 2
    print(f"wrote {target}")
    return 0


def score_theme(theme, surface=None, domain=None, polarity=None):
    score = 0.0
    surfaces = theme.get("surfaces", [])
    if surface:
        if surface in surfaces:
            score += 50.0
        elif surface.startswith("mobile") and any(s.startswith("mobile") for s in surfaces):
            score += 20.0
        else:
            return -1.0
    if polarity:
        if theme.get("polarity") == polarity:
            score += 25.0
        else:
            return -1.0
    if domain:
        q = domain.lower().strip()
        q_tokens = set(re.findall(r"[a-z0-9]+", q))
        domains = [d.lower() for d in theme.get("domains", [])]
        for d in domains:
            if q == d:
                score += 40.0
            elif q in d or d in q:
                score += 25.0
            else:
                d_tokens = set(re.findall(r"[a-z0-9]+", d))
                overlap = q_tokens & d_tokens
                if overlap:
                    score += 12.0 * len(overlap)
    score += min(len(theme.get("provenance", [])), 5) * 0.5
    return score


def select_diverse(scored, count, explicit_polarity):
    """Pick top themes while guaranteeing polarity & hue diversity when unconstrained."""
    chosen = []
    used_pol = set()
    used_hue_buckets = set()
    remaining = list(scored)
    while len(chosen) < count and remaining:
        best_idx = 0
        best_adj = -1e9
        for i, (sc, t) in enumerate(remaining):
            adj = sc
            pol = t.get("polarity")
            acc = parse_oklch(t["palette"]["accent"]["oklch"])
            bucket = int((acc[2] if acc else 0) // 45)
            if not explicit_polarity and pol not in used_pol and len(chosen) > 0:
                adj += 8.0
            if bucket not in used_hue_buckets:
                adj += 4.0
            if adj > best_adj:
                best_adj = adj
                best_idx = i
        _, pick = remaining.pop(best_idx)
        chosen.append(pick)
        used_pol.add(pick.get("polarity"))
        acc = parse_oklch(pick["palette"]["accent"]["oklch"])
        used_hue_buckets.add(int((acc[2] if acc else 0) // 45))
    return chosen


def cmd_list(args, catalog):
    themes = catalog["themes"]
    out = []
    for t in themes:
        if args.surface and args.surface not in t.get("surfaces", []):
            continue
        if args.polarity and t.get("polarity") != args.polarity:
            continue
        if args.domain:
            q = args.domain.lower()
            if not any(q in d.lower() for d in t.get("domains", [])):
                continue
        out.append(t)
    if args.json:
        print(json.dumps(out, indent=2))
        return 0
    for t in out:
        p = t["palette"]
        ty = t["typography"]
        print(
            f"{t['id']:26}  {t['polarity']:5}  bg={p['bg']['hex']}  accent={p['accent']['hex']}  "
            f"type={ty['display']} + {ty['body']}  surfaces={','.join(t['surfaces'])}"
        )
    print(f"\n{len(out)} theme(s)")
    return 0


def cmd_deal(args, catalog):
    if args.count < 1:
        sys.stderr.write("design_theme: --count must be >= 1\n")
        return 2
    scored = []
    for t in catalog["themes"]:
        sc = score_theme(t, args.surface, args.domain, args.polarity)
        if sc >= 0:
            scored.append((sc, t))
    scored.sort(key=lambda x: (-x[0], x[1]["id"]))
    picks = select_diverse(scored, args.count, bool(args.polarity))
    if not picks:
        sys.stderr.write("design_theme: no themes matched those constraints\n")
        return 1
    if args.json:
        print(json.dumps(picks, indent=2))
        return 0
    print(
        f"Dealt {len(picks)} theme(s) for surface={args.surface or 'any'}"
        + (f", domain={args.domain}" if args.domain else "")
        + (f", polarity={args.polarity}" if args.polarity else "")
        + ":\n"
    )
    for i, t in enumerate(picks, 1):
        p = t["palette"]
        ty = t["typography"]
        g = t["geometry"]
        print(f"{i}. {t['name']} (`{t['id']}`) — {t['polarity']} · {g['elevation_strategy']} · {g['density']}")
        print(f"   Palette:    bg {p['bg']['hex']} → s1 {p['surface_1']['hex']} → s2 {p['surface_2']['hex']} | ink {p['ink']['hex']} | accent {p['accent']['hex']}")
        print(f"   Typography: {ty['display']} (H1 {ty['h1_rem']}rem, {ty['h1_tracking']}) + {ty['body']} + {ty['mono']}")
        print(f"   Geometry:   radii {g['radius_sm']}/{g['radius_md']}/{g['radius_lg']} · max-width {g['max_width_px']}px")
        print(f"   Domains:    {', '.join(t['domains'])}")
        print(f"   Init:       100x design_theme init {t['id']} --out DESIGN.md --css tokens.css\n")
    return 0


def find_theme(catalog, theme_id):
    for t in catalog["themes"]:
        if t["id"] == theme_id:
            return t
    return None


def cmd_show(args, catalog):
    t = find_theme(catalog, args.theme_id)
    if not t:
        sys.stderr.write(f"design_theme: unknown theme '{args.theme_id}' (run `list` to see ids)\n")
        return 2
    if args.json:
        print(json.dumps(t, indent=2))
        return 0
    print(render_design_md(t))
    return 0


def cmd_resolve(args, catalog):
    """Which design contract applies: the project's own DESIGN.md, else the surface default."""
    base, _in_git = _resolve_workspace_root()
    cwd = pathlib.Path.cwd().resolve()
    stop = base if base == cwd or base in cwd.parents else cwd
    here = cwd
    while True:
        cand = here / "DESIGN.md"
        if cand.is_file():
            print(f"source: project\npath: {cand}\nThe project's DESIGN.md wins; the default theme is not used.")
            return 0
        if here == stop or here.parent == here:
            break
        here = here.parent
    tid = catalog.get("defaults", {}).get(args.surface)
    t = find_theme(catalog, tid) if tid else None
    if not t or args.surface not in t.get("surfaces", []):
        sys.stderr.write(f"design_theme: no valid default for surface '{args.surface}' in the catalog\n")
        return 2
    where = "the git root" if _in_git else "this folder only (not inside a git repository)"
    print(f"source: default\ntheme: {t['id']}\nNo DESIGN.md found from {cwd} up to {stop} ({where}); "
          f"using the {args.surface} default. A DESIGN.md written later overrides it.\n")
    print(render_design_md(t))
    return 0


def render_tokens_css(t):
    p = t["palette"]
    ty = t["typography"]
    g = t["geometry"]
    lines = [
        f"/* Theme: {t['name']} ({t['id']}) — generated by design-craft theme_deal.py */",
        f"/* Fonts: {ty['google_fonts_url']} */",
        ":root {",
        f"  color-scheme: {t['polarity']};",
        f"  --color-bg: {p['bg']['oklch']};           /* {p['bg']['hex']} */",
        f"  --color-surface-1: {p['surface_1']['oklch']};    /* {p['surface_1']['hex']} */",
        f"  --color-surface-2: {p['surface_2']['oklch']};    /* {p['surface_2']['hex']} */",
        f"  --color-border: {p['border']['oklch']};       /* {p['border']['hex']} */",
        f"  --color-ink: {p['ink']['oklch']};          /* {p['ink']['hex']} */",
        f"  --color-ink-muted: {p['ink_muted']['oklch']};    /* {p['ink_muted']['hex']} */",
        f"  --color-accent: {p['accent']['oklch']};       /* {p['accent']['hex']} */",
        f"  --color-accent-ink: {p['accent_ink']['oklch']};   /* {p['accent_ink']['hex']} */",
        f"  --font-display: '{ty['display']}', system-ui, sans-serif;",
        f"  --font-body: '{ty['body']}', system-ui, sans-serif;",
        f"  --font-mono: '{ty['mono']}', ui-monospace, monospace;",
        f"  --text-h1: clamp(2.25rem, 4.5vw, {ty['h1_rem']}rem);",
        f"  --text-body: {ty['body_rem']}rem;",
        f"  --tracking-h1: {ty['h1_tracking']};",
        f"  --radius-sm: {g['radius_sm']};",
        f"  --radius-md: {g['radius_md']};",
        f"  --radius-lg: {g['radius_lg']};",
        f"  --container-max: {g['max_width_px']}px;",
        "  --ease-out: cubic-bezier(0.23, 1, 0.32, 1);",
        "  --ease-in-out: cubic-bezier(0.77, 0, 0.175, 1);",
        "}",
        "",
        ":focus-visible {",
        "  outline: 2px solid var(--color-accent);",
        "  outline-offset: 2px;",
        "}",
        "",
        "@media (prefers-reduced-motion: reduce) {",
        "  *, *::before, *::after {",
        "    animation-duration: 0.01ms !important;",
        "    animation-iteration-count: 1 !important;",
        "    transition-duration: 0.01ms !important;",
        "  }",
        "}",
        "",
    ]
    return "\n".join(lines)


def render_design_md(t):
    p = t["palette"]
    ty = t["typography"]
    g = t["geometry"]
    prov = "\n".join(f"- {s}" for s in t.get("provenance", []))
    anti = "\n".join(f"- {a}" for a in t.get("anti_patterns", []))
    return f"""# DESIGN.md — {t['name']} (`{t['id']}`)

> Read this file before building or changing any UI. Keep every token centralized; do not invent raw hex colors or secondary fonts.

| Field | Value |
|---|---|
| Theme ID | `{t['id']}` |
| Polarity | `{t['polarity']}` |
| Surfaces | {', '.join(t['surfaces'])} |
| Elevation | `{g['elevation_strategy']}` |
| Density | `{g['density']}` |
| Container max-width | `{g['max_width_px']}px` |

## Color Tokens (OKLCH + Hex)

| Token | Hex | OKLCH | Role |
|---|---|---|---|
| `--color-bg` | `{p['bg']['hex']}` | `{p['bg']['oklch']}` | Page canvas (tinted neutral) |
| `--color-surface-1` | `{p['surface_1']['hex']}` | `{p['surface_1']['oklch']}` | Raised panel / card |
| `--color-surface-2` | `{p['surface_2']['hex']}` | `{p['surface_2']['oklch']}` | Secondary well / hover fill |
| `--color-border` | `{p['border']['hex']}` | `{p['border']['oklch']}` | 1px hairline divider |
| `--color-ink` | `{p['ink']['hex']}` | `{p['ink']['oklch']}` | Primary copy & headings |
| `--color-ink-muted` | `{p['ink_muted']['hex']}` | `{p['ink_muted']['oklch']}` | Metadata & secondary labels |
| `--color-accent` | `{p['accent']['hex']}` | `{p['accent']['oklch']}` | Single primary action accent (<=5% viewport) |
| `--color-accent-ink` | `{p['accent_ink']['hex']}` | `{p['accent_ink']['oklch']}` | Text on accent fill |

## Typography & Geometry

- **Display:** `{ty['display']}` (H1 `{ty['h1_rem']}rem`, weight `{ty['display_weight']}`, tracking `{ty['h1_tracking']}`)
- **Body:** `{ty['body']}` (`{ty['body_rem']}rem`, line-height `1.5`, measure `<=65ch`)
- **Mono:** `{ty['mono']}` (`font-variant-numeric: tabular-nums` on figures/tables)
- **Google Fonts:** `{ty['google_fonts_url']}`
- **Radii:** `sm={g['radius_sm']}` · `md={g['radius_md']}` · `lg={g['radius_lg']}` (concentric: `outer = inner + padding`)

## Motion

- Enters and exits use `cubic-bezier(0.23, 1, 0.32, 1)` (exits ~20% faster; never `ease-in`).
- Animate `transform` and `opacity` only; keep product UI transitions `<300ms`; always ship `@media (prefers-reduced-motion: reduce)`.

## Avoid (Anti-Patterns)

{anti}
- Never introduce purple/indigo gradients, gradient text, eyebrow kicker chips above every heading, or cards nested inside cards.

## Provenance

{prov}
"""


TASTE_LOG_HEADING = re.compile(r"^(#{2,3})\s+taste log\s*$", re.I | re.M)


def taste_log_section(path):
    """The '## Taste log' section of an existing DESIGN.md (written by `design_taste log add`), or ""."""
    if path.is_symlink() or not path.is_file():
        return ""
    text = path.read_text(encoding="utf-8", errors="replace")
    start = TASTE_LOG_HEADING.search(text)
    if not start:
        return ""
    # It ends at the next heading of its own level or higher; its "### " subheadings stay.
    level = len(start.group(1))
    nxt = re.compile(rf"^#{{1,{level}}}\s", re.M).search(text, start.end())
    return text[start.start():nxt.start() if nxt else len(text)].rstrip() + "\n"


def cmd_init(args, catalog):
    t = find_theme(catalog, args.theme_id)
    if not t:
        sys.stderr.write(f"design_theme: unknown theme '{args.theme_id}'\n")
        return 2
    base_dir, in_git = _resolve_workspace_root()
    if not in_git and not args.dry_run:
        # Still allow writing inside cwd when detached outside git, but never escape cwd
        base_dir = pathlib.Path.cwd().resolve()
    out_md = _safe_write_target(args.out, base_dir, "--out")
    if out_md is None:
        return 2
    out_css = None
    if args.css:
        out_css = _safe_write_target(args.css, base_dir, "--css")
        if out_css is None:
            return 2
    content = render_design_md(t)
    kept = taste_log_section(out_md)
    if kept and args.force:
        # The taste log holds rules the owner taught by rejecting designs; a new theme must not erase them.
        content = content.rstrip() + "\n\n" + kept
    rc = _safe_write_file(out_md, content, args.force, args.dry_run)
    if rc == 0 and kept and args.force and not args.dry_run:
        print(f"kept the Taste log section from the previous {out_md.name}")
    if rc != 0:
        return rc
    if out_css is not None:
        return _safe_write_file(out_css, render_tokens_css(t), args.force, args.dry_run)
    return 0


def cmd_verify(args, catalog):
    themes = catalog.get("themes", [])
    failures = []
    seen_ids = set()
    for t in themes:
        tid = t.get("id", "<missing>")
        if tid in seen_ids:
            failures.append(f"{tid}: duplicate theme id")
        seen_ids.add(tid)
        p = t.get("palette", {})
        try:
            bg = p["bg"]["hex"]
            s1 = p["surface_1"]["hex"]
            ink = p["ink"]["hex"]
            muted = p["ink_muted"]["hex"]
            acc = p["accent"]["hex"]
            acc_ink = p["accent_ink"]["hex"]
        except KeyError as exc:
            failures.append(f"{tid}: missing palette key {exc}")
            continue
        if bg.lower() in ("#000000", "#ffffff", "#000", "#fff"):
            failures.append(f"{tid}: pure un-tinted canvas {bg}")
        bg_oklch = parse_oklch(p["bg"].get("oklch", ""))
        if bg_oklch and bg_oklch[1] < MIN_BG_CHROMA:
            failures.append(f"{tid}: bg chroma {bg_oklch[1]:.4f} < {MIN_BG_CHROMA}")
        checks = [
            ("ink/bg", contrast_ratio(ink, bg), 4.5),
            ("ink/surface_1", contrast_ratio(ink, s1), 4.5),
            ("ink_muted/bg", contrast_ratio(muted, bg), 4.5),
            ("accent_ink/accent", contrast_ratio(acc_ink, acc), 4.5),
            ("accent/bg", contrast_ratio(acc, bg), 3.0),
        ]
        for label, val, floor in checks:
            if val < floor:
                failures.append(f"{tid}: {label} contrast {val:.2f} < {floor}")
        oklch = parse_oklch(p["accent"].get("oklch", ""))
        if oklch and oklch[1] > 0.05 and 265.0 <= oklch[2] <= 315.0:
            failures.append(f"{tid}: purple/indigo AI-slop accent hue {oklch[2]:.1f}deg")
    by_id = {t.get("id"): t for t in themes}
    for surface in VALID_SURFACES:
        tid = catalog.get("defaults", {}).get(surface)
        if tid not in by_id or surface not in by_id[tid].get("surfaces", []):
            failures.append(f"defaults.{surface}: {tid!r} is not a catalog theme built for that surface")
    report = {
        "theme_count": len(themes),
        "passed": len(failures) == 0,
        "failures": failures,
    }
    if args.json:
        print(json.dumps(report, indent=2))
    elif failures:
        for f in failures:
            print(f"FAIL {f}", file=sys.stderr)
        print(f"verify: {len(failures)} failure(s) across {len(themes)} themes", file=sys.stderr)
    else:
        print(f"ok: {len(themes)} themes verified (WCAG AA contrast, tinted grounds, zero purple-indigo slop)")
    return 1 if failures else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="Deal and verify OKLCH Theme DNAs.")
    ap.add_argument("--catalog", default=str(DEFAULT_CATALOG), help="Path to catalog.json")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_list = sub.add_parser("list", help="List available themes")
    p_list.add_argument("--surface", choices=VALID_SURFACES)
    p_list.add_argument("--polarity", choices=("light", "dark"))
    p_list.add_argument("--domain")
    p_list.add_argument("--json", action="store_true")

    p_deal = sub.add_parser("deal", help="Deal diverse candidate themes for a surface/domain")
    p_deal.add_argument("--surface", choices=VALID_SURFACES, required=True)
    p_deal.add_argument("--domain", default="")
    p_deal.add_argument("--polarity", choices=("light", "dark"))
    p_deal.add_argument("--count", type=int, default=3)
    p_deal.add_argument("--json", action="store_true")

    p_show = sub.add_parser("show", help="Show a theme's full DESIGN.md specification")
    p_show.add_argument("theme_id")
    p_show.add_argument("--json", action="store_true")

    p_init = sub.add_parser("init", help="Write DESIGN.md (and optional tokens.css) for a theme")
    p_init.add_argument("theme_id")
    p_init.add_argument("--out", default="DESIGN.md")
    p_init.add_argument("--css", default="")
    p_init.add_argument("--dry-run", action="store_true", help="Preview target paths without writing")
    p_init.add_argument("--force", action="store_true")

    p_res = sub.add_parser("resolve", help="Use the project's DESIGN.md if there is one, else the surface default")
    p_res.add_argument("--surface", choices=VALID_SURFACES, required=True)

    p_ver = sub.add_parser("verify", help="Verify WCAG contrast and anti-slop invariants for all themes")
    p_ver.add_argument("--json", action="store_true")

    args = ap.parse_args(argv)
    catalog = load_catalog(args.catalog)
    return {
        "list": cmd_list,
        "deal": cmd_deal,
        "show": cmd_show,
        "init": cmd_init,
        "resolve": cmd_resolve,
        "verify": cmd_verify,
    }[args.cmd](args, catalog)


if __name__ == "__main__":
    sys.exit(main())
