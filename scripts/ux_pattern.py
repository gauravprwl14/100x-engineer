#!/usr/bin/env python3
"""Token-efficient UX pattern registry & DESIGN.md taste-log reader.

Queries curated App Archetypes (agentic vs. traditional) and cardinality-aware
Component Decision Modules on demand so agents load ~1,000-1,200 tokens for the
exact screen they are building instead of a monolithic UX guide.

    ux_pattern.py list [--world agentic|traditional] [--json]
    ux_pattern.py show [--app ID] [--modules A,B] [--taste [PATH]] [--visuals] [--json]
    ux_pattern.py resolve "<plain english request>" [--design PATH] [--no-taste] [--visuals] [--json]
    ux_pattern.py taste [DESIGN.md] [--json]
    ux_pattern.py lint [--file PATH]

Project-local overrides: `<records root>/ux_patterns.json` (same shape) adds
custom archetypes/modules; matching ids override the plugin defaults.

Python 3.9+ stdlib only.
"""
import argparse, json, pathlib, re, sys

import _paths
import design_taste

PLUGIN = pathlib.Path(__file__).resolve().parent.parent
DATA_PATH = PLUGIN / "scripts" / "data" / "ux_patterns.json"
WORLDS = ("agentic", "traditional")
ID_RX = re.compile(r"^[a-z][a-z0-9-]{1,40}$")
URL_RX = re.compile(r"^https?://\S+$")

# Matches T1..T99 taste entries in DESIGN.md bullets, headings, or markdown tables.
TASTE_BULLET_RX = re.compile(
    r"^\s*(?:[-*+]|#{2,4})?\s*\*{0,2}(T\d{1,3})\b\s*(?:[—–:\-|]+\s*)?(.*?)\*{0,2}\s*$"
)
TASTE_TABLE_RX = re.compile(r"^\s*\|\s*\*{0,2}(T\d{1,3})\*{0,2}\s*\|\s*(.+?)\s*\|")
MULTI_COL_TABLE_MIN = 3


def _load_file(path):
    return json.loads(pathlib.Path(path).read_text(encoding="utf-8"))


def load_registry(file_path=None, cwd=None, root=None):
    """Load plugin registry and merge optional `<records root>/ux_patterns.json`."""
    base = _load_file(file_path or DATA_PATH)
    if file_path is not None:
        return base
    if root is not None:
        repo_root, in_repo = pathlib.Path(root), True
    else:
        repo_root, in_repo = _paths.git_root(cwd)
    if in_repo:
        records, _ = _paths.resolve(repo_root)
        proj = records / "ux_patterns.json"
        if proj.is_file():
            extra = _load_file(proj)
            for key in ("archetypes", "modules"):
                by_id = {x["id"]: x for x in base.get(key, [])}
                for item in extra.get(key, []):
                    by_id[item["id"]] = item
                base[key] = list(by_id.values())
    return base


def parse_taste_log(path):
    """Extract ordered `T<n>` taste rules from a project DESIGN.md file.

    Delegates first to `design_taste.parse_log` (the canonical 4-column `## Taste log`
    parser). Falls back to 2-column table or bullet `T<n>` rows scoped strictly to the
    `## Taste log` section when present (and skipping fenced code blocks) so earlier
    typography tables never shadow real taste rules.
    """
    p = pathlib.Path(path)
    if not p.is_file():
        return []
    text = p.read_text(encoding="utf-8", errors="replace")
    canonical = design_taste.parse_log(text)
    if canonical:
        return [{"id": r["id"], "rule": r["rule"][:240]} for r in canonical if r.get("rule")]

    lines = text.splitlines()
    span = design_taste.log_span(lines)
    scan_lines = lines[span[0] + 1:span[1]] if span else lines
    rules = []
    seen = set()
    is_in_fence = False
    for raw in scan_lines:
        if raw.lstrip().startswith("```"):
            is_in_fence = not is_in_fence
            continue
        if is_in_fence:
            continue
        match = TASTE_TABLE_RX.match(raw)
        if match:
            tid = match.group(1)
            cells = [c.strip() for c in raw.strip().strip("|").split("|")[1:] if c.strip()]
            body = cells[0] if len(cells) >= MULTI_COL_TABLE_MIN else " ".join(cells)
        else:
            match = TASTE_BULLET_RX.match(raw)
            if not match:
                continue
            tid, body = match.group(1), match.group(2).strip()
        body = re.sub(r"\*\*", "", body).strip(" —–:-")
        if tid not in seen and body:
            seen.add(tid)
            rules.append({"id": tid, "rule": body[:240]})
    return rules


def find_design_md(explicit=None, cwd=None, root=None):
    if explicit:
        p = pathlib.Path(explicit)
        return p if p.is_file() else None
    repo_root = pathlib.Path(root) if root is not None else _paths.git_root(cwd)[0]
    for cand in (repo_root / "DESIGN.md", pathlib.Path(cwd or ".") / "DESIGN.md"):
        if cand.is_file():
            return cand
    return None


def _score_text(text_low, words, item):
    score = 0
    for trig in item.get("triggers", []):
        tl = trig.lower()
        if " " in tl:
            if tl in text_low:
                score += 4
        else:
            if tl in words:
                score += 3
            elif len(tl) >= 4 and tl in text_low:
                score += 1
    if item["id"].replace("-", " ") in text_low:
        score += 5
    return score


def resolve_query(text, reg):
    """Match the best 1 app archetype + top 1-2 component modules for plain English."""
    low = text.lower()
    words = set(re.findall(r"[a-z0-9-]+", low))
    arch_scores = [(_score_text(low, words, a), a) for a in reg.get("archetypes", [])]
    arch_scores.sort(key=lambda x: (-x[0], x[1]["id"]))
    best_arch = arch_scores[0][1] if arch_scores and arch_scores[0][0] > 0 else None

    mod_scores = [(_score_text(low, words, m), m) for m in reg.get("modules", [])]
    mod_scores.sort(key=lambda x: (-x[0], x[1]["id"]))
    chosen_mods = [m for sc, m in mod_scores if sc > 0][:2]
    if best_arch and len(chosen_mods) < 2:
        by_id = {m["id"]: m for m in reg.get("modules", [])}
        have = {m["id"] for m in chosen_mods}
        for mid in best_arch.get("default_modules", []):
            if mid in by_id and mid not in have and len(chosen_mods) < 2:
                chosen_mods.append(by_id[mid])
                have.add(mid)
    if not chosen_mods:
        by_id = {m["id"]: m for m in reg.get("modules", [])}
        if "progressive-disclosure" in by_id:
            chosen_mods = [by_id["progressive-disclosure"]]
    return best_arch, chosen_mods


def _strip_visuals(item):
    if not isinstance(item, dict):
        return item
    return {k: v for k, v in item.items() if k != "visual_refs"}


def _collect_visual_refs(arch, mods):
    seen_urls = set()
    items = []
    for owner in ([arch] if arch else []) + list(mods):
        vrefs = owner.get("visual_refs")
        if not isinstance(vrefs, list):
            continue
        for vr in vrefs:
            if not isinstance(vr, dict):
                continue
            label = vr.get("label")
            url = vr.get("url")
            if not isinstance(label, str) or not label.strip() or not isinstance(url, str) or not url.strip():
                continue
            if url in seen_urls:
                continue
            seen_urls.add(url)
            source = vr.get("source") if isinstance(vr.get("source"), str) and vr["source"].strip() else "ref"
            look_for = vr.get("look_for") if isinstance(vr.get("look_for"), str) else ""
            items.append({"label": label, "source": source, "url": url, "look_for": look_for})
    return items


def render_card_md(arch, mods, taste_rules=None, taste_path=None, include_visuals=False):
    lines = []
    if arch:
        lines.append(f"## App Archetype: `{arch['id']}` ({arch['world']}) — {arch['name']}")
        lines.append(f"- **Use when:** {arch['when_to_use']}")
        lines.append(f"- **Avoid when:** {arch['avoid_when']}")
        lines.append(f"- **Attention rule:** {arch['attention_rule']}")
        lines.append("- **Journey:** " + " -> ".join(arch["journey"]))
        lines.append("- **Decision rules:**")
        for r in arch["decision_rules"]:
            lines.append(f"  - *{r['condition']}:* {r['rule']}")
        lines.append("- **Ban:** " + "; ".join(arch["anti_patterns"]))
        refs = ", ".join(f"{r['name']} ({r['url']})" for r in arch["references"])
        lines.append(f"- **References:** {refs}")
        lines.append("")
    for m in mods:
        lines.append(f"## Component Module: `{m['id']}` — {m['name']}")
        lines.append(f"- **Attention rule:** {m['attention_rule']}")
        lines.append("- **Decision rules:**")
        for r in m["decision_rules"]:
            lines.append(f"  - *{r['condition']}:* {r['rule']}")
        lines.append("- **Ban:** " + "; ".join(m["anti_patterns"]))
        refs = ", ".join(f"{r['name']} ({r['url']})" for r in m["references"])
        lines.append(f"- **References:** {refs}")
        lines.append("")
    visual_items = _collect_visual_refs(arch, mods)
    if include_visuals and visual_items:
        lines.append("## Visual References (Layer 2 — on demand)")
        for vr in visual_items:
            tail = f" — look for: {vr['look_for']}" if vr["look_for"] else ""
            lines.append(f"- **{vr['label']}** ({vr['source']}: {vr['url']}){tail}")
        lines.append("")
    elif not include_visuals and visual_items:
        lines.append(f"_Pass `--visuals` for {len(visual_items)} Layer 2 visual reference link(s)._")
        lines.append("")
    if taste_rules:
        src = f" ({taste_path})" if taste_path else ""
        lines.append(f"## Project Taste Log{src} — overrides defaults")
        for r in taste_rules:
            lines.append(f"- **{r['id']}:** {r['rule']}")
        lines.append("")
    return "\n".join(lines).rstrip()


def _lint_visual_refs(owner_label, vrefs, errs):
    if vrefs is None:
        return
    if not isinstance(vrefs, list):
        errs.append(f"{owner_label}: visual_refs must be a list")
        return
    for vr in vrefs:
        if not isinstance(vr, dict):
            errs.append(f"{owner_label}: visual_ref entry must be an object")
            continue
        for k in ("label", "source", "look_for"):
            if not isinstance(vr.get(k), str) or not vr[k].strip():
                errs.append(f"{owner_label}: visual_ref missing {k}")
        if not URL_RX.match(str(vr.get("url", ""))):
            errs.append(f"{owner_label}: invalid visual_ref url {vr.get('url')!r}")


def _lint_common_fields(owner_label, item, errs):
    if not isinstance(item.get("triggers"), list) or not item["triggers"]:
        errs.append(f"{owner_label}: triggers must be non-empty list")
    rules = item.get("decision_rules")
    if not isinstance(rules, list) or len(rules) < 2:
        errs.append(f"{owner_label}: needs >=2 decision_rules")
    else:
        for r in rules:
            if (
                not isinstance(r, dict)
                or not isinstance(r.get("condition"), str)
                or not r["condition"].strip()
                or not isinstance(r.get("rule"), str)
                or not r["rule"].strip()
            ):
                errs.append(f"{owner_label}: decision_rule needs condition and rule")
    if not isinstance(item.get("anti_patterns"), list) or not item["anti_patterns"]:
        errs.append(f"{owner_label}: needs anti_patterns")
    refs = item.get("references") or []
    if not isinstance(refs, list) or not refs:
        errs.append(f"{owner_label}: needs >=1 reference")
    else:
        for ref in refs:
            if not isinstance(ref, dict) or not ref.get("name") or not URL_RX.match(str(ref.get("url", ""))):
                errs.append(f"{owner_label}: invalid reference {ref!r}")
    _lint_visual_refs(owner_label, item.get("visual_refs"), errs)


def lint_registry(reg):
    errs = []
    if reg.get("schema") != 1:
        errs.append(f"schema must be 1, got {reg.get('schema')!r}")
    if not isinstance(reg.get("version"), int) or reg["version"] < 1:
        errs.append("version must be a positive integer")
    mods = reg.get("modules")
    archs = reg.get("archetypes")
    if not isinstance(mods, list) or not mods:
        errs.append("modules must be a non-empty list")
        mods = []
    if not isinstance(archs, list) or not archs:
        errs.append("archetypes must be a non-empty list")
        archs = []

    mod_ids = set()
    for m in mods:
        mid = m.get("id", "")
        if not ID_RX.match(mid):
            errs.append(f"module: invalid id {mid!r}")
        elif mid in mod_ids:
            errs.append(f"module: duplicate id {mid!r}")
        mod_ids.add(mid)
        for k in ("name", "summary", "attention_rule"):
            if not isinstance(m.get(k), str) or not m[k].strip():
                errs.append(f"module {mid}: missing {k}")
        _lint_common_fields(f"module {mid}", m, errs)

    arch_ids = set()
    for a in archs:
        aid = a.get("id", "")
        if not ID_RX.match(aid):
            errs.append(f"archetype: invalid id {aid!r}")
        elif aid in arch_ids:
            errs.append(f"archetype: duplicate id {aid!r}")
        arch_ids.add(aid)
        if a.get("world") not in WORLDS:
            errs.append(f"archetype {aid}: world must be one of {WORLDS}")
        for k in ("name", "summary", "when_to_use", "avoid_when", "attention_rule"):
            if not isinstance(a.get(k), str) or not a[k].strip():
                errs.append(f"archetype {aid}: missing {k}")
        if not isinstance(a.get("journey"), list) or len(a["journey"]) < 2:
            errs.append(f"archetype {aid}: journey needs >=2 steps")
        for dm in a.get("default_modules", []):
            if dm not in mod_ids:
                errs.append(f"archetype {aid}: unknown default_module {dm!r}")
        _lint_common_fields(f"archetype {aid}", a, errs)
    return errs


def cmd_list(args):
    reg = load_registry(args.file)
    archs = [a for a in reg["archetypes"] if not args.world or a["world"] == args.world]
    mods = reg["modules"]
    if args.json:
        print(json.dumps({
            "version": reg["version"],
            "archetypes": [{"id": a["id"], "world": a["world"], "name": a["name"], "summary": a["summary"]} for a in archs],
            "modules": [{"id": m["id"], "name": m["name"], "summary": m["summary"]} for m in mods],
        }, indent=2))
        return 0
    print("# UX Pattern Registry (use `100x ux_pattern show --app <id> --modules <a,b>`)\n")
    print("## App Archetypes")
    print("| id | world | summary |")
    print("|---|---|---|")
    for a in archs:
        print(f"| `{a['id']}` | {a['world']} | {a['summary']} |")
    print("\n## Component Decision Modules")
    print("| id | summary |")
    print("|---|---|")
    for m in mods:
        print(f"| `{m['id']}` | {m['summary']} |")
    return 0


def cmd_show(args):
    reg = load_registry(args.file)
    by_arch = {a["id"]: a for a in reg["archetypes"]}
    by_mod = {m["id"]: m for m in reg["modules"]}
    arch = None
    if args.app:
        if args.app not in by_arch:
            print(f"ux_pattern: unknown archetype {args.app!r}. known: {', '.join(sorted(by_arch))}", file=sys.stderr)
            return 2
        arch = by_arch[args.app]
    mods = []
    if args.modules:
        for raw in args.modules.split(","):
            mid = raw.strip()
            if not mid:
                continue
            if mid not in by_mod:
                print(f"ux_pattern: unknown module {mid!r}. known: {', '.join(sorted(by_mod))}", file=sys.stderr)
                return 2
            mods.append(by_mod[mid])
    elif arch:
        mods = [by_mod[m] for m in arch.get("default_modules", []) if m in by_mod]
    if not arch and not mods:
        print("ux_pattern show: pass --app <id> and/or --modules <a,b> (see `100x ux_pattern list`)", file=sys.stderr)
        return 2
    taste_rules, taste_path = [], None
    if args.taste is not None:
        tp = find_design_md(args.taste if args.taste != "AUTO" else None)
        if tp:
            taste_path = str(tp)
            taste_rules = parse_taste_log(tp)
    if args.json:
        out_arch = arch if args.visuals else _strip_visuals(arch)
        out_mods = mods if args.visuals else [_strip_visuals(m) for m in mods]
        print(json.dumps({"archetype": out_arch, "modules": out_mods, "taste": taste_rules}, indent=2))
        return 0
    print(render_card_md(arch, mods, taste_rules, taste_path, include_visuals=args.visuals))
    return 0


def cmd_resolve(args):
    reg = load_registry(args.file)
    query = " ".join(args.query).strip()
    if not query:
        print("ux_pattern resolve: pass a plain-English request or screen description", file=sys.stderr)
        return 2
    arch, mods = resolve_query(query, reg)
    taste_rules, taste_path = [], None
    if not args.no_taste:
        tp = find_design_md(args.design)
        if tp:
            taste_path = str(tp)
            taste_rules = parse_taste_log(tp)
    if args.json:
        out_arch = arch if args.visuals else _strip_visuals(arch)
        out_mods = mods if args.visuals else [_strip_visuals(m) for m in mods]
        print(json.dumps({"query": query, "archetype": out_arch, "modules": out_mods, "taste": taste_rules}, indent=2))
        return 0
    print(render_card_md(arch, mods, taste_rules, taste_path, include_visuals=args.visuals))
    return 0


def cmd_taste(args):
    tp = find_design_md(args.path)
    if not tp:
        if args.json:
            print(json.dumps({"path": None, "rules": []}))
        else:
            print("ux_pattern taste: no DESIGN.md found")
        return 0
    rules = parse_taste_log(tp)
    if args.json:
        print(json.dumps({"path": str(tp), "rules": rules}, indent=2))
        return 0
    if not rules:
        print(f"ux_pattern taste: no T<n> taste rules found in {tp}")
        return 0
    print(f"# Project Taste Log ({tp}) — {len(rules)} rule(s)\n")
    for r in rules:
        print(f"- **{r['id']}:** {r['rule']}")
    return 0


def cmd_lint(args):
    try:
        reg = load_registry(args.file)
    except Exception as exc:
        print(f"ux_pattern lint: failed to read registry: {exc}", file=sys.stderr)
        return 2
    errs = lint_registry(reg)
    if errs:
        for e in errs:
            print(f"FAIL  {e}", file=sys.stderr)
        return 1
    print(f"ux_pattern registry is valid ({len(reg['archetypes'])} archetypes, {len(reg['modules'])} modules, v{reg['version']})")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="ux_pattern", description="Token-efficient UX pattern registry & DESIGN.md taste reader")
    ap.add_argument("--file", help="Path to an alternate ux_patterns.json (testing/linting)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_list = sub.add_parser("list", help="List app archetypes and component decision modules")
    p_list.add_argument("--world", choices=WORLDS)
    p_list.add_argument("--json", action="store_true")
    p_list.set_defaults(func=cmd_list)

    p_show = sub.add_parser("show", help="Show one archetype and/or component module(s)")
    p_show.add_argument("--app", help="App archetype id")
    p_show.add_argument("--modules", help="Comma-separated component module ids")
    p_show.add_argument("--taste", nargs="?", const="AUTO", default=None, help="Also include T<n> rules from DESIGN.md [PATH]")
    p_show.add_argument("--visuals", action="store_true", help="Include Layer 2 visual reference pointers (omitted by default)")
    p_show.add_argument("--json", action="store_true")
    p_show.set_defaults(func=cmd_show)

    p_res = sub.add_parser("resolve", help="Match plain-English request to 1 archetype + 1-2 modules")
    p_res.add_argument("query", nargs="+")
    p_res.add_argument("--taste", action="store_true", help="Include T<n> rules from DESIGN.md (default on)")
    p_res.add_argument("--no-taste", action="store_true", help="Omit DESIGN.md taste rules")
    p_res.add_argument("--design", help="Path to DESIGN.md (defaults to repo root)")
    p_res.add_argument("--visuals", action="store_true", help="Include Layer 2 visual reference pointers (omitted by default)")
    p_res.add_argument("--json", action="store_true")
    p_res.set_defaults(func=cmd_resolve)

    p_taste = sub.add_parser("taste", help="Extract T<n> taste rules from DESIGN.md")
    p_taste.add_argument("path", nargs="?", help="Path to DESIGN.md (defaults to repo root)")
    p_taste.add_argument("--json", action="store_true")
    p_taste.set_defaults(func=cmd_taste)

    p_lint = sub.add_parser("lint", help="Validate ux_patterns.json schema and references")
    p_lint.set_defaults(func=cmd_lint)

    args = ap.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
