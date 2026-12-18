#!/usr/bin/env python3
"""Done checklist: the finish line an orchestrator re-runs until every item passes.

Agents reporting "done" is not the end of the work: the branch may be unpushed, the
tree dirty, the PR body stale. A project writes what "finished" means once, in
`.100x-done.json`, and the orchestrator loops on this until the table is all pass.

    done.py check [--file F] [--cwd DIR] [--yes] [--json] [--no-inherit]

The checklist is layered, the way Claude Code reads every CLAUDE.md from the working
directory up: a repo's own file adds to the one in the workspace folder above it, it
never replaces it. Layers, lowest precedence first:
  1. built-in `clean` and `pushed`
  2. every .100x-done.json from the filesystem root down to --cwd (default: the current
     directory), outermost first and nearest last, so ~/.100x-done.json is a user-wide
     layer. A file found this way must be owned by you and writable by neither your
     group nor others, because its commands run with --yes. It is opened once and
     checked on that open file, so a symlink is judged by its target and cannot be
     swapped between the check and the read.
  3. the file named by the environment variable HUNDREDX_DONE_FILE
  4. the file named by --file
--file and HUNDREDX_DONE_FILE are named by you, so they are not ownership-checked.

Merge, by item `id`:
  - a higher layer's item whose id a lower layer already has replaces it in place,
    keeping the earlier position; an item with a new id is appended in layer order
  - {"id": "pushed", "disabled": true} drops an inherited item; a disabled item has only
    `id`, `disabled` and optionally `label`, and disabling an id no lower layer defines
    is invalid
  - ids are unique within one file; across files the same id is an override
  - the same file reached twice (a symlink to an ancestor's file, or HUNDREDX_DONE_FILE
    naming a walked-up file) is one layer, at its highest-precedence position
  - every layer is validated, and a checklist with every item disabled is invalid
--no-inherit uses only the single most specific source instead: --file, else
HUNDREDX_DONE_FILE, else the nearest walked-up file, else the built-ins.

Schema (unknown keys are refused with a did-you-mean, ids must be unique):

    {"schema": 1, "items": [
      {"id": "clean",  "label": "Working tree clean", "check": "clean"},
      {"id": "tests",  "label": "Unit tests", "cmd": "make test", "timeout": 120}]}

Each item has exactly one of `check` (a built-in) or `cmd`. Built-ins read git only:
`clean` (no uncommitted or untracked change at --cwd) and `pushed` (some remote-tracking
branch other than `<remote>/HEAD` contains HEAD, whatever the upstream is; being behind
is fine; nothing is fetched). When the branch's upstream was deleted and no remote
branch contains HEAD, `pushed` is `unknown`: after a squash merge git cannot tell merged
work from lost work. Outside a git repository both are `unknown`. A `cmd` runs as an
argv (shlex.split, no shell; write `sh -c '...'` for pipes) in --cwd, and only with
--yes; without it the item is `not run`. A checklist checks state and never changes it,
so a cmd whose text shows a known commit, push, tag or publish command (git, gh,
`npm version`, a `release` script or make target, a writing `gh api` call) makes the
checklist invalid. That is a screen of the command text, not a sandbox: a script that
ships from inside is not seen.

Exit codes: 0 every item passes, 1 an item fails, 2 unreadable or invalid checklist (or
a bad --cwd), 3 nothing failed but an item was not run or unknown.
Python stdlib only.
"""
import argparse, difflib, json, os, pathlib, re, shlex, stat, subprocess, sys

import agent_report
import plan_dag

FILE_NAME = ".100x-done.json"
ENV_VAR = "HUNDREDX_DONE_FILE"
SCHEMA = 1
TOP_KEYS = ("schema", "items")
ITEM_KEYS = ("id", "label", "check", "cmd", "timeout", "disabled")
DISABLED_KEYS = ("id", "label", "disabled")
BUILTINS = ("clean", "pushed")
DEFAULT_ITEMS = [{"id": "clean", "label": "Working tree clean", "check": "clean"},
                 {"id": "pushed", "label": "Branch pushed", "check": "pushed"}]
DEFAULT_TIMEOUT = 120
SHOW_FILES = 3
DETAIL_MAX = 160
SOURCE_LABEL = {"flag": "--file", "env": ENV_VAR, "walked": "walked"}
BUILTIN_LAYER = "built-in"
# Ships the commit gate does not name, because they are not git or gh subcommands:
# `npm version` commits and tags, a release script or make target publishes, and
# `gh api` writes when its method is not GET (gh sends POST once a field is given).
PKG_RUNNERS = ("npm", "pnpm", "yarn", "bun")
RUN_WORDS = ("run", "run-script")
RELEASE_NAME = re.compile(r"release(:[\w-]+)?$")
GH_WRITE_METHODS = ("POST", "PUT", "PATCH", "DELETE")
GH_FIELD_FLAGS = ("-f", "-F", "--field", "--raw-field", "--input")


class Invalid(Exception):
    pass


def _unknown_keys(found, known, where):
    for k in sorted(set(found) - set(known)):
        near = difflib.get_close_matches(k, known, n=1, cutoff=0.5)
        raise Invalid(f"{where}: unknown key {k!r} -- "
                      + (f"did you mean {near[0]!r}?" if near
                         else f"known keys: {', '.join(known)}"))


def find_layers(explicit, cwd, inherit=True):
    """[(path or None, source)], lowest precedence first; source is builtin | walked |
    env | flag. Without inherit, only the most specific one."""
    walked = [d / FILE_NAME for d in [cwd, *cwd.parents] if (d / FILE_NAME).is_file()]
    env = os.environ.get(ENV_VAR)
    layers = [(None, "builtin")] + [(f, "walked") for f in reversed(walked)]
    if env:
        layers.append((pathlib.Path(env), "env"))
    if explicit:
        layers.append((pathlib.Path(explicit), "flag"))
    if not inherit:
        return layers[-1:]
    seen, kept = set(), []
    for path, source in reversed(layers):
        key = None if path is None else os.path.realpath(path)
        if key not in seen:
            seen.add(key)
            kept.append((path, source))
    return kept[::-1]


def _trusted(path, st):
    """A walked-up file was not named by the user, so a stranger's file in a shared
    parent (/tmp) must not get its commands run under --yes. `st` is the fstat of the
    descriptor that is then read: the file checked is the file run, and a symlink is
    judged by its target. On macOS every local user shares the `staff` group, so a
    group-writable file is as open as a world-writable one."""
    if hasattr(os, "getuid") and st.st_uid != os.getuid():
        raise Invalid(f"{path}: found above --cwd but owned by another user; name it with "
                      f"--file or {ENV_VAR} if you trust it")
    if st.st_mode & stat.S_IWOTH:
        raise Invalid(f"{path}: found above --cwd but writable by anyone; chmod o-w it")
    if st.st_mode & stat.S_IWGRP:
        raise Invalid(f"{path}: found above --cwd but writable by its group; chmod g-w it")
    if not stat.S_ISREG(st.st_mode):
        raise Invalid(f"{path}: found above --cwd but not a regular file")


def _read(path, source):
    if source != "walked":
        return path.read_text(encoding="utf-8")
    # O_NONBLOCK: a path swapped to a FIFO after the lookup must not hang the open
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NONBLOCK", 0))
    with os.fdopen(fd, encoding="utf-8") as f:
        _trusted(path, os.fstat(f.fileno()))
        return f.read()


def _commands(argv):
    """The argv, and each simple command of an `sh -c` script, as word lists with any
    leading `env` and VAR=value words dropped."""
    lists = [argv]
    script = plan_dag.shell_wrapped(argv)
    if script is not None:
        lx = shlex.shlex(script, posix=True, punctuation_chars=True)
        lx.whitespace_split = True
        try:
            words = list(lx)
        except ValueError:
            words = script.split()
        cur = []
        for w in words:
            if set(w) <= plan_dag.OPERATOR_CHARS:
                lists.append(cur)
                cur = []
            else:
                cur.append(w)
        lists.append(cur)
    out = []
    for words in lists:
        i = 0
        while i < len(words) and (words[i] == "env" or plan_dag.ENV_ASSIGN.match(words[i])):
            i += 1
        if i < len(words):
            out.append(words[i:])
    return out


def _gh_api_method(args):
    """The HTTP method a `gh api` call uses: -X/--method if given, else POST when a
    field is passed, else GET."""
    method, fields = None, False
    for n, w in enumerate(args):
        if w in ("-X", "--method") and n + 1 < len(args):
            method = args[n + 1]
        elif w.startswith("--method="):
            method = w.split("=", 1)[1]
        elif w.startswith("-X") and len(w) > 2:
            method = w[2:]
        elif w in GH_FIELD_FLAGS or w.startswith(("-f", "-F", "--field=", "--raw-field=")):
            fields = True
    return (method or ("POST" if fields else "GET")).upper()


def ship_problems(argv):
    """Ships a checklist command performs that the commit gate's screen does not name.
    A screen of the command text: a script that ships from inside is not seen."""
    for words in _commands(argv):
        name, rest = os.path.basename(words[0]), words[1:]
        if name == "npm" and rest[:1] == ["version"]:
            label = "npm version"
        elif name in PKG_RUNNERS and rest:
            script = rest[1] if rest[0] in RUN_WORDS and len(rest) > 1 else rest[0]
            label = f"{name} run {script}" if RELEASE_NAME.match(script) else None
        elif name == "make":
            label = next((f"make {t}" for t in rest if RELEASE_NAME.match(t)), None)
        elif name == "gh" and rest[:1] == ["api"]:
            method = _gh_api_method(rest[1:])
            label = f"gh api {method}" if method in GH_WRITE_METHODS else None
        else:
            label = None
        if label:
            return [f"performs a gated action ({label}) — a checklist checks state, it "
                    f"never ships"]
    return []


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
        if "disabled" in it:
            if it["disabled"] is not True:
                raise Invalid(f"{at}: \"disabled\" must be true; to keep the item, "
                              f"delete the key")
            extra = sorted(set(it) - set(DISABLED_KEYS))
            if extra:
                raise Invalid(f"{at}: a disabled item has only \"id\", \"disabled\" and "
                              f"optionally \"label\", not {', '.join(map(repr, extra))}")
            continue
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
            argv = shlex.split(cmd)
            problems = agent_report.argv_problems(cmd, argv, cwd) or ship_problems(argv)
        if problems:
            raise Invalid(f"{at}: cmd {cmd!r} {problems[0]}")
    return items


def _layer_name(path):
    return BUILTIN_LAYER if path is None else str(path)


def merge(layers):
    """[(path or None, items)] lowest first -> [(item, from)]: same id replaces in
    place, a new id appends, `disabled` drops an inherited id."""
    merged, gone = {}, set()
    for path, items in layers:
        where = _layer_name(path)
        for it in items:
            iid = it["id"]
            if it.get("disabled"):
                if iid in merged:
                    del merged[iid]
                    gone.add(iid)
                elif iid not in gone:
                    near = difflib.get_close_matches(iid, list(merged), n=1, cutoff=0.5)
                    raise Invalid(f"{where}: item {iid!r}: disabled, but no lower layer "
                                  f"defines it -- "
                                  + (f"did you mean {near[0]!r}?" if near
                                     else f"inherited ids: {', '.join(merged) or 'none'}"))
                continue
            if iid in merged:
                merged[iid] = (it, where, merged[iid][1])
            else:
                gone.discard(iid)
                merged[iid] = (it, where, None)
    if not merged:
        raise Invalid("every item is disabled: nothing is left to check")
    return [(it, where if base is None else f"{where} (overrides {base})")
            for it, where, base in merged.values()]


def load(path, source, cwd):
    try:
        data = json.loads(_read(path, source))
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
    has_up = rc == 0
    # The upstream is not the test: a branch started from origin/main tracks origin/main
    # though it is pushed to origin/<branch>, and a teammate's push leaves main behind
    # with nothing unpushed. The work is on the remote when a remote branch contains HEAD.
    _, refs = _git(cwd, "for-each-ref", "--contains", "HEAD",
                   "--format=%(refname)", "refs/remotes")
    on = [r[len("refs/remotes/"):] for r in refs.splitlines()
          if r and not r.endswith("/HEAD")]
    gone = "" if has_up else _gone_upstream(cwd, branch)
    if on:
        if has_up and up in on:
            _, up_sha = _git(cwd, "rev-parse", "@{u}")
            return "pass", f"{branch} = {up}" if up_sha == head else f"HEAD is on {up}"
        if not has_up and not gone:
            return "pass", f"{branch} has no upstream set; HEAD is on {on[0]}"
        return "pass", f"HEAD is on {on[0]}"
    if has_up:
        _, counts = _git(cwd, "rev-list", "--left-right", "--count", "HEAD...@{u}")
        ahead, _, behind = counts.partition("\t")
        return "fail", f"{branch} is {ahead or '?'} ahead, {behind or '?'} behind {up}"
    if gone:
        # A squash or rebase merge rewrites the commits, so merged work is on no remote
        # branch either; a fail would send finished work back for a push.
        return "unknown", (f"remote branch {gone} was deleted; merged or not, git alone "
                           f"cannot tell")
    return "fail", f"branch {branch} has no upstream and HEAD is on no remote branch"


def _gone_upstream(cwd, branch):
    """The remote branch a branch is set to track when it no longer exists (git status
    shows `[gone]`), else ""."""
    _, out = _git(cwd, "for-each-ref", "--format=%(upstream:short)\t%(upstream:track)",
                  f"refs/heads/{branch}")
    name, _, track = out.partition("\t")
    return name if name and track == "[gone]" else ""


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
    layers = find_layers(a.file, cwd, inherit=not a.no_inherit)
    try:
        items = merge([(path, DEFAULT_ITEMS if path is None else load(path, source, cwd))
                       for path, source in layers])
    except Invalid as e:
        print(f"done check: {e}", file=sys.stderr)
        return 2
    rows = []
    for it, origin in items:
        status, detail = run_item(it, cwd, a.yes)
        rows.append({"id": it["id"], "label": it.get("label") or it["id"],
                     "status": status, "detail": detail, "from": origin})
    rc = exit_code(rows)
    if a.json:
        print(json.dumps({"layers": [{"path": None if p is None else str(p), "source": s}
                                     for p, s in layers],
                          "cwd": str(cwd), "items": rows, "exit": rc}, indent=1))
        return rc
    names = [BUILTIN_LAYER if p is None else f"{p} ({SOURCE_LABEL[s]})" for p, s in layers]
    if layers == [(None, "builtin")]:
        names = [f"{BUILTIN_LAYER} (no {FILE_NAME} in {cwd} or above)"]
    print(f"done checklist: {' < '.join(names)}" + (" (--no-inherit)" if a.no_inherit else ""))
    print()
    print("| item | status | detail | from |")
    print("|---|---|---|---|")
    for r in rows:
        print(f"| {_cell(r['label'])} | {r['status']} | {_cell(r['detail'])} "
              f"| {_cell(r['from'])} |")
    return rc


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("check", help="run the project's done checklist and print the table")
    p.add_argument("--file", help=f"checklist JSON layered on top of ${ENV_VAR}, every "
                                  f"{FILE_NAME} from --cwd up, and clean + pushed")
    p.add_argument("--cwd", help="the repository or worktree to check (default: current)")
    p.add_argument("--yes", action="store_true",
                   help="run the checklist's cmd items; without it they are not run")
    p.add_argument("--json", action="store_true", help="print the result as JSON")
    p.add_argument("--no-inherit", action="store_true",
                   help="use only the most specific checklist (--file, else the env file, "
                        "else the nearest walked-up file, else the built-ins)")
    p.set_defaults(fn=cmd_check)
    a = ap.parse_args()
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
