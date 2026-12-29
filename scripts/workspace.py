#!/usr/bin/env python3
"""Scaffold, audit and inspect multi-project workspaces.

A workspace is a parent directory holding cooperating repositories, R&D spikes,
worktrees, code reviews and cross-repo playbooks whose standing rules do not belong
inside any single child repository.

    100x workspace init   [dir] [--no-git] [--dry-run]
    100x workspace check  [dir] [--strict] [--json]
    100x workspace status [dir] [--json]
    100x workspace locate [--cwd DIR] [--json]

Exit codes: 0 ok, 1 check failed or no workspace found, 2 usage or safety refusal.
Python stdlib and git only. Never deletes or overwrites existing files.
"""
import argparse
import datetime
import json
import os
import pathlib
import re
import subprocess
import sys

PLUGIN_ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PLUGIN_ROOT / "hooks"))

import _paths
from receipts import read_receipt
from _verify_fingerprint import fingerprint

MARKER = "<!-- 100x:workspace -->"
GIT_TIMEOUT_S = 5
POINTER_MAX_LINES = 12
MIN_PORT = 80
MAX_PORT = 65535
REPO_BUCKETS = ("repos", "projects", "services")
PUSH_DISABLED_TOKENS = ("disabled", "no_push", "no-push", "/dev/null")

WS_TITLE_RX = re.compile(r"^#\s+.*\bworkspace\b", re.I | re.M)
PRECEDENCE_RX = re.compile(
    r"(own|repo|project|child|nested)[^\n]{0,80}"
    r"(AGENTS\.md|CLAUDE\.md|instructions?|conventions?)[^\n]{0,80}"
    r"(wins?|source of truth|authoritative|govern|override)"
    r"|governs\s+\*{0,2}(workspace|between-repo)",
    re.I,
)
PROJECTS_HEADING_RX = re.compile(
    r"^#{2,3}\s+.*\b(projects?|services?|repositor(?:y|ies))\b", re.I | re.M
)
ROUTING_RX = re.compile(
    r"^#{2,3}\s+.*\b(where\b[^\n]*\bgoes|work\s+routing|routing)\b"
    r"|\|\s*goes\s+to\s*\|",
    re.I | re.M,
)
LOCAL_ONLY_RX = re.compile(
    r"\b(local[- ]only|local\s+git\s+only|never\s+push(?:ed)?)\b", re.I
)
MD_LINK_RX = re.compile(r"!?\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
AT_IMPORT_RX = re.compile(r"^@([A-Za-z0-9_./-]+)\s*$", re.M)
SECRET_RX = re.compile(
    r"ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|gho_[A-Za-z0-9]{20,}"
    r"|sk-[A-Za-z0-9_-]{20,}|AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY-----"
)
PIPE_SHELL_RX = re.compile(r"\b(curl|wget)\b[^\n|]*\|\s*(ba)?sh\b", re.I)


def run_git(cwd, *args):
    """Return stripped stdout when git exits 0, else None."""
    try:
        completed = subprocess.run(
            ["git", "-C", str(cwd), *args],
            capture_output=True, text=True, timeout=GIT_TIMEOUT_S,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    return completed.stdout.strip() if completed.returncode == 0 else None


def is_git_ignored(ws_root, target):
    """True when `ws_root`'s git repository ignores `target`."""
    rel = os.path.relpath(target, ws_root)
    for probe in (rel, rel.rstrip("/") + "/"):
        try:
            completed = subprocess.run(
                ["git", "-C", str(ws_root), "check-ignore", "-q", probe],
                capture_output=True, timeout=GIT_TIMEOUT_S,
            )
            if completed.returncode == 0:
                return True
        except (OSError, subprocess.TimeoutExpired):
            return False
    return False


def is_excluded_dir(name):
    low = name.lower()
    return (
        name.startswith(".")
        or name.startswith("ARCHIVE-")
        or "worktree" in low
    )


def list_child_repos(ws_root):
    """Sorted child directories under `ws_root` that carry their own `.git` directory."""
    found = []
    roots = [ws_root] + [ws_root / b for b in REPO_BUCKETS if (ws_root / b).is_dir()]
    seen = set()
    for base in roots:
        try:
            entries = sorted(base.iterdir(), key=lambda p: p.name)
        except OSError:
            continue
        for entry in entries:
            if is_excluded_dir(entry.name) or not entry.is_dir():
                continue
            if (entry / ".git").is_dir():
                real = entry.resolve()
                if real != ws_root.resolve() and real not in seen:
                    seen.add(real)
                    found.append(entry)
    return found


def get_instruction_files(ws_root):
    """(agents_path, claude_path) present in `ws_root`, or None per slot."""
    agents = ws_root / "AGENTS.md"
    claude = next(
        (ws_root / n for n in ("CLAUDE.md", ".claude/CLAUDE.md") if (ws_root / n).is_file()),
        None,
    )
    return (agents if agents.is_file() else None), claude


def get_primary_instruction(ws_root):
    """Primary instruction file for `ws_root` (AGENTS.md preferred over CLAUDE.md)."""
    agents, claude = get_instruction_files(ws_root)
    return agents or claude


def read_unmasked(md_path):
    """Read `md_path` and return (full_text, text_outside_fences)."""
    full = md_path.read_text(encoding="utf-8", errors="replace")
    outside, in_fence = [], False
    for line in full.splitlines():
        stripped = line.lstrip()
        if stripped.startswith("```") or stripped.startswith("~~~"):
            in_fence = not in_fence
            continue
        if not in_fence:
            outside.append(line)
    return full, "\n".join(outside)


def is_workspace_root(candidate):
    """True when `candidate` is a multi-project workspace root, never a plain repo."""
    try:
        real = candidate.resolve()
    except OSError:
        return False
    home = pathlib.Path.home().resolve()
    if not real.is_dir() or real in (home, pathlib.Path("/")):
        return False
    if (real / ".100x-workspace.json").is_file():
        return True
    inst = get_primary_instruction(real)
    if inst is None:
        return False
    full, _ = read_unmasked(inst)
    if MARKER in full:
        return True
    repos = list_child_repos(real)
    has_own_git = (real / ".git").exists()
    if repos and (not has_own_git or any(is_git_ignored(real, r) for r in repos)):
        return True
    if not has_own_git and WS_TITLE_RX.search(full):
        return True
    if has_own_git and WS_TITLE_RX.search(full):
        gi = real / ".gitignore"
        if gi.is_file() and "worktree" in gi.read_text(errors="replace").lower():
            return True
    return False


def find_main_checkout(cwd):
    """Main working tree for `cwd` (resolves linked worktrees via --git-common-dir)."""
    common = run_git(cwd, "rev-parse", "--path-format=absolute", "--git-common-dir")
    if not common:
        raw = run_git(cwd, "rev-parse", "--git-common-dir")
        if raw:
            common = str((pathlib.Path(cwd) / raw).resolve())
    if not common:
        return None
    common_path = pathlib.Path(common).resolve()
    if common_path.name == ".git":
        return common_path.parent
    top = run_git(cwd, "rev-parse", "--show-toplevel")
    return pathlib.Path(top).resolve() if top else None


def walk_for_workspace(start):
    """Nearest enclosing workspace root above `start` (stopping before $HOME and /)."""
    home = pathlib.Path.home().resolve()
    for folder in (start, *start.parents):
        if folder in (home, pathlib.Path("/")):
            break
        if is_workspace_root(folder):
            return folder
    return None


def find_workspace(start_dir):
    """Locate workspace for `start_dir`: direct ancestor first, then worktree bridge."""
    cur = pathlib.Path(start_dir).expanduser().resolve()
    direct = walk_for_workspace(cur)
    if direct is not None:
        inst = get_primary_instruction(direct)
        return {
            "workspace": str(direct),
            "via": "ancestor",
            "main_repo": None,
            "instructions": str(inst) if inst else None,
        }
    main_repo = find_main_checkout(cur)
    if main_repo is not None and main_repo != cur:
        bridged = walk_for_workspace(main_repo)
        if bridged is not None:
            inst = get_primary_instruction(bridged)
            return {
                "workspace": str(bridged),
                "via": "worktree-bridge",
                "main_repo": str(main_repo),
                "instructions": str(inst) if inst else None,
            }
    return None


# ---------------------------------------------------------------- init templates

def build_project_rows(repos, protos):
    rows = []
    for repo in repos:
        rel = repo.name
        remotes = (run_git(repo, "remote") or "").split()
        git_col = "remote configured" if remotes else "**local-only**, never pushed"
        own = next(
            (f"`{rel}/{n}`" for n in ("AGENTS.md", "CLAUDE.md", "README.md")
             if (repo / n).is_file()),
            f"`{rel}/AGENTS.md`",
        )
        rows.append(f"| [{rel}/]({rel}/) | service / project | {git_col} | {own} |")
    for proto in protos:
        rows.append(f"| [{proto.name}/]({proto.name}/) | prototype / untracked | none | — |")
    if not rows:
        rows.append("| `example-service/` | primary service (replace on clone) | remote | `example-service/AGENTS.md` |")
    rows.append("| [docs/](docs/INDEX.md) | cross-project decisions, services and architecture | workspace git | — |")
    rows.append("| [research/](research/INDEX.md) | R&D spikes (`<YYYY-MM-DD>-<topic>/`) before they become repos | workspace git | — |")
    return "\n".join(rows)


def render_agents_md(ws_name, repos, protos):
    proj_table = build_project_rows(repos, protos)
    first_repo = repos[0].name if repos else "example-service"
    return "\n".join([
        MARKER,
        f"# {ws_name} workspace",
        "",
        f"**The answer:** cross-project orchestration, routing, ports and shared boundaries "
        f"for `{ws_name}`. Each child repository's own `AGENTS.md`/`CLAUDE.md` is authoritative "
        f"for its internal code conventions — link to it, never duplicate its rules here.",
        "",
        "## Projects",
        "",
        "| Folder | Role | Git policy | Own instructions |",
        "|---|---|---|---|",
        proj_table,
        "",
        "## Where new work goes",
        "",
        "| Work | Goes to |",
        "|---|---|",
        f"| Feature or bug in `{first_repo}` | `worktrees/{first_repo}/<issue>-<slug>/` on a feature branch |",
        "| An idea or benchmark not ready for a repo | `research/<YYYY-MM-DD>-<topic>/` (question and verdict at top) |",
        "| Cross-project ADR, PRD, RCA or lesson | `docs/engineering/` via `100x decide`, `prd`, `rca`, `learn` |",
        "| PR review artifacts | `code-review/<repo>/` via `100x pr_review` |",
        "| New standalone repository | sibling folder here + row in Projects + entry in `.gitignore` |",
        "",
        "State which project and branch/lane a request belongs to before editing; ask only when two fit.",
        "",
        "## Services and ports",
        "",
        "| Service | Port | Runs from | Start / health check |",
        "|---|---|---|---|",
        f"| `{first_repo}` | — | `{first_repo}/` | see `{first_repo}/README.md` |",
        "",
        "Worktrees use offset ports and never hijack main or production listeners. Kill only a PID "
        "you started and captured; never kill by process name.",
        "",
        "## Hard boundaries",
        "",
        "- **Scoped diffs:** keep changes inside the target repo/worktree; no drive-by edits across sibling repos. `[review]`",
        "- **Worktrees stay inside `worktrees/<repo>/<slug>/`:** keeps ancestor instructions loaded; `ARCHIVE-*` worktrees are frozen history. `[lint: workspace check]`",
        "- **Local-only repos never push:** any repo marked `local-only` has no push remote or sets `pushurl = DISABLED`. `[lint: workspace check]`",
        "- **Secrets and local harnesses stay out of git:** `.env*` and `.local-*/` are never read into chat or committed. `[lint: workspace check]`",
        "- **No AI attribution or process narration** in commits, PR bodies or comments. `[review]`",
        "",
        "## Verify",
        "",
        "```bash",
        "100x workspace check .     # <1s: links, repos, gitignore, worktrees, ports",
        "100x workspace status .    # <1s: branch, dirty, sync and receipt per checkout",
        "```",
        "",
    ])


def render_readme(ws_name, repos):
    first_repo = repos[0].name if repos else "example-service"
    return "\n".join([
        f"# {ws_name} workspace",
        "",
        f"**The answer:** parent workspace for `{ws_name}` projects, R&D spikes and worktrees. "
        f"Agent rules live in [AGENTS.md](AGENTS.md).",
        "",
        "## Start here",
        "",
        "| I want to... | Go to |",
        "|---|---|",
        f"| Work on `{first_repo}` | `{first_repo}/` (worktrees under `worktrees/{first_repo}/`) |",
        "| Start an R&D spike | [research/INDEX.md](research/INDEX.md) |",
        "| Read cross-project docs and decisions | [docs/INDEX.md](docs/INDEX.md) |",
        "| Check workspace health and active branches | `100x workspace check .` and `100x workspace status .` |",
        "",
        "## Contents",
        "",
        "| Path | Answers |",
        "|---|---|",
        "| [AGENTS.md](AGENTS.md) | Projects, work routing, ports, hard boundaries |",
        "| [docs/INDEX.md](docs/INDEX.md) | Cross-project architecture, services and engineering records |",
        "| [research/INDEX.md](research/INDEX.md) | Dated R&D experiments (`<YYYY-MM-DD>-<topic>/`) |",
        "",
    ])


def render_gitignore(repos, protos):
    lines = [
        "# Child repositories and untracked prototypes have their own lifecycle.",
    ]
    for folder in [*repos, *protos]:
        lines.append(f"/{folder.name}/")
    lines += [
        "",
        "# Ephemeral workspace zones (never committed to workspace docs git).",
        "/worktrees/",
        "/*-worktrees/",
        "/ARCHIVE-*/",
        "/code-review/",
        "/.local-*/",
        ".DS_Store",
        "",
    ]
    return "\n".join(lines)


def discover_prototypes(ws_root, repo_set):
    reserved = {"docs", "research", "playbooks", "ops", "worktrees", "code-review"}
    protos = []
    for entry in sorted(ws_root.iterdir(), key=lambda p: p.name):
        if not entry.is_dir() or is_excluded_dir(entry.name):
            continue
        if entry.name in reserved or entry.resolve() in repo_set:
            continue
        protos.append(entry)
    return protos


def build_init_files(ws_name, repos, protos, include_git):
    today = datetime.date.today().isoformat()
    planned = [
        ("AGENTS.md", render_agents_md(ws_name, repos, protos)),
        ("CLAUDE.md", "@AGENTS.md\n"),
        ("README.md", render_readme(ws_name, repos)),
        ("docs/INDEX.md",
         "[← Workspace](../README.md)\n\n# Docs\n\n"
         "**The answer:** cross-project docs and `docs/engineering/` records.\n"),
        ("research/INDEX.md",
         f"[← Workspace](../README.md)\n\n# Research\n\n"
         f"**The answer:** R&D experiments not yet ready for a repository (`{today}-<topic>/`).\n"),
    ]
    if include_git:
        planned.append((".gitignore", render_gitignore(repos, protos)))
        planned.append((".100x.json", '{\n  "schema": 1,\n  "root": "docs/engineering"\n}\n'))
    return planned


def run_init(args):
    ws_root = pathlib.Path(args.dir).expanduser().resolve()
    home = pathlib.Path.home().resolve()
    if ws_root in (home, pathlib.Path("/")):
        print(f"100x workspace init: refusing to initialize {ws_root}", file=sys.stderr)
        return 2
    if not args.dry_run:
        ws_root.mkdir(parents=True, exist_ok=True)
    repos = list_child_repos(ws_root) if ws_root.is_dir() else []
    protos = discover_prototypes(ws_root, {r.resolve() for r in repos}) if ws_root.is_dir() else []
    planned = build_init_files(ws_root.name, repos, protos, include_git=not args.no_git)

    if not args.no_git and not (ws_root / ".git").exists():
        if args.dry_run:
            print(f"would run: git init {ws_root}")
        else:
            completed = subprocess.run(
                ["git", "-C", str(ws_root), "init", "-q"],
                capture_output=True, text=True,
            )
            if completed.returncode != 0:
                print(f"100x workspace init: git init failed: {completed.stderr.strip()}", file=sys.stderr)
                return 2

    created, kept = [], []
    for rel, content in planned:
        dest = ws_root / rel
        if dest.exists() or os.path.islink(dest):
            kept.append(rel)
            continue
        if args.dry_run:
            print(f"would create {rel}")
        else:
            _paths.safe_write_text(dest, content, ws_root, "workspace init")
            created.append(rel)

    if not args.dry_run:
        print(f"workspace initialized at {ws_root}: {len(created)} created, {len(kept)} existing kept")
        for rel in created:
            print(f"  created  {rel}")
        for rel in kept:
            print(f"  kept     {rel}")
    return 0


# ---------------------------------------------------------------- check helpers

def is_pointer_doc(doc_path, target_name):
    if os.path.islink(doc_path):
        return True
    lines = doc_path.read_text(encoding="utf-8", errors="replace").splitlines()
    return len(lines) <= POINTER_MAX_LINES and target_name in "\n".join(lines)


def check_pointer_and_sections(ws_root, findings):
    agents, claude = get_instruction_files(ws_root)
    if not agents and not claude:
        findings.append(("error", "W-instructions",
                         "no AGENTS.md or CLAUDE.md at workspace root",
                         "run `100x workspace init .`"))
        return None, ""
    if agents and claude:
        if not (is_pointer_doc(claude, "AGENTS.md") or is_pointer_doc(agents, "CLAUDE.md")):
            findings.append(("error", "W-drift",
                             "both AGENTS.md and CLAUDE.md are full documents",
                             "keep rules in AGENTS.md and make CLAUDE.md a one-line `@AGENTS.md` pointer"))
    elif claude and not agents:
        findings.append(("warn", "W-pointer",
                         "CLAUDE.md exists without AGENTS.md (non-Claude harnesses miss workspace rules)",
                         "move root instructions to AGENTS.md and set CLAUDE.md to `@AGENTS.md`"))
    primary = agents or claude
    _, unmasked = read_unmasked(primary)
    if claude and agents and is_pointer_doc(agents, "CLAUDE.md"):
        _, unmasked = read_unmasked(claude)
    if not PRECEDENCE_RX.search(unmasked):
        findings.append(("error", "W-precedence",
                         f"{primary.name} does not state that child repo instructions win on repo internals",
                         "state explicitly that each project's own AGENTS.md/CLAUDE.md wins inside that repo"))
    if not PROJECTS_HEADING_RX.search(unmasked):
        findings.append(("error", "W-projects",
                         f"{primary.name} has no `## Projects` / `## Services` inventory section",
                         "add a Projects table naming each folder, git policy and child instruction file"))
    if not ROUTING_RX.search(unmasked):
        findings.append(("error", "W-routing",
                         f"{primary.name} has no `## Where new work goes` routing section or `Goes to` table",
                         "add a routing table mapping request types to repo, branch/lane and R&D folder"))
    return primary, unmasked


def check_links_and_secrets(ws_root, findings):
    for name in ("AGENTS.md", "CLAUDE.md", "README.md"):
        doc = ws_root / name
        if not doc.is_file():
            continue
        full, unmasked = read_unmasked(doc)
        if SECRET_RX.search(full):
            findings.append(("error", "W-secrets",
                             f"{name} contains a token or private-key pattern",
                             f"remove credentials from {name}"))
        if PIPE_SHELL_RX.search(full):
            findings.append(("error", "W-egress",
                             f"{name} pipes curl/wget into a shell",
                             f"remove remote shell execution from {name}"))
        targets = [m.group(1) for m in MD_LINK_RX.finditer(unmasked)]
        targets += [m.group(1) for m in AT_IMPORT_RX.finditer(unmasked)]
        for raw in targets:
            if raw.startswith(("http://", "https://", "mailto:", "#")):
                continue
            clean = raw.split("#", 1)[0].split("?", 1)[0]
            if clean and not (doc.parent / clean).exists():
                findings.append(("error", "W-missing-path",
                                 f"{name} references missing path `{clean}`",
                                 f"update or remove `{clean}` in {name}"))


def check_repos_and_gitignore(ws_root, unmasked, repos, findings):
    for repo in repos:
        rel = repo.relative_to(ws_root).as_posix()
        if repo.name not in unmasked and rel not in unmasked:
            findings.append(("error", "W-unlisted-repo",
                             f"child git repository `{rel}/` is not listed in workspace instructions",
                             f"add `{rel}/` to the Projects table in AGENTS.md"))
    if not (ws_root / ".git").exists():
        return
    must_ignore = list(repos)
    for entry in sorted(ws_root.iterdir(), key=lambda p: p.name):
        if not entry.is_dir() or entry.name == ".git":
            continue
        if entry.name.startswith((".local-", "ARCHIVE-")) or "worktree" in entry.name.lower():
            must_ignore.append(entry)
    for folder in must_ignore:
        rel = folder.relative_to(ws_root).as_posix()
        if not is_git_ignored(ws_root, folder):
            findings.append(("error", "W-gitignore",
                             f"`{rel}/` is not gitignored by the workspace git repository",
                             f"add `/{rel}/` to {ws_root / '.gitignore'}"))


def has_push_guard(repo):
    hook = repo / ".git" / "hooks" / "pre-push"
    if hook.is_file() and os.access(hook, os.X_OK):
        return True
    remotes = (run_git(repo, "remote") or "").split()
    for rem in remotes:
        push_url = (run_git(repo, "remote", "get-url", "--push", rem) or "").strip()
        if push_url and not any(tok in push_url.lower() for tok in PUSH_DISABLED_TOKENS):
            return False
    return True


def check_local_only_repos(unmasked, repos, findings):
    by_name = {r.name: r for r in repos}
    for line in unmasked.splitlines():
        if not line.lstrip().startswith("|") or not LOCAL_ONLY_RX.search(line):
            continue
        for name, repo in by_name.items():
            if re.search(rf"\b{re.escape(name)}\b", line) and not has_push_guard(repo):
                findings.append((
                    "error", "W-local-only",
                    f"`{name}/` is marked local-only / never-push, but a push remote is active",
                    f"remove its remote or run `git -C {repo} remote set-url --push origin DISABLED`",
                ))


def parse_worktrees(repo):
    """List of {'path': Path, 'branch': str, 'prunable': bool} for `repo`."""
    raw = run_git(repo, "worktree", "list", "--porcelain")
    if not raw:
        return []
    entries = []
    cur = {"branch": "detached", "prunable": False}
    for line in raw.splitlines() + [""]:
        if not line.strip():
            if "path" in cur:
                entries.append(cur)
            cur = {"branch": "detached", "prunable": False}
            continue
        if line.startswith("worktree "):
            cur["path"] = pathlib.Path(line.split(" ", 1)[1].strip())
        elif line.startswith("branch "):
            cur["branch"] = line.split(" ", 1)[1].strip().removeprefix("refs/heads/")
        elif line.startswith("prunable"):
            cur["prunable"] = True
    return entries


def check_repo_worktrees(ws_root, repo, findings):
    real_ws = ws_root.resolve()
    external = []
    for wt in parse_worktrees(repo):
        wt_path = wt["path"]
        if wt["prunable"]:
            findings.append((
                "error", "W-worktree-prunable",
                f"`{repo.name}` has broken/prunable worktree `{wt_path}`",
                f"run `git -C {repo} worktree repair` (after a move) or `worktree prune`",
            ))
            continue
        try:
            real_wt = wt_path.resolve()
        except OSError:
            continue
        if real_wt != real_ws and real_ws not in real_wt.parents:
            external.append(wt_path)
        if wt_path.name.startswith("ARCHIVE-") and wt_path.is_dir():
            if run_git(wt_path, "status", "--porcelain"):
                findings.append((
                    "error", "W-archive-dirty",
                    f"archived worktree `{wt_path.name}` has uncommitted edits",
                    "ARCHIVE-* worktrees are frozen history; move active work to a live worktree",
                ))
    if external:
        extra = f" (+{len(external) - 1} more)" if len(external) > 1 else ""
        findings.append((
            "warn", "W-worktree-external",
            f"`{repo.name}` has {len(external)} worktree(s) outside `{ws_root}` "
            f"(e.g. `{external[0]}`{extra})",
            f"prefer `{ws_root}/worktrees/{repo.name}/` for direct ancestry; "
            f"SessionStart bridges external worktrees via `--git-common-dir`",
        ))


def normalize_service_label(cell_text):
    cleaned = re.sub(r"`|\*+|\[([^\]]+)\]\([^)]+\)", r"\1", cell_text).strip()
    cleaned = re.sub(r"\s*\([^)]*\)\s*$", "", cleaned).strip()
    return cleaned.lower()


def collect_doc_ports(doc, owners):
    _, unmasked = read_unmasked(doc)
    port_col = None
    for line in unmasked.splitlines():
        if not line.lstrip().startswith("|"):
            port_col = None
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if all(re.fullmatch(r"[:\s-]*", c) for c in cells):
            continue
        lower_cells = [c.lower() for c in cells]
        if "port" in lower_cells:
            port_col = lower_cells.index("port")
            continue
        if port_col is None or port_col >= len(cells) or not cells[0]:
            continue
        svc = normalize_service_label(cells[0])
        for digits in re.findall(r"\b(\d{2,5})\b", cells[port_col]):
            port = int(digits)
            if MIN_PORT <= port <= MAX_PORT and svc:
                owners.setdefault(port, set()).add(svc)


def check_port_collisions(ws_root, findings):
    owners = {}
    for doc in (ws_root / "AGENTS.md", ws_root / "CLAUDE.md", ws_root / "docs" / "services.md"):
        if doc.is_file():
            collect_doc_ports(doc, owners)
    for port, svcs in sorted(owners.items()):
        if len(svcs) > 1:
            findings.append((
                "error", "W-port-collision",
                f"port {port} is assigned to multiple services ({', '.join(sorted(svcs))})",
                "give each service and worktree copy a distinct local port",
            ))


def run_check(args):
    ws_root = pathlib.Path(args.dir).expanduser().resolve()
    if not ws_root.is_dir():
        print(f"100x workspace check: {ws_root} is not a directory", file=sys.stderr)
        return 2
    findings = []
    primary, unmasked = check_pointer_and_sections(ws_root, findings)
    repos = list_child_repos(ws_root)
    if primary is not None:
        check_links_and_secrets(ws_root, findings)
        check_repos_and_gitignore(ws_root, unmasked, repos, findings)
        check_local_only_repos(unmasked, repos, findings)
        for repo in repos:
            check_repo_worktrees(ws_root, repo, findings)
        check_port_collisions(ws_root, findings)

    errors = [f for f in findings if f[0] == "error"]
    warns = [f for f in findings if f[0] == "warn"]
    passed = not errors and (not warns if args.strict else True)

    if args.json:
        items = [{"severity": s, "id": cid, "what": w, "fix": fx} for s, cid, w, fx in findings]
        print(json.dumps({
            "ok": passed,
            "workspace": str(ws_root),
            "repos": [r.relative_to(ws_root).as_posix() for r in repos],
            "errors": len(errors),
            "warnings": len(warns),
            "findings": items,
        }, indent=2))
        return 0 if passed else 1

    print(f"workspace check: {ws_root} ({len(repos)} child repo(s))")
    for sev, cid, what, fix in findings:
        tag = "ERROR" if sev == "error" else "WARN "
        print(f"  [{tag}] {cid}: {what}\n          fix: {fix}")
    if not findings:
        print("  ok   all workspace checks passed")
    print(f"\nworkspace check: {len(errors)} error(s), {len(warns)} warning(s)")
    return 0 if passed else 1


# ---------------------------------------------------------------- status & locate

def get_receipt_state(checkout_dir):
    """Fast receipt check: `fresh`, `stale`, or `—` without creating keys or files."""
    try:
        rec = read_receipt(str(checkout_dir))
    except Exception:  # fail-open: status is informational and never fails on malformed receipts
        return "invalid"
    if not rec or not rec.get("checks"):
        return "—"
    cur_fp = fingerprint(str(checkout_dir))
    checks = rec["checks"].values()
    if any(isinstance(c, dict) and c.get("fingerprint") == cur_fp and c.get("exit_code") == 0
           for c in checks):
        return "fresh"
    return "stale"


def build_checkout_row(ws_root, repo_name, wt_path, branch):
    status_lines = (run_git(wt_path, "status", "--porcelain") or "").splitlines()
    dirty = len([l for l in status_lines if l.strip()])
    counts = run_git(wt_path, "rev-list", "--left-right", "--count", "HEAD...@{upstream}")
    if counts and "\t" in counts:
        ahead, behind = counts.split("\t", 1)
        sync = f"+{ahead}/-{behind}"
    else:
        sync = "local"
    try:
        rel = wt_path.resolve().relative_to(ws_root.resolve()).as_posix()
    except ValueError:
        rel = str(wt_path)
    return {
        "repo": repo_name,
        "checkout": rel,
        "branch": branch,
        "dirty": dirty,
        "sync": sync,
        "receipt": get_receipt_state(wt_path),
    }


def run_status(args):
    found = find_workspace(args.dir)
    target = pathlib.Path(found["workspace"]) if found else pathlib.Path(args.dir).expanduser().resolve()
    if not target.is_dir():
        print(f"100x workspace status: {target} is not a directory", file=sys.stderr)
        return 2
    repos = list_child_repos(target)
    if not repos and not found:
        print(f"100x workspace status: no workspace or child repositories at {target}", file=sys.stderr)
        return 1
    rows, archived = [], 0
    for repo in repos:
        for wt in parse_worktrees(repo):
            wt_path = wt["path"]
            if wt["prunable"] or not wt_path.is_dir():
                continue
            if wt_path.name.startswith("ARCHIVE-"):
                archived += 1
                continue
            rows.append(build_checkout_row(target, repo.name, wt_path, wt["branch"]))
    if args.json:
        print(json.dumps({
            "workspace": str(target),
            "archived_skipped": archived,
            "checkouts": rows,
        }, indent=2))
        return 0
    print(f"workspace: {target} ({len(rows)} active checkout(s), {archived} ARCHIVE-* skipped)\n")
    headers = ("REPO", "CHECKOUT", "BRANCH", "DIRTY", "SYNC", "RECEIPT")
    table = [headers] + [
        (r["repo"], r["checkout"], r["branch"], str(r["dirty"]), r["sync"], r["receipt"])
        for r in rows
    ]
    widths = [max(len(row[i]) for row in table) for i in range(len(headers))]
    for idx, row in enumerate(table):
        print("  " + "  ".join(row[i].ljust(widths[i]) for i in range(len(headers))))
        if idx == 0:
            print("  " + "  ".join("-" * widths[i] for i in range(len(headers))))
    return 0


def run_locate(args):
    start = pathlib.Path(args.cwd).expanduser()
    if not start.is_dir():
        print(f"100x workspace locate: {start} is not a directory", file=sys.stderr)
        return 2
    found = find_workspace(start)
    if not found:
        if args.json:
            print(json.dumps({"ok": False, "workspace": None}))
        return 1
    if args.json:
        print(json.dumps({"ok": True, **found}, indent=2))
    else:
        print(found["workspace"])
    return 0


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd")

    p_init = sub.add_parser("init", help="scaffold workspace AGENTS.md, CLAUDE.md, README.md")
    p_init.add_argument("dir", nargs="?", default=".")
    p_init.add_argument("--no-git", action="store_true", help="do not initialize workspace git")
    p_init.add_argument("--dry-run", action="store_true", help="print planned files without writing")

    p_chk = sub.add_parser("check", help="verify workspace instructions, repos, worktrees and ports")
    p_chk.add_argument("dir", nargs="?", default=".")
    p_chk.add_argument("--strict", action="store_true", help="treat warnings as errors")
    p_chk.add_argument("--json", action="store_true")

    p_st = sub.add_parser("status", help="offline status across workspace repos and worktrees")
    p_st.add_argument("dir", nargs="?", default=".")
    p_st.add_argument("--json", action="store_true")

    p_loc = sub.add_parser("locate", help="resolve workspace root from cwd or external worktree")
    p_loc.add_argument("--cwd", default=".")
    p_loc.add_argument("--json", action="store_true")
    return ap


def main(argv=None):
    ap = build_parser()
    args = ap.parse_args(argv)
    dispatch = {
        "init": run_init,
        "check": run_check,
        "status": run_status,
        "locate": run_locate,
    }
    handler = dispatch.get(args.cmd)
    if handler is None:
        ap.print_help(sys.stderr)
        return 2
    return handler(args)


if __name__ == "__main__":
    sys.exit(main())
