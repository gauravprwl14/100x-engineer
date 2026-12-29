#!/usr/bin/env python3
"""Taste loop for UI work: a checked design brief, a log of rejected designs, a component inventory.

Agents build the average screen when they have no brief, no references and no memory of what the
owner already turned down. Three commands give them each, as files a program can check:

    brief new <file>         write a brief template (who, how often, one job, worst mistake,
                             data extremes, success signal, three or more reference patterns)
    brief check <file>       exit 1 when a field is missing, a placeholder, or a reference names
                             a look to copy instead of a pattern to borrow
    log add --rule R --why W [--source S] [--design DESIGN.md]
                             append a do/don't rule to the "Taste log" table of DESIGN.md
                             (creates the section; refuses when there is no DESIGN.md yet,
                             because a file holding only the log would hide the default theme)
    log show|check [--design DESIGN.md]
                             print the rules; check exits 1 on an empty field, a repeated id or
                             a near-duplicate rule
    log mine [--project DIR] [--mention NAMES] [--loose] [--since YYYY-MM-DD] [--limit N] [--json]
                             past prompts the user typed in this project that rejected a design,
                             as candidates for `log add` (read-only, redacted). --mention adds
                             sessions started elsewhere that name the project; --loose lists
                             every design remark, not only rejections
    components [DIR] [--strict] [--base REF] [--json]
                             UI primitives defined more than once (Button and Button2), and raw
                             <button>/<input> elements written outside the shared component;
                             with --base, --strict fails only on files changed since REF

Writes only DESIGN.md (log add) and the brief file (brief new), never outside the repository.
Python stdlib only; no network.
"""
import argparse
import json
import os
import re
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _paths  # noqa: E402
from _mutation_guard import require_git_root  # noqa: E402

BRIEF_FIELDS = ("User", "Frequency", "Job", "Worst mistake", "Data", "Success signal")
FREQUENCIES = ("first-time", "occasional", "daily")
DATA_KEYS = ("empty", "typical", "max")
MIN_REFERENCES = 3
# "todo" and "xxx" are placeholders only as the whole value: "add a todo in five seconds" is a real job.
PLACEHOLDER = re.compile(r"<[^>]*>|\b(tbd|fixme|lorem ipsum)\b|^\W*(todo|xxx)\W*$|^\W*$|^\.\.\.$", re.I)
# The organization rule this guards: borrow how a product solves a problem, never copy its look.
LOOK_COPY = re.compile(r"\b(look(s)? (just )?like|same (style|look|design) as|clone|copy (the|its) "
                       r"(look|style|design)|pixel[- ]perfect)\b", re.I)
BRIEF_TEMPLATE = """# Design brief: <screen or flow>

- User: <who uses it, in their words>
- Frequency: <first-time | occasional | daily>
- Job: <the one thing they must get done here>
- Worst mistake: <the costliest error they could make here>
- Data: empty=<what an empty view shows>, typical=<a normal amount>, max=<the largest real case>
- Success signal: <what you would measure to know it works>

## References

Three or more products or patterns that solve the same problem, and what to borrow from each.
Borrow how they solve it (structure, flow, states), never their look. Or one line: none: <reason>.

- <product or pattern>: <what we take>
- <product or pattern>: <what we take>
- <product or pattern>: <what we take>
"""

LOG_HEADING = "## Taste log"
# An existing "## Taste Log" or "### Taste log" is the same section, not a reason to add a second.
LOG_HEADING_RE = re.compile(r"^#{2,3}\s+taste log\s*$", re.I)
HEADING = re.compile(r"^(#{1,6})\s")
LOG_INTRO = ("Rules learned from designs the owner rejected. Read before any UI work; "
             "add one with `100x design_taste log add`.")
LOG_HEADER = "| id | rule | why | source |\n|---|---|---|---|"
LOG_ROW = re.compile(r"^\|\s*(T\d+)\s*\|(.*)\|(.*)\|(.*)\|\s*$")
NEAR_DUPLICATE = 0.7
STOPWORDS = frozenset("a an the and or of to in on for with is are be never always use not no "
                      "it its this that over under".split())

UI_NOUN = re.compile(r"\b(ui|ux|design|layout|screen|page|button|filters?|sidebar|nav\w*|menu|"
                     r"modal|dialog|card|fonts?|colou?rs?|spacing|mobile|scroll\w*|mock\w*|theme|"
                     r"dashboard|form|header|footer|tabs?|icons?|preview|landing|hero|visuals?|carousels?|"
                     r"templates?|hover\w*|thumbnails?|labels?|cta|screenshots?|artifacts?|"
                     r"animation\w*|subtitles?|captions?)\b", re.I)
REJECTION = re.compile(r"(didn['’]?t like|don['’]?t like|do not like|not (good|clear|nice|great|"
                       r"intuitive|readable)|clutter\w*|confus\w*|hard to (understand|read|use|"
                       r"find|follow)|ugly|generic|boring|too (long|big|small|much|busy|many|"
                       r"dense|plain)|doesn['’]?t (match|look|have|fit)|not (match\w*|consistent)|"
                       r"inconsistent|messy|overwhelm\w*|bad (ui|ux|design|experience)|"
                       r"not a good|getting (hidden|lost|cut|scrolled)|disappear\w*|"
                       r"looks? (off|wrong|cheap|dated|old))",
                       re.I)
MINE_CHARS = 280
# Hosts that relay a child agent's result as a user turn; the person did not type these.
RELAY_PREFIXES = ("Delegated task ", "The thread you launched", "[T3 Code", "<task-notification",
                  "Context handoff")
SENTENCE = re.compile(r"(?<=[.!?])\s+|\n+|\.\.+\s*")

COMPONENT_EXT = (".tsx", ".jsx", ".vue", ".svelte")
SKIP_DIRS = frozenset({"node_modules", ".git", "dist", "build", ".next", "out", "coverage",
                       "storybook-static", ".turbo", "vendor", "__pycache__"})
DEFINITION = re.compile(r"^\s*export\s+(?:default\s+)?(?:function|const|class)\s+([A-Z]\w*)", re.M)
# shadcn/ui writes `function Button(...)` and ends the file with `export { Button, buttonVariants }`.
EXPORT_LIST = re.compile(r"^\s*export\s*\{([^}]*)\}", re.M)
FAMILIES = {
    "button": ("button", "btn", "iconbutton", "cta"),
    "input": ("input", "textfield", "textinput", "field"),
    "textarea": ("textarea",),
    "select": ("select", "dropdown", "combobox"),
    "dialog": ("modal", "dialog", "drawer", "sheet"),
    "card": ("card", "panel", "tile"),
    "badge": ("badge", "chip", "tag", "pill"),
    "table": ("table", "datatable", "grid"),
    "tabs": ("tabs", "tabbar"),
    "toast": ("toast", "snackbar", "notification"),
    "tooltip": ("tooltip", "popover"),
    "checkbox": ("checkbox",),
    "switch": ("switch", "toggle"),
    "avatar": ("avatar",),
}
NAME_NOISE = re.compile(r"^(custom|base|app|my|ui|styled|new|old|simple|primary|secondary|"
                        r"ghost|outline|shared|common)|(v?\d+|new|old|styled|component|ui)$", re.I)
# A JSX {...} attribute can hold "=>" (onChange={(e) => ...}), which a plain [^>]* stops at.
TAG_BODY = r"(?:[^>{]|\{[^}]*\})*"
RAW_ELEMENT = {"button": re.compile(rf"<button\b{TAG_BODY}>", re.S),
               "input": re.compile(rf"<input\b{TAG_BODY}>", re.S)}
# Checkboxes, radios, sliders, file and colour pickers, and hidden fields are not text inputs:
# a shared <Input> does not replace them, so counting them as "raw" is a false positive.
NON_TEXT_INPUT = re.compile(r"""\btype\s*=\s*[{"'`]*\s*["'`]?(checkbox|radio|hidden|range|file|color)\b""", re.I)
# A class-based system (btn-primary, button--ghost) is a shared component too, written as CSS.
SHARED_CLASS = re.compile(r"class(Name)?\s*=\s*[{\"'`][^>]*\b(btn|button|input|field|form-control)"
                          r"[-_\w]*", re.S)


def fail(message, code=2):
    sys.stderr.write(f"design_taste: {message}\n")
    sys.exit(code)


def repo_root(start="."):
    return _paths.git_root(start)[0]


def write_inside(path, text):
    """Write only inside the git repository that holds `path` (or the cwd's, for a new folder)."""
    path = Path(path).resolve()
    anchor = next((p for p in [path.parent, *path.parents] if p.exists()), Path.cwd())
    root, in_git = _paths.git_root(anchor)
    if require_git_root(in_git, "design_taste", anchor):
        sys.exit(2)
    return _paths.safe_write_text(path, text, root, origin="design_taste")


# ---------- brief ----------

def parse_brief(text):
    fields, references, section = {}, [], None
    for line in text.splitlines():
        heading = re.match(r"^#{2,}\s+(.*)", line)
        if heading:
            section = heading.group(1).strip().lower()
            continue
        item = re.match(r"^\s*[-*]\s+(.*)", line)
        if not item:
            continue
        body = item.group(1).strip()
        if section == "references":
            references.append(body)
            continue
        key, sep, value = body.partition(":")
        if sep and key.strip() in BRIEF_FIELDS:
            fields[key.strip()] = value.strip()
    return fields, references


def check_brief(text):
    errors, warnings = [], []
    fields, references = parse_brief(text)
    for name in BRIEF_FIELDS:
        value = fields.get(name)
        if value is None:
            errors.append(f"missing field: {name}")
        elif PLACEHOLDER.search(value):
            errors.append(f"{name}: still a placeholder ({value[:60]})")
    frequency = fields.get("Frequency", "").lower()
    if frequency and not PLACEHOLDER.search(frequency) and frequency not in FREQUENCIES:
        errors.append(f"Frequency must be one of {', '.join(FREQUENCIES)} (it decides which "
                      f"rules apply: a wizard helps a first-time user and slows a daily one)")
    data = fields.get("Data", "")
    if data and not PLACEHOLDER.search(data):
        for key in DATA_KEYS:
            if not re.search(rf"\b{key}\s*=\s*\S", data):
                errors.append(f"Data needs {key}=... (design for the empty, typical and largest case)")
    if len(references) == 1 and re.match(r"none\s*:\s*\S", references[0], re.I):
        warnings.append("no references: " + references[0][5:].strip())
    else:
        real = [r for r in references if not PLACEHOLDER.search(r)]
        if len(real) < MIN_REFERENCES:
            errors.append(f"References: {len(real)} filled, need {MIN_REFERENCES} "
                          f"('product or pattern: what we take'), or one line 'none: <reason>'")
        for ref in real:
            name, sep, take = ref.partition(":")
            if not sep or not take.strip():
                errors.append(f"reference without what we take from it: {ref[:60]}")
            if LOOK_COPY.search(ref):
                errors.append(f"reference copies a look, borrow a pattern instead: {ref[:60]}")
    return errors, warnings


def cmd_brief(args):
    path = Path(args.file)
    if args.action == "new":
        if path.exists():
            fail(f"{path} exists; edit it or pick another name")
        write_inside(path, BRIEF_TEMPLATE)
        print(f"wrote {path}; fill every <...>, then run: 100x design_taste brief check {path}")
        return 0
    if not path.is_file():
        fail(f"no brief at {path} (create one: 100x design_taste brief new {path})")
    errors, warnings = check_brief(path.read_text(encoding="utf-8", errors="replace"))
    for w in warnings:
        print(f"  WARN  {w}")
    for e in errors:
        print(f"  FAIL  {e}")
    print(f"design_taste brief: {len(errors)} errors, {len(warnings)} warnings")
    return 1 if errors else 0


# ---------- taste log ----------

def default_design(arg):
    if arg:
        return Path(arg)
    return repo_root() / "DESIGN.md"


def cell(text):
    return " ".join(str(text).replace("|", "/").split())


def log_span(lines):
    """(heading index, end index) of the taste log section, or None."""
    start = next((i for i, l in enumerate(lines) if LOG_HEADING_RE.match(l.strip())), None)
    if start is None:
        return None
    # The section ends at the next heading of its own level or higher; "### Lists" inside a
    # "## Taste log" is part of it.
    level = len(HEADING.match(lines[start].strip()).group(1))
    end = next((i for i in range(start + 1, len(lines))
                if (h := HEADING.match(lines[i])) and len(h.group(1)) <= level), len(lines))
    return start, end


def parse_log(text):
    lines = text.splitlines()
    span = log_span(lines)
    rows = []
    for line in lines[span[0] + 1:span[1]] if span else ():
        match = LOG_ROW.match(line)
        if match:
            rows.append({"id": match.group(1), "rule": match.group(2).strip(),
                         "why": match.group(3).strip(), "source": match.group(4).strip()})
    return rows


def tokens(text):
    return {w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOPWORDS}


def similarity(a, b):
    left, right = tokens(a), tokens(b)
    return len(left & right) / len(left | right) if left | right else 0.0


def malformed_rows(text):
    """Table lines inside the log that are not the header, the divider or a `| Tn | rule | why |
    source |` row: parse_log skips them, so without this a broken row would vanish silently."""
    lines = text.splitlines()
    span = log_span(lines)
    problems = []
    for number, line in enumerate(lines[span[0] + 1:span[1]] if span else (), span[0] + 2 if span else 0):
        stripped = line.strip()
        if not stripped.startswith("|") or LOG_ROW.match(line) or re.fullmatch(r"\|[\s:|-]+\|", stripped) \
                or stripped.lower().replace(" ", "").startswith("|id|rule|"):
            continue
        problems.append(f"line {number}: not a `| Tn | rule | why | source |` row: {stripped[:60]}")
    return problems


def log_problems(rows):
    problems, seen = [], set()
    for row in rows:
        if row["id"] in seen:
            problems.append(f"{row['id']}: id used twice")
        seen.add(row["id"])
        for key in ("rule", "why"):
            if not row[key] or PLACEHOLDER.search(row[key]):
                problems.append(f"{row['id']}: empty or placeholder {key}")
    for i, a in enumerate(rows):
        for b in rows[i + 1:]:
            if similarity(a["rule"], b["rule"]) >= NEAR_DUPLICATE:
                problems.append(f"{a['id']} and {b['id']}: near-duplicate rules; merge them")
    return problems


def add_row(text, rule, why, source):
    rows = parse_log(text)
    for row in rows:
        if similarity(row["rule"], rule) >= NEAR_DUPLICATE:
            fail(f"already logged as {row['id']}: {row['rule']}", code=1)
    next_id = 1 + max((int(r["id"][1:]) for r in rows), default=0)
    line = f"| T{next_id} | {cell(rule)} | {cell(why)} | {cell(source)} |"
    lines = text.splitlines()
    span = log_span(lines)
    if span is None:
        block = ["", LOG_HEADING, "", LOG_INTRO, "", *LOG_HEADER.splitlines(), line]
        return ("\n".join(lines).rstrip() + "\n" + "\n".join(block) + "\n").lstrip("\n"), f"T{next_id}"
    start, end = span
    last_row = max((i for i in range(start, end) if lines[i].lstrip().startswith("|")), default=None)
    if last_row is None:
        insert, new = end, ["", *LOG_HEADER.splitlines(), line]
    else:
        insert, new = last_row + 1, [line]
    lines[insert:insert] = new
    return "\n".join(lines) + "\n", f"T{next_id}"


def design_sentence(text):
    """Loose mode: the first sentence naming a design noun, rejection cue or not. Most
    corrections are standards ("share the draft design first"), not complaints, so the
    agent reads these and distils the lasting ones."""
    return next((part for part in SENTENCE.split(text) if UI_NOUN.search(part)), "")


def rejecting_sentence(text):
    """The first sentence holding both a design noun and a rejection cue, or "". Across
    sentences the two are usually unrelated ("the UI is fine. The API is too slow")."""
    return next((part for part in SENTENCE.split(text)
                 if UI_NOUN.search(part) and REJECTION.search(part)), "")


def assistant_prose(session_file):
    """Lower-cased text blocks the assistant wrote (not tool calls, not tool output)."""
    try:
        handle = session_file.open(encoding="utf-8", errors="replace")
    except OSError:
        return
    with handle:
        for line in handle:
            if '"assistant"' not in line:
                continue
            try:
                row = json.loads(line)
            except ValueError:
                continue
            content = (row.get("message") or {}).get("content") if isinstance(row, dict) else None
            if not isinstance(content, list) or row.get("isSidechain"):
                continue
            for block in content:
                if isinstance(block, dict) and block.get("type") == "text":
                    yield str(block.get("text", "")).lower()


def find_rejections(roots, paths, since, limit, mentions=(), loose=False):
    """(newest `limit` candidates, total found)."""
    from facts_mine import is_inside, iter_typed_rows, shown
    from session_find import iter_sessions
    seen, found = set(), []
    for root in roots:
        for session_file in iter_sessions(root):
            typed = list(iter_typed_rows(session_file, RELAY_PREFIXES))
            # Feedback on an app is often typed in a session started elsewhere (a parent
            # folder, the tooling repo, a deleted worktree), so a session counts when the
            # person or the assistant's prose names the project, or it ran in a folder named
            # after it. Tool output and injected workspace listings name every project, so
            # they do not count.
            named = bool(mentions) and (
                any(term in f"{cwd} {text}".lower() for _, cwd, text in typed for term in mentions)
                or any(term in prose for prose in assistant_prose(session_file) for term in mentions))
            for stamp, cwd, text in typed:
                inside = is_inside(cwd, paths)
                if since and stamp[:10] < since or not (inside or named):
                    continue
                sentence = (design_sentence if loose else rejecting_sentence)(text)
                if not sentence:
                    continue
                key = (stamp, text[:200])
                if key in seen:
                    continue
                seen.add(key)
                found.append({"timestamp": stamp, "sentence": shown(sentence, MINE_CHARS),
                              "text": shown(text, MINE_CHARS),
                              "matched_by": "folder" if inside else "mention"})
    found.sort(key=lambda r: r["timestamp"], reverse=True)
    return found[:limit], len(found)


def cmd_log(args):
    design = default_design(args.design)
    if args.action == "mine":
        from facts_mine import project_paths
        from session_find import resolve_roots
        roots = resolve_roots(args.roots)
        if not roots:
            # Zero candidates would read as "the owner never complained".
            fail("no session directory found (checked: "
                 f"{args.roots or '~/.claude/projects, ~/.cc-1/projects'}); nothing was mined")
        paths = project_paths(Path(args.project).expanduser())
        mentions = tuple(t.strip().lower() for t in (args.mention or "").split(",") if t.strip())
        items, total = find_rejections(roots, paths, args.since, args.limit, mentions, args.loose)
        if args.json:
            print(json.dumps({"project_paths": paths, "total": total, "items": items}, indent=2))
            return 0
        for item in items:
            via = "  (named)" if item["matched_by"] == "mention" else ""
            print(f"{item['timestamp'][:10]}  {item['sentence']}{via}")
        more = f" (newest first; raise --limit or set --since for the other {total - len(items)})" \
            if total > len(items) else ""
        print(f"\n{len(items)} of {total} candidates shown{more}. Suggestions only: turn each "
              f"lasting one into a general rule with `100x design_taste log add --rule ... --why "
              f"...`; never copy customer or personal data into a rule.")
        return 0
    text = design.read_text(encoding="utf-8", errors="replace") if design.is_file() else ""
    if args.action == "add":
        if not args.rule or not args.why:
            fail("log add needs --rule and --why")
        if not design.is_file():
            # A DESIGN.md holding only the log makes `design_theme resolve` drop the default
            # theme, so the next UI task would build against a contract with no tokens.
            fail(f"no {design}: write the design contract first (`100x design_theme init <id>`, "
                 f"or a DESIGN.md that names the project's own tokens), then log add", code=1)
        source = args.source or f"user, {datetime.now(timezone.utc):%Y-%m-%d}"
        new_text, new_id = add_row(text, args.rule, args.why, source)
        write_inside(design, new_text)
        print(f"added {new_id} to {design}")
        return 0
    rows = parse_log(text)
    if args.action == "show":
        if not rows:
            print(f"no taste log in {design}")
        for row in rows:
            print(f"{row['id']}  {row['rule']}  (why: {row['why']})")
        return 0
    problems = log_problems(rows) + malformed_rows(text)
    for p in problems:
        print(f"  FAIL  {p}")
    print(f"design_taste log: {len(rows)} rules, {len(problems)} problems")
    return 1 if problems else 0


# ---------- components ----------

def family_of(name):
    """(family, core name) or (None, core). Button2 and CustomButton share the core "button";
    IconButton keeps "iconbutton": same family for display, but a different component."""
    core = name.lower()
    while True:
        stripped = NAME_NOISE.sub("", core)
        if stripped == core or not stripped:
            break
        core = stripped
    for family, words in FAMILIES.items():
        if core in words:
            return family, core
    return None, core


def defined_names(text):
    names = DEFINITION.findall(text)
    for group in EXPORT_LIST.findall(text):
        for part in group.split(","):
            name = part.strip().removeprefix("type ").split(" as ")[0].strip()
            if re.fullmatch(r"[A-Z]\w*", name) and re.search(
                    rf"^\s*(?:export\s+)?(?:default\s+)?(?:function|const|class)\s+{name}\b",
                    text, re.M):
                names.append(name)
    return names


def changed_ui_files(root, base):
    """Files under root (relative to it) that differ from `base`, untracked included."""
    from _mutation_guard import changed_files
    top = repo_root(root)
    here = os.getcwd()
    os.chdir(top)
    try:
        added, modified = changed_files(base, "design_taste")
    finally:
        os.chdir(here)
    changed = set()
    for rel in added + modified:
        path = (top / rel).resolve()
        if path == root or root in path.parents:
            changed.add(str(path.relative_to(root)))
    return changed


def iter_ui_files(root):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".")]
        for name in filenames:
            if name.endswith(COMPONENT_EXT) and ".test." not in name and ".stories." not in name:
                yield Path(dirpath) / name


def inventory(root):
    definitions, sources = defaultdict(list), {}
    for path in iter_ui_files(root):
        text = path.read_text(encoding="utf-8", errors="replace")
        sources[path] = text
        names = defined_names(text)
        if path.suffix in (".vue", ".svelte"):
            names.append(path.stem)
        for name in dict.fromkeys(names):
            family, core = family_of(name)
            if family:
                definitions[family].append({"name": name, "core": core,
                                            "file": str(path.relative_to(root))})
    families = []
    for family, defs in sorted(definitions.items()):
        files = sorted({d["file"] for d in defs})
        used = {d["name"]: sum(len(re.findall(rf"<{re.escape(d['name'])}\b", t))
                               for t in sources.values()) for d in defs}
        by_core = defaultdict(set)
        for d in defs:
            by_core[d["core"]].add(d["file"])
        repeated = sorted(core for core, where in by_core.items() if len(where) > 1)
        dup_files = sorted({f for core in repeated for f in by_core[core]})
        families.append({"family": family, "definitions": defs, "files": files,
                         "uses": used, "duplicate": bool(repeated), "duplicate_files": dup_files})
    raw, unshared, unshared_files = [], [], []
    for family, pattern in RAW_ELEMENT.items():
        home = {d["file"] for d in definitions.get(family, [])}
        total = classed = files = 0
        for path, text in sources.items():
            rel = str(path.relative_to(root))
            if rel in home:
                continue
            tags = [t for t in pattern.findall(text)
                    if not (family == "input" and NON_TEXT_INPUT.search(t))]
            if not tags:
                continue
            with_class = sum(1 for t in tags if SHARED_CLASS.search(t))
            total, classed, files = total + len(tags), classed + with_class, files + 1
            if home:
                raw.append({"element": family, "file": rel, "count": len(tags)})
            else:
                unshared_files.append((rel, len(tags) - with_class))
        if total and not home:
            unshared.append({"element": family, "count": total, "files": files,
                             "with_shared_class": classed})
    raw.sort(key=lambda r: -r["count"])
    return {"root": str(root), "families": families, "raw_elements": raw,
            "no_shared_component": unshared, "unshared_files": unshared_files}


def cmd_components(args):
    root = Path(args.dir).resolve()
    if not root.is_dir():
        fail(f"not a directory: {root}")
    report = inventory(root)
    duplicates = [f for f in report["families"] if f["duplicate"]]
    raw_files = report["raw_elements"]
    if args.base:
        # Gate only what this change touched; the full listing above stays the inventory.
        changed = changed_ui_files(root, args.base)
        report["changed_since_base"] = sorted(changed)
        duplicates = [f for f in duplicates if changed & set(f["duplicate_files"])]
        raw_files = [r for r in raw_files if r["file"] in changed]
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        for fam in report["families"]:
            names = ", ".join(f"{d['name']} ({d['file']}, {fam['uses'][d['name']]} uses)"
                              for d in fam["definitions"])
            flag = "  DUPLICATE" if fam["duplicate"] else ""
            print(f"{fam['family']:<9}{flag}  {names}")
        for r in report["raw_elements"][:15]:
            print(f"raw <{r['element']}> x{r['count']} in {r['file']} (a shared component exists)")
        for u in report["no_shared_component"]:
            bare = u["count"] - u["with_shared_class"]
            print(f"no shared {u['element']} component: {u['count']} raw <{u['element']}> in "
                  f"{u['files']} files, {u['with_shared_class']} use a shared class, {bare} styled "
                  f"one by one")
        print(f"design_taste components: {len(report['families'])} families, {len(duplicates)} "
              f"defined more than once, {len(report['raw_elements'])} files with raw elements. "
              f"Reuse before creating; a new primitive needs a stated reason.")
        if args.base:
            print(f"since {args.base}: {len(duplicates)} duplicate families and {len(raw_files)} "
                  f"files with raw elements touch changed files")
    if args.base:
        changed = set(report["changed_since_base"])
        bare = sum(1 for path, count in report["unshared_files"] if path in changed and count)
    else:
        bare = sum(u["count"] - u["with_shared_class"] for u in report["no_shared_component"])
    return 1 if args.strict and (duplicates or raw_files or bare) else 0


def parse_args(argv):
    parser = argparse.ArgumentParser(prog="design_taste", description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    brief = commands.add_parser("brief", help="write or check a design brief")
    brief.add_argument("action", choices=("new", "check"))
    brief.add_argument("file")
    log = commands.add_parser("log", help="the taste log in DESIGN.md")
    log.add_argument("action", choices=("add", "show", "check", "mine"))
    log.add_argument("--design", help="DESIGN.md path (default: repo root)")
    log.add_argument("--rule")
    log.add_argument("--why")
    log.add_argument("--source", help="who and when (default: user, today's UTC date)")
    log.add_argument("--project", default=".", help="mine: directory inside the project")
    log.add_argument("--roots", help="mine: comma-separated session 'projects' directories")
    log.add_argument("--mention", help="mine: also sessions started elsewhere that name the "
                     "project, comma-separated (e.g. 'creator-os,creator os')")
    log.add_argument("--since", help="mine: only prompts on or after YYYY-MM-DD")
    log.add_argument("--loose", action="store_true", help="mine: every message naming a design "
                     "noun, not only rejections (higher recall, read them yourself)")
    log.add_argument("--limit", type=int, default=30)
    log.add_argument("--json", action="store_true")
    comps = commands.add_parser("components", help="inventory UI primitives")
    comps.add_argument("dir", nargs="?", default=".")
    comps.add_argument("--strict", action="store_true", help="exit 1 on duplicates or raw elements")
    comps.add_argument("--base", help="with --strict, fail only on files changed since this ref "
                       "(e.g. origin/main); the listing still covers the whole folder")
    comps.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    if getattr(args, "since", None) and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", args.since):
        parser.error("--since must be YYYY-MM-DD")
    return args


def main(argv=None):
    args = parse_args(argv)
    return {"brief": cmd_brief, "log": cmd_log, "components": cmd_components}[args.command](args)


if __name__ == "__main__":
    sys.exit(main())
