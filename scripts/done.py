#!/usr/bin/env python3
"""Done checklist: the finish line an orchestrator re-runs until every item passes.

Agents reporting "done" is not the end of the work: the branch may be unpushed, the
tree dirty, the PR body stale. A project writes what "finished" means once, in
`.100x-done.json`, and the orchestrator loops on this until the table is all pass.

    done.py check [--file F] [--cwd DIR] [--yes] [--json]

Checklist lookup, first match wins:
  1. --file F
  2. the environment variable HUNDREDX_DONE_FILE
  3. the nearest .100x-done.json in --cwd (default: the current directory) or any
     directory above it, up to the filesystem root. A checklist can therefore sit in a
     workspace folder above a shared team repo without being committed to it. A file
     found this way must be owned by you and not writable by others, because its
     commands run with --yes.
  4. a built-in default of `clean` and `pushed`, named as such in the output.

Schema (unknown keys are refused with a did-you-mean, ids must be unique):

    {"schema": 1, "items": [
      {"id": "clean",  "label": "Working tree clean", "check": "clean"},
      {"id": "tests",  "label": "Unit tests", "cmd": "make test", "timeout": 120}]}

Each item has exactly one of `check` (a built-in) or `cmd`. Built-ins read git only:
`clean` (no uncommitted or untracked change at --cwd) and `pushed` (the branch has an
upstream and HEAD equals it; nothing is fetched). Outside a git repository both are
`unknown`. A `cmd` runs as an argv (shlex.split, no shell; write `sh -c '...'` for
pipes) in --cwd, and only with --yes; without it the item is `not run`. A checklist
checks state and never changes it, so a cmd that commits, pushes, tags or publishes
makes the checklist invalid.

Exit codes: 0 every item passes, 1 an item fails, 2 unreadable or invalid checklist (or
a bad --cwd), 3 nothing failed but an item was not run or unknown.
Python stdlib only.
"""
import argparse, difflib, json, os, pathlib, shlex, stat, subprocess, sys

import agent_report
import plan_dag

FILE_NAME = ".100x-done.json"
ENV_VAR = "HUNDREDX_DONE_FILE"
SCHEMA = 1
TOP_KEYS = ("schema", "items")
ITEM_KEYS = ("id", "label", "check", "cmd", "timeout")
BUILTINS = ("clean", "pushed")
DEFAULT_ITEMS = [{"id": "clean", "label": "Working tree clean", "check": "clean"},
                 {"id": "pushed", "label": "Branch pushed", "check": "pushed"}]
DEFAULT_TIMEOUT = 120
SHOW_FILES = 3
DETAIL_MAX = 160
SOURCE_LABEL = {"flag": "--file", "env": ENV_VAR, "found": "nearest"}


class Invalid(Exception):
    pass


def _unknown_keys(found, known, where):
    for k in sorted(set(found) - set(known)):
        near = difflib.get_close_matches(k, known, n=1, cutoff=0.5)
        raise Invalid(f"{where}: unknown key {k!r} -- "
                      + (f"did you mean {near[0]!r}?" if near
                         else f"known keys: {', '.join(known)}"))


def find_checklist(explicit, cwd):
    """(path or None, source) where source is flag | env | found | default."""
    if explicit:
        return pathlib.Path(explicit), "flag"
    env = os.environ.get(ENV_VAR)
    if env:
        return pathlib.Path(env), "env"
    for d in [cwd, *cwd.parents]:
        f = d / FILE_NAME
        if f.is_file():
            return f, "found"
    return None, "default"


def _trusted(path):
    """A walked-up file was not named by the user, so a stranger's file in a shared
    parent (/tmp) must not get its commands run under --yes."""
    st = path.stat()
    if hasattr(os, "getuid") and st.st_uid != os.getuid():
        raise Invalid(f"{path}: found above --cwd but owned by another user; name it with "
                      f"--file or {ENV_VAR} if you trust it")
    if st.st_mode & stat.S_IWOTH:
        raise Invalid(f"{path}: found above --cwd but writable by anyone; chmod o-w it")


def validate(data, where, cwd):
    if not isinstance(data, dict):
        raise Invalid(f"{where}: expected a JSON object with \"items\"")
    _unknown_keys(data, TOP_KEYS, where)
    if "schema" in data and data["schema"] != SCHEMA:
        raise Invalid(f"{where}: \"schema\": {data['schema']!r} is not supported -- "
                      f"this tool reads schema {SCHEMA}")
    items = data.get("items")
    if not isinstance(items, list) or not items:
        raise Invalid(f"{where}: \"items\" must be a non-empty list")
    seen = set()
    for n, it in enumerate(items):
        at = f"{where}: items[{n}]"
        if not isinstance(it, dict):
            raise Invalid(f"{at}: expected an object")
        _unknown_keys(it, ITEM_KEYS, at)
        iid = it.get("id")
        if not isinstance(iid, str) or not iid.strip():
            raise Invalid(f"{at}: \"id\" must be a non-empty string")
        at = f"{where}: item {iid!r}"
        if iid in seen:
            raise Invalid(f"{at}: duplicate id")
        seen.add(iid)
        if "label" in it and not isinstance(it["label"], str):
            raise Invalid(f"{at}: \"label\" must be a string")
        if ("check" in it) == ("cmd" in it):
            raise Invalid(f"{at}: needs exactly one of \"check\" or \"cmd\"")
        if "check" in it:
            if it["check"] not in BUILTINS:
                near = difflib.get_close_matches(str(it["check"]), BUILTINS, n=1, cutoff=0.5)
                raise Invalid(f"{at}: unknown check {it['check']!r} -- "
                              + (f"did you mean {near[0]!r}?" if near
                                 else f"built-ins: {', '.join(BUILTINS)}"))
            if "timeout" in it:
                raise Invalid(f"{at}: \"timeout\" applies only to a \"cmd\" item")
            continue
        t = it.get("timeout", DEFAULT_TIMEOUT)
        if type(t) is not int or t <= 0:
            raise Invalid(f"{at}: \"timeout\" must be a positive whole number of seconds")
        cmd = it["cmd"]
        if not isinstance(cmd, str) or not cmd.strip():
            raise Invalid(f"{at}: \"cmd\" must be a non-empty string")
        problems = plan_dag.command_problems(cmd, cwd)
        if not problems:
            problems = agent_report.argv_problems(cmd, shlex.split(cmd), cwd)
        if problems:
            raise Invalid(f"{at}: cmd {cmd!r} {problems[0]}")
    return items


def load(path, source, cwd):
    try:
        if source == "found":
            _trusted(path)
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError) as e:
        raise Invalid(f"{path}: cannot read ({e.strerror if isinstance(e, OSError) else e})")
    except ValueError as e:
        raise Invalid(f"{path}: not valid JSON ({e})")
    return validate(data, str(path), cwd)


def _git(cwd, *args):
    try:
        r = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True)
    except OSError:
        return 127, ""
    # rstrip only: a porcelain line's leading space is part of its status code
    return r.returncode, r.stdout.rstrip("\n")


def _in_repo(cwd):
    rc, out = _git(cwd, "rev-parse", "--is-inside-work-tree")
    return rc == 0 and out == "true"


def check_clean(cwd):
    if not _in_repo(cwd):
        return "unknown", "not inside a git work tree"
    rc, out = _git(cwd, "status", "--porcelain", "--untracked-files=all")
    if rc != 0:
        return "unknown", "git status failed"
    lines = [l[3:] for l in out.splitlines() if l.strip()]
    if not lines:
        return "pass", ""
    more = f" (+{len(lines) - SHOW_FILES} more)" if len(lines) > SHOW_FILES else ""
    return "fail", f"{len(lines)} uncommitted or untracked: {', '.join(lines[:SHOW_FILES])}{more}"


def check_pushed(cwd):
    if not _in_repo(cwd):
        return "unknown", "not inside a git work tree"
    rc, head = _git(cwd, "rev-parse", "--verify", "-q", "HEAD")
    if rc != 0:
        return "unknown", "the repository has no commit yet"
    rc, branch = _git(cwd, "symbolic-ref", "-q", "--short", "HEAD")
    if rc != 0:
        return "fail", "HEAD is detached, so there is no branch to push"
    rc, up = _git(cwd, "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}")
    if rc != 0:
        # Pushed without -u, or merged and its remote branch deleted: the work is
        # still on the remote when some remote-tracking branch contains HEAD.
        _, refs = _git(cwd, "for-each-ref", "--contains", "HEAD",
                       "--format=%(refname)", "refs/remotes")
        on = [r[len("refs/remotes/"):] for r in refs.splitlines()
              if r and not r.endswith("/HEAD")]
        if on:
            return "pass", f"{branch} has no upstream set; HEAD is on {on[0]}"
        return "fail", f"branch {branch} has no upstream and HEAD is on no remote branch"
    _, up_sha = _git(cwd, "rev-parse", "@{u}")
    if up_sha == head:
        return "pass", f"{branch} = {up}"
    _, counts = _git(cwd, "rev-list", "--left-right", "--count", "HEAD...@{u}")
    ahead, _, behind = counts.partition("\t")
    return "fail", f"{branch} is {ahead or '?'} ahead, {behind or '?'} behind {up}"


BUILTIN_FN = {"clean": check_clean, "pushed": check_pushed}


def _last_line(out):
    lines = [l.strip() for l in out.splitlines() if l.strip()]
    return lines[-1][:DETAIL_MAX] if lines else "no output"


def run_item(it, cwd, yes):
    if "check" in it:
        return BUILTIN_FN[it["check"]](cwd)
    cmd = it["cmd"].strip()
    if not yes:
        return "not run", f"`{cmd}` (runs with --yes)"
    timeout = it.get("timeout", DEFAULT_TIMEOUT)
    code, out = agent_report.run_argv(shlex.split(cmd), str(cwd), timeout)
    if code == 0:
        return "pass", f"`{cmd}`"
    if code == "timeout":
        return "fail", f"`{cmd}` timed out after {timeout}s"
    return "fail", f"`{cmd}` exit {code}: {_last_line(out)}"


def _cell(s):
    return str(s).replace("\\", "\\\\").replace("|", "\\|").replace("\n", " ")


def exit_code(rows):
    statuses = {r["status"] for r in rows}
    if "fail" in statuses:
        return 1
    return 3 if statuses & {"not run", "unknown"} else 0


def cmd_check(a):
    cwd = pathlib.Path(a.cwd or ".").resolve()
    if not cwd.is_dir():
        print(f"done check: --cwd {cwd} is not a directory", file=sys.stderr)
        return 2
    path, source = find_checklist(a.file, cwd)
    try:
        items = DEFAULT_ITEMS if path is None else load(path, source, cwd)
    except Invalid as e:
        print(f"done check: {e}", file=sys.stderr)
        return 2
    rows = []
    for it in items:
        status, detail = run_item(it, cwd, a.yes)
        rows.append({"id": it["id"], "label": it.get("label") or it["id"],
                     "status": status, "detail": detail})
    rc = exit_code(rows)
    origin = (f"built-in default (no {FILE_NAME} in {cwd} or above)" if path is None
              else f"{path} ({SOURCE_LABEL[source]})")
    if a.json:
        print(json.dumps({"checklist": None if path is None else str(path),
                          "source": source, "cwd": str(cwd), "items": rows, "exit": rc},
                         indent=1))
        return rc
    print(f"done checklist: {origin}")
    print()
    print("| item | status | detail |")
    print("|---|---|---|")
    for r in rows:
        print(f"| {_cell(r['label'])} | {r['status']} | {_cell(r['detail'])} |")
    return rc


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("check", help="run the project's done checklist and print the table")
    p.add_argument("--file", help=f"checklist JSON (default: ${ENV_VAR}, else the nearest "
                                  f"{FILE_NAME} from --cwd up, else clean + pushed)")
    p.add_argument("--cwd", help="the repository or worktree to check (default: current)")
    p.add_argument("--yes", action="store_true",
                   help="run the checklist's cmd items; without it they are not run")
    p.add_argument("--json", action="store_true", help="print the result as JSON")
    p.set_defaults(fn=cmd_check)
    a = ap.parse_args()
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
