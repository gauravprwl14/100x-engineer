#!/usr/bin/env python3
"""Pre-PR check sized to the change, set per workspace, recorded once per commit.

Review, fix and update-the-docs before a PR is the step people forget, and doing all of
it for every commit, or for a one-line fix, is a cost nobody keeps paying. So the work
is sized to the diff, and the sizing lives in a settings file the workspace owns:

    skip   docs-only, or fewer changed code lines than `small_lines`  -> nothing to do
    light  in between                                                 -> docs check only
    full   `large_lines` or more, or a changed file matches `risky`   -> review, fix, docs

Think of an airport lane: a handbag goes through the short lane, a pallet gets the full
scanner, and the sign above the door is set by the airport (the workspace), not by each
traveller.

    pre_pr.py status [--base REF] [--cwd DIR] [--json]
    pre_pr.py docs   [--base REF] [--cwd DIR]
    pre_pr.py record [--base REF] [--cwd DIR] [--reviewed TEXT] [--docs-reason TEXT]

`status` exits 0 when nothing is required (no settings file, mode off, tier skip, or a
record for this commit) and 1 when work is required. `record` writes the proof that the
work was done; it refuses while the tier's requirements are unmet.

The settings file is `.100x-pre-pr.json`, read from the repository and every folder
above it, outermost first, so a workspace sets the rule once and a repo overrides single
keys. No file anywhere means the gate is off. A file found this way must be owned by you
and writable by neither group nor others, as `.100x-done.json` must be: a stranger's file
in a shared parent must not decide what your agent skips. Keys (all optional):

    {"schema": 1, "mode": "block" | "off", "small_lines": 30, "large_lines": 400,
     "risky": ["**/migrations/**"], "docs": ["**/*.md", "docs/**"], "exclude": ["vendor"]}

`*` stays inside one folder, `**` crosses folders, `?` is one character; braces and
brackets are plain text. `risky` adds up across files, so a repo
can add paths but never drop the workspace's; `docs` and `exclude` replace.
`exclude` names child repos, relative to the folder holding the file, that the file does
not apply to (third-party clones, another organisation's repos); it is not inherited.
A linked worktree made outside the workspace still finds the workspace's file, by way of
its primary checkout.
The defaults for the two line counts are placeholders, not measurements: set them from
the workspace's real PR sizes.

What the record is: a forcing function and an audit trail, not proof. Recording is the
agent's own act, so a signature would protect nothing; the value is that the work is
asked for at the one moment a PR is made, in plain words, with the exact files to look
at. The record is bound to the commit (HEAD) and lives in the worktree's git directory,
so two worktrees or sessions never see each other's. A later commit asks again only for
what changed since the record. A record answers for one fork point (merge-base with the
base), so `--base main` and `--base origin/main` are the same PR.

Docs drift is a heuristic: a doc is a candidate when it names a changed file (its path,
or a distinctive file name) or is the README/AGENTS/CLAUDE beside one, and the PR did not
touch it. A tool finds candidates; whether a doc is now false is the agent's judgement.

Exit codes: 0 ok, 1 work required or refused, 2 usage or an invalid settings file.
Python stdlib only.
"""
import argparse, datetime, difflib, json, os, pathlib, re, shlex, stat, subprocess, sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "hooks"))
from receipts import GateError, receipt_path   # noqa: E402
import pr_scope                                # noqa: E402

CONFIG_NAME = ".100x-pre-pr.json"
SCHEMA = 1
KEYS = ("schema", "mode", "small_lines", "large_lines", "risky", "docs", "exclude")
MODES = ("block", "off")
DEFAULT_SMALL_LINES = 30
DEFAULT_LARGE_LINES = 400
DEFAULT_DOCS = ["**/*.md", "**/*.mdx", "**/*.rst", "docs/**"]
DEFAULTS = {"mode": "block", "small_lines": DEFAULT_SMALL_LINES,
            "large_lines": DEFAULT_LARGE_LINES, "risky": [], "docs": DEFAULT_DOCS}
RECORD_REL = "100x/pre-pr-record.json"
RECORD_VERSION = 1
SIBLING_DOCS = ("README.md", "AGENTS.md", "CLAUDE.md")
MAX_PATTERNS = 200          # changed files searched for in docs, per git grep call
MAX_WILDCARDS = 6
MIN_STEM = 8                # a file name shorter than this is too generic to match a doc
GENERIC_STEMS = {"constants", "settings", "helpers", "services", "template", "snapshot"}
MAX_SHOWN = 12


class ConfigError(Exception):
    """The settings file is unusable; the message says which file and how to fix it."""


# ---------------------------------------------------------------- settings

def _glob_re(pat):
    out, i = [], 0
    while i < len(pat):
        if pat.startswith("**/", i):
            out.append("(?:.*/)?")
            i += 3
        elif pat.startswith("**", i):
            out.append(".*")
            i += 2
        elif pat[i] == "*":
            out.append("[^/]*")
            i += 1
        elif pat[i] == "?":
            out.append("[^/]")
            i += 1
        else:
            out.append(re.escape(pat[i]))
            i += 1
    return re.compile("".join(out) + r"\Z")


def matches(path, patterns):
    return any(_glob_re(p).match(path) for p in patterns)


def _read_trusted(path):
    """The file's text, judged on the open descriptor so the file checked is the file
    read. Raises ConfigError for a file another user owns or others can write."""
    if os.path.islink(path):
        raise ConfigError(f"{path}: is a symlink; copy the file there instead, so the "
                          f"file checked is the file read")
    try:
        fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    except OSError as e:
        raise ConfigError(f"{path}: cannot be read ({e.strerror or e})")
    with os.fdopen(fd, "rb") as f:
        st = os.fstat(f.fileno())
        if hasattr(os, "getuid") and st.st_uid != os.getuid():
            raise ConfigError(f"{path}: owned by another user, so it is not trusted to "
                              f"decide what your agent skips")
        if st.st_mode & (stat.S_IWOTH | stat.S_IWGRP):
            raise ConfigError(f"{path}: writable by its group or others; "
                              f"fix with: chmod go-w {path}")
        if not stat.S_ISREG(st.st_mode):
            raise ConfigError(f"{path}: not a regular file")
        return f.read().decode("utf-8", "replace")


def _validate(data, path):
    if not isinstance(data, dict):
        raise ConfigError(f"{path}: expected a JSON object, e.g. "
                          f'{{"schema": {SCHEMA}, "mode": "block"}}')
    for k in sorted(set(data) - set(KEYS)):
        near = difflib.get_close_matches(k, KEYS, n=1, cutoff=0.5)
        raise ConfigError(f"{path}: unknown key {k!r} -- "
                          + (f"did you mean {near[0]!r}?" if near
                             else f"known keys: {', '.join(KEYS)}"))
    if data.get("schema", SCHEMA) != SCHEMA:
        raise ConfigError(f"{path}: \"schema\": {data['schema']!r} is not supported; "
                          f"this plugin reads schema {SCHEMA}")
    if "mode" in data and data["mode"] not in MODES:
        raise ConfigError(f"{path}: mode must be one of {', '.join(MODES)}")
    for k in ("small_lines", "large_lines"):
        if k in data and (isinstance(data[k], bool) or not isinstance(data[k], int)
                          or data[k] < 0):
            raise ConfigError(f"{path}: {k} must be a whole number, 0 or more")
    for k in ("risky", "docs", "exclude"):
        if k in data and not (isinstance(data[k], list) and
                              all(isinstance(x, str) and x for x in data[k])):
            raise ConfigError(f"{path}: {k} must be a list of non-empty glob strings")
        for pat in data.get(k, []):
            if len(re.findall(r"\*+", pat)) > MAX_WILDCARDS or len(pat) > 200:
                raise ConfigError(f"{path}: {k} pattern {pat[:40]!r} has more than "
                                  f"{MAX_WILDCARDS} wildcards or is over 200 characters; "
                                  f"a pattern that long can take minutes to match")


def main_checkout(root):
    """The primary checkout of a linked worktree (None for the primary itself): a worktree
    made outside the workspace, such as under ~/.t3/worktrees, still belongs to it."""
    out = pr_scope._git(["rev-parse", "--git-common-dir"], str(root))
    if not out:
        return None
    common = pathlib.Path(root, out.strip()).resolve()
    top = common.parent
    if common.name != ".git" or top == pathlib.Path(root).resolve():
        return None
    return top


def find_config_files(root):
    """[(file, repo path to judge `exclude` against)], nearest first: the walk up from
    the checkout, then the walk up from its primary checkout when it is a linked worktree
    (the worktree's own files outrank the primary's)."""
    found, seen = [], set()
    starts = [pathlib.Path(root).resolve()]
    primary = main_checkout(root)
    if primary:
        starts.append(primary)
    for start in starts:
        for d in [start, *start.parents]:
            f = d / CONFIG_NAME
            if f.is_file() and f.resolve() not in seen:
                seen.add(f.resolve())
                found.append((f, start))
    return found


def _excluded(cfg_file, repo, patterns):
    try:
        rel = repo.relative_to(cfg_file.parent).as_posix()
    except ValueError:
        return False
    return rel != "." and any(matches(rel, [p, p.rstrip("/") + "/**"]) for p in patterns)


def load_config(root):
    """(settings, [files used]) merged outermost first so the nearest file wins per key,
    or (None, []) when no file applies (the gate is off). A file whose `exclude` names
    this repo is skipped as if it were absent."""
    merged, used = dict(DEFAULTS), []
    for path, repo in reversed(find_config_files(root)):
        try:
            data = json.loads(_read_trusted(path))
        except (ValueError, RecursionError) as e:
            raise ConfigError(f"{path}: not valid JSON ({e})")
        _validate(data, path)
        if _excluded(path, repo, data.get("exclude", [])):
            continue
        risky = merged["risky"] + [r for r in data.get("risky", []) if r not in merged["risky"]]
        merged.update({k: v for k, v in data.items() if k not in ("schema", "exclude")})
        merged["risky"] = risky
        used.append(path)
    if not used:
        return None, []
    used.reverse()
    if merged["large_lines"] <= merged["small_lines"]:
        raise ConfigError(f"{used[0]}: large_lines ({merged['large_lines']}) must be "
                          f"greater than small_lines ({merged['small_lines']})")
    return merged, used


# ---------------------------------------------------------------- the diff

def _git(root, *args):
    return pr_scope._git(list(args), str(root))


def numstat(root, base_ref):
    """{path: changed lines} for base_ref...HEAD; a binary file counts 0 lines.
    None when git cannot say."""
    out = _git(root, "diff", "--numstat", "-z", "--no-renames", f"{base_ref}...HEAD")
    if out is None:
        return None
    files = {}
    for rec in out.split("\0"):
        parts = rec.split("\t", 2)
        if len(parts) == 3:
            a, d, p = parts
            files[p] = (int(a) if a.isdigit() else 0) + (int(d) if d.isdigit() else 0)
    return files


def classify(files, cfg):
    """(tier, why) from {path: lines}. skip needs no work, light needs the docs check,
    full needs a review as well."""
    if not files:
        return "skip", "nothing changed against the base"
    code = {p: n for p, n in files.items() if not matches(p, cfg["docs"])}
    if not code:
        return "skip", "only documentation changed"
    risky = sorted(p for p in code if matches(p, cfg["risky"]))
    lines = sum(code.values())
    if risky:
        return "full", f"touches a risky path ({', '.join(risky[:3])})"
    if lines >= cfg["large_lines"]:
        return "full", f"{lines} changed code lines (large is {cfg['large_lines']}+)"
    if lines < cfg["small_lines"]:
        return "skip", f"{lines} changed code lines (small is under {cfg['small_lines']})"
    return "light", f"{lines} changed code lines"


# ---------------------------------------------------------------- docs drift

def docs_candidates(root, files, cfg):
    """Docs the diff did not touch that probably describe what it changed:
    [{"doc", "files": [...], "why": [...]}] most-affected first."""
    touched = {p for p in files if matches(p, cfg["docs"])}
    code = sorted(p for p in files if p not in touched)
    if not code:
        return []
    found = {}

    def add(doc, changed, why):
        if doc in touched or not matches(doc, cfg["docs"]):
            return
        e = found.setdefault(doc, {"doc": doc, "files": [], "why": []})
        if changed not in e["files"]:
            e["files"].append(changed)
        if why not in e["why"]:
            e["why"].append(why)

    patterns = {}
    for p in code[:MAX_PATTERNS]:
        patterns[p] = (p, "names the file")
        stem = pathlib.PurePosixPath(p).stem
        if len(stem) >= MIN_STEM and stem.lower() not in GENERIC_STEMS:
            patterns.setdefault(stem, (p, "names the file by its name"))
    args = ["grep", "--null", "-I", "-F", "-o"]
    for pat in patterns:
        args += ["-e", pat]
    out = _git(root, *args)
    for ln in (out or "").splitlines():
        doc, sep, hit = ln.partition("\0")
        if sep and hit in patterns:
            add(doc, patterns[hit][0], patterns[hit][1])

    names = [f":(glob)**/{n}" for n in SIBLING_DOCS]
    siblings = (_git(root, "ls-files", "--", *names) or "").splitlines()
    by_dir = {}
    for d in siblings:
        by_dir.setdefault(str(pathlib.PurePosixPath(d).parent), []).append(d)
    for p in code:
        for d in by_dir.get(str(pathlib.PurePosixPath(p).parent), []):
            add(d, p, "sits beside the changed file")

    return sorted(found.values(), key=lambda e: (-len(e["files"]), e["doc"]))


# ---------------------------------------------------------------- record

def resolve_pr_base(root, base):
    """The ref the PR merges into. A bare name given to `gh pr create --base` means the
    remote's branch, and the local branch of that name is often behind it, so
    `origin/<name>` is tried first."""
    if base and not base.startswith("origin/"):
        remote = f"origin/{base}"
        if _git(root, "rev-parse", "--verify", "-q", remote + "^{commit}"):
            return remote
    return pr_scope.resolve_base(str(root), base)


def _head(root):
    out = _git(root, "rev-parse", "HEAD")
    return out.strip() if out else None


def _record_path(root):
    return receipt_path(root, rel=RECORD_REL)


def read_record(root):
    """The record, or None when absent or unreadable (an unreadable one asks again)."""
    try:
        path = _record_path(root)
        fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        with os.fdopen(fd, "rb") as f:
            data = json.loads(f.read().decode("utf-8"))
    except (GateError, OSError, ValueError, RecursionError):
        return None
    ok = isinstance(data, dict) and data.get("version") == RECORD_VERSION \
        and isinstance(data.get("head"), str) and isinstance(data.get("fork"), str)
    return data if ok else None


def write_record(root, data):
    path = _record_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".{os.getpid()}.tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_NOFOLLOW", 0),
                 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(data, f, indent=1, sort_keys=True)
        f.write("\n")
    os.replace(tmp, path)
    return path


# ---------------------------------------------------------------- the decision

def evaluate(root, base=None):
    """What a PR from this checkout needs now.

    {"state": off | config-error | no-base | recorded | skip | needs-work,
     "tier", "why", "base", "since", "docs": [...], "config": [files], "message"}.
    """
    try:
        cfg, used = load_config(root)
    except ConfigError as e:
        return {"state": "config-error", "message": str(e)}
    if cfg is None or cfg["mode"] == "off":
        return {"state": "off", "config": [str(u) for u in used]}
    # An explicit base that names no branch here (`$BASE`, a typo) must not switch the
    # gate off: size against the default base instead.
    base_ref = resolve_pr_base(root, base) or (resolve_pr_base(root, None) if base else None)
    head = _head(root)
    if not base_ref or not head:
        return {"state": "no-base", "config": [str(u) for u in used],
                "message": "no base branch to compare against, so the pre-PR check "
                           "cannot size this change"}
    rec = read_record(root)
    since = None
    # The PR is the commits after the fork point, so a record answers for the same fork
    # point whatever the base is called: `main` and `origin/main` are the same PR.
    fork = (_git(root, "merge-base", base_ref, head) or "").strip()
    if rec and rec.get("fork") == fork:
        if rec["head"] == head:
            return {"state": "recorded", "base": base_ref, "tier": rec.get("tier"),
                    "config": [str(u) for u in used]}
        if _git(root, "merge-base", "--is-ancestor", rec["head"], head) is not None:
            since = rec["head"]
    files = numstat(root, since or base_ref)
    if files is None:
        tier, why = "full", "git could not size the change, so it is treated as large"
        files = {}
    else:
        tier, why = classify(files, cfg)
    out = {"state": "skip" if tier == "skip" else "needs-work", "tier": tier, "why": why,
           "base": base_ref, "fork": fork, "since": since, "head": head, "docs": [],
           "lines": sum(n for p, n in files.items() if not matches(p, cfg["docs"])),
           "config": [str(u) for u in used]}
    if tier != "skip" and files:
        out["docs"] = docs_candidates(root, files, cfg)
    return out


def _short(sha):
    return sha[:7] if sha else "?"


def _plain(text):
    """Text from the repo (file names, a base) shown in a message: no control characters
    or backticks, so a hostile name cannot add a line or a command to the instructions."""
    return re.sub(r"[\x00-\x1f\x7f`$]", "?", str(text))


def instructions(res):
    """The plain-words list of what to do, for the person or agent that must do it."""
    since = f" since your last record at {_short(res['since'])}" if res.get("since") else ""
    steps, n = [], 1
    if res["tier"] == "full":
        steps.append(f"{n}. Review your own diff: run the `diff-review` skill in own-diff "
                     f"mode (`100x review_scope --base {shlex.quote(res['base'])}`), answer every "
                     f"question, fix what it finds in code you changed, commit the fixes "
                     f"and re-run the repo's tests. Ask before touching code outside "
                     f"your diff.")
        n += 1
    if res["docs"]:
        shown = res["docs"][:MAX_SHOWN]
        lines = [f"     - {_plain(d['doc'])}  ({_plain('; '.join(d['why']))}: "
                 f"{_plain(', '.join(d['files'][:2]))}{'…' if len(d['files']) > 2 else ''})"
                 for d in shown]
        more = len(res["docs"]) - len(shown)
        steps.append(f"{n}. Docs this PR did not touch but may now be wrong"
                     f"{' (+' + str(more) + ' more: run `100x pre_pr docs`)' if more else ''}:"
                     f"\n" + "\n".join(lines) + "\n     Read each against your change. "
                     "Update the ones that are now false and commit; for the rest, give "
                     "the reason they stay correct.")
        n += 1
    cmd = f"100x pre_pr record --base {shlex.quote(res['base'])}"
    if res["tier"] == "full":
        cmd += ' --reviewed "<what you reviewed and what you fixed>"'
    if res["docs"]:
        cmd += ' --docs-reason "<why the untouched docs still hold>"'
    steps.append(f"{n}. Record it (commit everything first; the record is for HEAD): "
                 f"`{cmd}`")
    head = (f"pre-PR check required ({res['tier']}: {_plain(res['why'])}{since}). "
            f"Settings: {res['config'][0] if res['config'] else 'none'}.")
    return head, "\n".join(steps)


def record(root, base, reviewed, docs_reason):
    """(exit code, message)."""
    res = evaluate(root, base)
    if res["state"] == "config-error":
        return 2, res["message"]
    if res["state"] in ("off", "no-base"):
        return 0, "the pre-PR gate is off here, so there is nothing to record"
    if res["state"] == "recorded":
        return 0, "already recorded for this commit"
    if _git(root, "status", "--porcelain", "--untracked-files=normal"):
        return 1, ("uncommitted changes exist, and a PR is made from commits: commit "
                   "(or discard) them, then record")
    # A record is also useful when the delta is a skip (it moves the baseline), so only
    # the requirements of a tier that needs work can refuse it.
    problems = []
    if res["tier"] == "full" and not (reviewed or "").strip():
        problems.append("this is a full-tier change: say what you reviewed and fixed "
                        "with --reviewed \"…\" (run the diff-review skill first)")
    if res["docs"] and not (docs_reason or "").strip():
        problems.append(f"{len(res['docs'])} doc(s) may be stale "
                        f"({', '.join(d['doc'] for d in res['docs'][:3])}"
                        f"{'…' if len(res['docs']) > 3 else ''}): update and commit them, "
                        f"or give --docs-reason \"…\" for why they still hold")
    if problems:
        return 1, "not recorded:\n" + "\n".join(f"  - {p}" for p in problems)
    base_ref = res["base"] if "base" in res else resolve_pr_base(root, base)
    data = {"version": RECORD_VERSION, "head": res["head"], "base": base_ref,
            "fork": res["fork"],
            "tier": res["tier"], "lines": res.get("lines"),
            "reviewed": (reviewed or "").strip() or None,
            "docs_reason": (docs_reason or "").strip() or None,
            "docs_left": [d["doc"] for d in res["docs"]],
            "at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
            "config": res["config"]}
    try:
        path = write_record(root, data)
    except (GateError, OSError) as e:
        return 2, f"cannot write the record: {e}"
    return 0, f"recorded for {_short(res['head'])} ({res['tier']}) in {path}"


# ---------------------------------------------------------------- cli

def _root(cwd):
    r = subprocess.run(["git", "-C", cwd, "rev-parse", "--show-toplevel"],
                       capture_output=True, text=True)
    if r.returncode != 0:
        print(f"pre_pr: {cwd} is not inside a git repository", file=sys.stderr)
        sys.exit(2)
    return r.stdout.strip()


def main(argv=None):
    ap = argparse.ArgumentParser(prog="pre_pr", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub_help = {
        "status": "check what review or docs work this branch needs before PR",
        "docs": "list untouched docs that may be affected by this diff",
        "record": "record completed pre-PR review and docs check for HEAD",
    }
    for name in ("status", "docs", "record"):
        sp = sub.add_parser(name, help=sub_help[name])
        sp.add_argument("--base", default=None, help="the branch the PR merges into")
        sp.add_argument("--cwd", default=".")
        if name == "status":
            sp.add_argument("--json", action="store_true")
        if name == "record":
            sp.add_argument("--reviewed", default=None)
            sp.add_argument("--docs-reason", default=None)
    a = ap.parse_args(argv)
    root = _root(a.cwd)

    if a.cmd == "record":
        code, msg = record(root, a.base, a.reviewed, a.docs_reason)
        print(msg, file=sys.stderr if code else sys.stdout)
        return code

    res = evaluate(root, a.base)
    if a.cmd == "docs":
        if res["state"] == "config-error":
            print(res["message"], file=sys.stderr)
            return 2
        if res["state"] in ("off", "no-base", "recorded") and not res.get("docs"):
            cfg = dict(DEFAULTS)
            try:
                cfg = load_config(root)[0] or cfg
            except ConfigError:
                pass
            base_ref = resolve_pr_base(root, a.base)
            files = numstat(root, base_ref) if base_ref else None
            res["docs"] = docs_candidates(root, files or {}, cfg)
        for d in res["docs"]:
            print(f"{d['doc']}  ({'; '.join(d['why'])}: {', '.join(d['files'][:3])})")
        print(f"{len(res['docs'])} candidate doc(s)", file=sys.stderr)
        return 0

    if a.json:
        print(json.dumps(res, indent=1))
    elif res["state"] == "config-error":
        print(res["message"], file=sys.stderr)
    elif res["state"] == "needs-work":
        head, steps = instructions(res)
        print(f"{head}\n{steps}")
    else:
        extra = f" ({res['tier']}: {res['why']})" if res.get("why") else ""
        print(f"nothing required: {res['state']}{extra}")
    if res["state"] == "config-error":
        return 2
    return 1 if res["state"] == "needs-work" else 0


if __name__ == "__main__":
    sys.exit(main())
