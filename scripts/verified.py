#!/usr/bin/env python3
"""Run a verification command and write a signed, content-bound receipt."""
import contextlib, datetime, hashlib, json, os, pathlib, re, shlex, subprocess, sys, tempfile, time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "hooks"))
from _verify_fingerprint import _git, fingerprint, repo_root
from receipts import (POLICY, RECEIPT_VERSION, GateError, legacy_note, load_key,
                      load_policy, read_receipt, receipt_path, sign, signature_ok)
from _paths import safe_write_text, show

# Variables that change what a check runs without changing its command line, each able
# to turn a real suite into a passing no-op: PYTEST_ADDOPTS (`--collect-only`,
# `-k nothing`), PYTEST_PLUGINS (a plugin that skips everything), NODE_OPTIONS
# (`--require` a preload that exits 0), GOFLAGS (`-run=^$`), and the two dynamic-loader
# preloads. BASH_ENV and ENV name a file a non-interactive bash (or sh) sources first,
# which can `exit 0`. Any npm_config_*shell* variable (script-shell above all) swaps the
# shell npm runs scripts with, so npm_config_script_shell=/usr/bin/true makes a failing
# `npm test` pass. The receipt records the command, so a run shaped by any of these
# would attest to something the command does not say.
RUNNER_ENV = ("PYTEST_ADDOPTS", "PYTEST_PLUGINS", "NODE_OPTIONS", "GOFLAGS",
              "LD_PRELOAD", "DYLD_INSERT_LIBRARIES", "BASH_ENV", "ENV")


def runner_env_set():
    """The runner-altering variables that are set and non-empty."""
    found = [v for v in RUNNER_ENV if os.environ.get(v)]
    found += sorted(k for k, v in os.environ.items() if v and
                    k.lower().startswith("npm_config_") and "shell" in k.lower())
    return found

USAGE = """100x verified -- run a check and write a signed, content-bound receipt

    100x verified [--name LABEL] -- COMMAND [ARGS...]
    100x verified --name LABEL            run the command the policy binds to LABEL
    100x verified init [--yes]            propose (or with --yes write) a starter policy

    --name LABEL   label for this check (default: "verify"); the receipt records one
                   entry per label, so `test`, `typecheck` and `lint` coexist

Writes the receipt to the per-worktree git directory, at
`git rev-parse --git-path 100x/verification-receipt.json` (never inside the worktree,
so it is not a change and cannot be committed), binding the command, its exit code and a
fingerprint of the exact file content that was verified, signed with HMAC-SHA256.
The key is ~/.config/100x/receipt.key (created 0600 on first use; HUNDREDX_KEY_FILE
overrides it). Any content change -- tracked, staged or a new untracked file --
invalidates the receipt; staging or committing does not, because no content moves.

When .claude/verification-policy.json binds LABEL to a command, only that exact
command may be recorded under LABEL; anything else is refused, so `--name test -- true`
cannot stand in for the real suite.

Examples:
    100x verified --name test      -- npm test
    100x verified --name typecheck -- npx tsc --noEmit
    100x verified --name test                 # uses the policy's command for `test`

Refuses (exit 2) when a variable that can turn a check into a no-op is set
(PYTEST_ADDOPTS, PYTEST_PLUGINS, NODE_OPTIONS, GOFLAGS, LD_PRELOAD,
DYLD_INSERT_LIBRARIES, BASH_ENV, ENV, npm_config_*shell*), when the command's program,
or the interpreter its `#!` line names, would come from a PATH entry inside the
repository or a temp directory, or when the git directory's 100x/ or the receipt is
a symlink. A .claude/verification-receipt.json left by an older version is ignored.

Exits with the wrapped command's exit code (2 on a usage or policy refusal).

`init` reads the repository's own entry points (package.json scripts, Makefile targets,
pyproject.toml / pytest.ini / ruff.toml / mypy.ini, go.mod, Cargo.toml), prints the
.claude/verification-policy.json it would write and which file and key each command
came from, and writes nothing unless --yes is given. It never runs a detected command,
never invents one, refuses to overwrite a policy (also one committed at HEAD), and exits
1 with "no checks found" when the repository declares none."""


class Refusal(Exception):
    """A reason not to record a receipt; the message says how to fix it."""


def _inside(path, root):
    path, root = os.path.realpath(path), os.path.realpath(root)
    return path == root or path.startswith(root.rstrip(os.sep) + os.sep)


def _temp_roots():
    roots = [tempfile.gettempdir(), "/tmp", "/var/tmp", "/dev/shm"]
    # macOS gives each user a private temp dir under /var/folders that TMPDIR usually
    # names; when TMPDIR is unset or redirected, gettempdir() no longer returns it.
    if sys.platform == "darwin":
        r = subprocess.run(["getconf", "DARWIN_USER_TEMP_DIR"], capture_output=True, text=True)
        if r.returncode == 0:
            roots.append(r.stdout.strip())
    return {os.path.realpath(p) for p in roots if p and os.path.isdir(p)}


def _tool_managed(directory, root):
    """A virtualenv's or node_modules' bin directory inside the repository: on PATH on
    purpose, written by the package manager rather than committed. Only inside the
    repository: the test is by name, which anyone can recreate in a temp directory."""
    d = pathlib.Path(directory)
    return _inside(directory, root) and (
        (d.parent / "pyvenv.cfg").is_file() or
        (d.name == ".bin" and d.parent.name == "node_modules"))


def resolve_executable(name, root):
    """(path to run, its real path) for argv[0], or raise Refusal.

    A program found first in a PATH entry inside the repository or a temp directory
    shadows the real tool: a committed `bin/pytest` or a planted `/tmp/x/npm` that
    exits 0 would make any receipt pass. A symlink there to a system binary is fine,
    so the check is on the real path of what would run.
    """
    if os.sep in name:
        path = os.path.join(root, name)
        return path, os.path.realpath(path)
    temps = _temp_roots()
    for entry in os.environ.get("PATH", "").split(os.pathsep):
        directory = os.path.join(root, entry or ".")
        cand = os.path.join(directory, name)
        if not (os.path.isfile(cand) and os.access(cand, os.X_OK)):
            continue
        real = os.path.realpath(cand)
        where = "the repository" if _inside(real, root) else next(
            (t for t in temps if _inside(real, t)), None)
        if where and not _tool_managed(directory, root):
            raise Refusal(f"`{name}` resolves to {real}, inside {where}, ahead of the "
                          f"system's copy on PATH; a program there can fake a pass. "
                          f"Remove {entry or '.'} from PATH, or name the program by "
                          f"its path in the policy")
        return cand, real
    raise Refusal(f"`{name}` was not found on PATH")


def _shebang_interpreter(path):
    """The program a `#!/usr/bin/env [-S] NAME` line looks up on PATH, else None."""
    try:
        with open(path, "rb") as f:
            line = f.readline(256)
    except OSError:
        return None
    if not line.startswith(b"#!"):
        return None
    words = line[2:].decode("utf-8", "replace").split()
    if not words or os.path.basename(words[0]) != "env":
        return None
    rest = [w for w in words[1:] if not w.startswith("-") and "=" not in w]
    return rest[0] if rest else None


def check_executable(name, root):
    """resolve_executable, plus the same rule for the interpreter an `env` shebang
    finds on PATH: `npm` is `#!/usr/bin/env node`, so a fake `node` first on PATH
    decides the result while the receipt names the real npm."""
    exe, real = resolve_executable(name, root)
    interp = _shebang_interpreter(real)
    if interp and os.sep not in interp:
        resolve_executable(interp, root)
    return exe, real


def _check_receipt_path(root):
    """The receipt's path, or raise Refusal when a symlink could redirect the write
    (receipts.receipt_path refuses one at `100x/` or at the receipt itself)."""
    try:
        return receipt_path(root)
    except GateError as e:
        raise Refusal(str(e))


def _ensure_receipt_dir(root):
    path = _check_receipt_path(root)
    try:
        os.mkdir(path.parent, 0o700)
    except FileExistsError:
        pass
    except OSError as e:
        raise Refusal(f"cannot create {path.parent} ({e})")
    return _check_receipt_path(root)    # again: nothing may have swapped in a link


@contextlib.contextmanager
def _receipt_lock(root):
    """Serialize concurrent read-merge-write updates so parallel checks do not
    overwrite each other's entries in verification-receipt.json."""
    path = _ensure_receipt_dir(root)
    lock_path = path.parent / ".verification-receipt.lock"
    fd = None
    locked = False
    try:
        import fcntl
        fd = os.open(lock_path,
                     os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0), 0o600)
        fcntl.flock(fd, fcntl.LOCK_EX)
        locked = True
    except (ImportError, OSError):
        if fd is not None:
            try:
                os.close(fd)
            except OSError:
                pass
            fd = None
    try:
        yield
    finally:
        if fd is not None:
            if locked:
                try:
                    import fcntl
                    fcntl.flock(fd, fcntl.LOCK_UN)
                except (ImportError, OSError):
                    pass
            try:
                os.close(fd)
            except OSError:
                pass


def _write_receipt(root, text):
    """Write through _paths.safe_write_text, contained in the resolved git directory
    rather than the worktree: a linked worktree's git directory is
    <main>/.git/worktrees/<name>/, outside the worktree it belongs to."""
    path = _ensure_receipt_dir(root)
    return safe_write_text(path, text, path.parent.parent, origin="verified")


def _display_path(path):
    """The executable's real path, with the home directory written as `~`: receipts
    must not carry a username or home layout (tests/test_safety.sh), and `~/x` still
    names exactly one file for the person reading it."""
    home = os.path.realpath(os.path.expanduser("~"))
    if _inside(path, home):
        return "~" + path[len(home):]
    return path


def _policy_sha(root):
    path = pathlib.Path(root) / POLICY
    if not path.is_file():
        return "absent"
    return hashlib.sha256(path.read_text().encode()).hexdigest()


# ---------------------------------------------------------------- init: starter policy

INIT_KINDS = ("test", "lint", "typecheck", "build")
# Script and target names a repository uses for each kind. Only these exact names count:
# `check` or `ci` could mean anything, and guessing what they run is inventing a command.
NODE_SCRIPTS = {"test": ("test",), "lint": ("lint",),
                "typecheck": ("typecheck", "type-check"), "build": ("build",)}
MAKE_TARGETS = {"test": ("test", "tests"), "lint": ("lint",),
                "typecheck": ("typecheck", "type-check"), "build": ("build",)}
LOCKFILES = (("pnpm-lock.yaml", "pnpm"), ("yarn.lock", "yarn"), ("bun.lockb", "bun"),
             ("bun.lock", "bun"), ("package-lock.json", "npm"),
             ("npm-shrinkwrap.json", "npm"))
MAKEFILES = ("GNUmakefile", "makefile", "Makefile")      # the order `make` itself tries
NPM_PLACEHOLDER = re.compile(r"no test specified")      # what `npm init` writes as `test`
MAX_MANIFEST = 1_000_000


def _text(path):
    try:
        if path.is_file() and path.stat().st_size <= MAX_MANIFEST:
            return path.read_text(errors="replace")
    except OSError:
        pass                          # unreadable manifest: treated as absent
    return None


def _node_candidates(root, skipped):
    path = root / "package.json"
    text = _text(path)
    if text is None:
        return []
    try:
        manifest = json.loads(text.lstrip("\ufeff"))
    except ValueError:
        skipped.append("package.json is not valid JSON, so no script was read from it")
        return []
    if not isinstance(manifest, dict):
        skipped.append("package.json is not a JSON object, so no script was read from it")
        return []
    scripts, declared = manifest.get("scripts"), manifest.get("packageManager")
    if not isinstance(scripts, dict):
        return []
    manager = source = None
    if isinstance(declared, str) and declared.split("@")[0] in ("npm", "pnpm", "yarn", "bun"):
        manager, source = declared.split("@")[0], "package.json packageManager"
    if manager is None:
        for lock, name in LOCKFILES:
            if (root / lock).is_file():
                manager, source = name, lock
                break
    if manager is None:
        manager, source = "npm", "no lockfile, npm's default"
    found = []
    for kind in INIT_KINDS:
        for name in NODE_SCRIPTS[kind]:
            body = scripts.get(name)
            if not isinstance(body, str) or not body.strip():
                continue
            if kind == "test" and NPM_PLACEHOLDER.search(body):
                skipped.append("package.json scripts.test is npm's placeholder "
                               "(\"no test specified\"), so no test check was proposed")
                break
            # `bun test` is bun's own runner, not the script, so bun always goes via `run`
            command = (f"{manager} test" if name == "test" and manager != "bun"
                       else f"{manager} run {name}")
            found.append((kind, "node", command,
                          f"package.json scripts.{name} ({manager}, from {source})"))
            break
    return found


def _make_candidates(root):
    text = used = None
    names = set(os.listdir(root))       # exact names: is_file() would match `makefile` to `Makefile` on macOS
    for name in MAKEFILES:
        if name in names:
            text, used = _text(root / name), name
            break
    if text is None:
        return []
    targets = set()
    for head in re.findall(r"^([^\s#:=][^#:=\n]*):(?!=|:=)", text, re.M):
        targets.update(head.split())
    found = []
    for kind in INIT_KINDS:
        for name in MAKE_TARGETS[kind]:
            if name in targets:
                found.append((kind, "make", f"make {name}", f"{used} target `{name}:`"))
                break
    return found


def _section(text, header):
    """The body of `[header]` or any `[header.*]` table in a TOML file, else None."""
    pattern = re.compile(r"^\[" + re.escape(header) + r"(?:\.[^\]\n]*)?\][ \t]*$", re.M)
    hits = list(pattern.finditer(text))
    if not hits:
        return None
    parts = []
    for hit in hits:
        nxt = re.compile(r"^\[", re.M).search(text, hit.end())
        parts.append(text[hit.end():nxt.start() if nxt else len(text)])
    return "\n".join(parts)


def _python_candidates(root):
    pyproject = _text(root / "pyproject.toml") or ""

    def declared(table, *files):
        for name in files:
            if (root / name).is_file():
                return name
        return f"pyproject.toml [{table}]" if _section(pyproject, table) is not None else None

    found = []
    where = declared("tool.pytest", "pytest.ini")
    if where:
        found.append(("test", "python", "pytest", f"{where} configures pytest"))
    where = declared("tool.ruff", "ruff.toml", ".ruff.toml")
    if where:
        found.append(("lint", "python", "ruff check", f"{where} configures ruff"))
    where = declared("tool.mypy", "mypy.ini", ".mypy.ini")
    if where:
        body = (_text(root / where) if not where.startswith("pyproject")
                else _section(pyproject, "tool.mypy")) or ""
        # mypy refuses to run with no target; `.` is its own documented "everything"
        command = "mypy" if re.search(r"^files\s*=", body, re.M) else "mypy ."
        note = "" if command == "mypy" else ", no `files` key so `.`"
        found.append(("typecheck", "python", command, f"{where} configures mypy{note}"))
    return found


def _toolchain_candidates(root):
    found = []
    if (root / "go.mod").is_file():
        found += [("lint", "go", "go vet ./...", "go.mod (a Go module; go vet is the "
                   "toolchain's own check)"),
                  ("test", "go", "go test ./...", "go.mod (a Go module)")]
    if (root / "Cargo.toml").is_file():
        found += [("lint", "rust", "cargo clippy", "Cargo.toml (a Cargo package)"),
                  ("test", "rust", "cargo test", "Cargo.toml (a Cargo package)")]
    return found


def detect_checks(root):
    """({label: (command, reason)}, [notes on what was left out]); reads files only.

    Per kind the sources are tried in the order package.json, Makefile, pyproject and
    friends, go.mod, Cargo.toml. A Makefile target covers what the manifests after it
    declare for that kind (it usually wraps them) and yields to package.json, which is
    first. Different language ecosystems all stay, labelled `test-node`, `test-python`,
    so a repository with two of them is not half checked.
    """
    root, skipped = pathlib.Path(root), []
    ordered = (_node_candidates(root, skipped) + _make_candidates(root)
               + _python_candidates(root) + _toolchain_candidates(root))
    checks = {}
    for kind in INIT_KINDS:
        chosen = []
        for cand in (c for c in ordered if c[0] == kind):
            _, eco, command, why = cand
            if eco == "make" and any(c[1] == "node" for c in chosen):
                skipped.append(f"Makefile target for {kind} not used: package.json "
                               f"already declares {kind}")
            elif any(c[1] == "make" for c in chosen):
                skipped.append(f"{why}: the Makefile's {kind} target comes first")
            else:
                chosen.append(cand)
        for _, eco, command, why in chosen:
            label = kind if len(chosen) == 1 else f"{kind}-{eco}"
            checks[label] = (command, why)
    return checks, skipped


INIT_USAGE = """100x verified init -- propose a starter .claude/verification-policy.json

    100x verified init           print the policy and why each command was chosen
    100x verified init --yes     write it (refuses if a policy already exists)

Commands come only from what the repository declares; none is run. Exit 1 with
"no checks found" when it declares none, 2 when a policy already exists."""


def init_main(argv):
    if any(a in ("-h", "--help") for a in argv):
        print(INIT_USAGE)
        return 0
    unknown = [a for a in argv if a != "--yes"]
    if unknown:
        print(f"verified init: unexpected arguments: {' '.join(unknown)}\n\n{INIT_USAGE}",
              file=sys.stderr)
        return 2
    root = repo_root()
    if not root:
        print("verified init: not a git repository; the gate needs one", file=sys.stderr)
        return 2
    target = pathlib.Path(root) / POLICY
    committed = _git(["show", "HEAD:" + POLICY], root) is not None
    if os.path.lexists(target) or committed:
        print(f"verified init: {POLICY} already exists"
              f"{' (committed at HEAD)' if committed else ''}; leaving it alone. "
              f"Edit it by hand.", file=sys.stderr)
        return 2
    checks, skipped = detect_checks(root)
    if not checks:
        print("verified init: no checks found. Looked for package.json scripts "
              "(test, lint, typecheck, build), Makefile targets, pytest/ruff/mypy "
              "config, go.mod and Cargo.toml; none declares one.", file=sys.stderr)
        for note in skipped:
            print(f"  - {note}", file=sys.stderr)
        return 1
    policy = json.dumps({"required_checks": {k: v[0] for k, v in checks.items()}},
                        indent=2) + "\n"
    width = max(map(len, checks))
    if "--yes" in argv:
        try:
            safe_write_text(target, policy, root, origin="verified")
        except OSError as exc:
            print(f"verified init: cannot write {POLICY}: {exc.strerror or exc}", file=sys.stderr)
            return 2
        print(f"verified init: wrote {POLICY}")
    else:
        print(f"Proposed {POLICY} (nothing written; add --yes to write it):\n")
    print(policy)
    print("Why each command:")
    for label, (command, why) in checks.items():
        print(f"  {label:<{width}}  {command:<20}  {why}")
    for note in skipped:
        print(f"  not used: {note}")
    if "--yes" in argv:
        print("\nCommit the policy so the gate enforces it, then run each check: "
              "`100x verified --name <label>`.")
    return 0


def parse(argv):
    argv = list(argv)
    name, cmd = "verify", None
    if "--" in argv:
        i = argv.index("--")
        argv, cmd = argv[:i], argv[i + 1:]
    if "--name" in argv:
        i = argv.index("--name")
        if i + 1 >= len(argv):
            raise SystemExit("verified: --name needs a label")
        name = argv[i + 1]
        del argv[i:i + 2]
    if cmd is None:
        cmd = argv
    elif argv:
        raise SystemExit(f"verified: unexpected arguments before `--`: {' '.join(argv)}")
    return name, cmd


def main(argv):
    if argv and argv[0] == "init":
        return init_main(argv[1:])
    own = argv[:argv.index("--")] if "--" in argv else argv
    if not argv or any(a in ("--help", "-h") for a in own):
        print(USAGE)
        return 0
    try:
        name, cmd = parse(argv)
    except SystemExit as e:
        print(e, file=sys.stderr)
        return 2

    root = repo_root()
    if not root:
        if not cmd:
            print("verified: no command given", file=sys.stderr)
            return 2
        print("verified: not a git repository; running command without a receipt",
              file=sys.stderr)
        return subprocess.run(cmd).returncode

    try:
        policy = load_policy(root)
        key = load_key(create=True)
    except GateError as e:
        print(f"verified: {e}", file=sys.stderr)
        return 2
    for note in (policy or {}).get("notes", []):
        print(f"verified: warning: {note}", file=sys.stderr)
    legacy = legacy_note(root)
    if legacy:
        print(f"verified: note: {legacy}", file=sys.stderr)

    bound = (policy or {}).get("required", {}).get(name)
    if not cmd:
        if bound is None:
            print(f"verified: no command given and the policy binds no command to "
                  f"`{name}`\n\n{USAGE}", file=sys.stderr)
            return 2
        cmd = bound
    elif bound is not None and cmd != bound:
        print(f"verified: refusing to record `{shlex.join(cmd)}` as `{name}`: the policy "
              f"binds `{name}` to `{shlex.join(bound)}`.\nRun `100x verified --name "
              f"{name}` to use the policy's command, or record this under another label.",
              file=sys.stderr)
        return 2

    try:
        set_vars = runner_env_set()
        if set_vars:
            raise Refusal(f"{', '.join(set_vars)} is set; it can change what "
                          f"`{shlex.join(cmd)}` runs without changing the command the "
                          f"receipt records. Unset it and re-run")
        _check_receipt_path(root)
        exe, exe_real = check_executable(cmd[0], root)
    except Refusal as e:
        print(f"verified: refusing to record `{name}`: {e}", file=sys.stderr)
        return 2

    before = fingerprint()
    t0 = time.time()
    try:
        rc = subprocess.run(cmd, cwd=root, executable=exe).returncode
    except OSError as e:
        print(f"verified: cannot run `{shlex.join(cmd)}`: {e}", file=sys.stderr)
        rc = 127
    dur = round(time.time() - t0, 2)
    after = fingerprint()
    if before != after:
        # the command itself mutated the tree (codegen, formatter, snapshot write).
        # Bind to the POST state, since that is what would be committed.
        print(f"verified: tree changed during '{name}' -- receipt bound to post-run state",
              file=sys.stderr)

    entry = {
        "argv": list(cmd), "command": shlex.join(cmd), "exit_code": rc,
        "fingerprint": after, "duration_s": dur, "exe": _display_path(exe_real),
        "policy_sha": _policy_sha(root),
        "at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
    }
    entry["sig"] = sign(key, name, entry)
    try:                                # re-checked: the check itself may have planted a link
        with _receipt_lock(root):
            try:
                existing = read_receipt(root) or {}
            except GateError:
                existing = {}           # replaced below; nothing in it is carried
            old = existing.get("checks")
            # Carry forward only entries this key signed for this exact content; a stale or
            # foreign entry would otherwise ride along under a fresh signature's file.
            checks = {k: v for k, v in (old or {}).items()
                      if isinstance(v, dict) and v.get("fingerprint") == after
                      and signature_ok(key, k, v)}
            checks[name] = entry
            path = _write_receipt(root, json.dumps({"version": RECEIPT_VERSION,
                                                    "checks": checks}, indent=2) + "\n")
    except Refusal as e:
        print(f"verified: refusing to record `{name}`: {e}", file=sys.stderr)
        return 2
    status = "PASS" if rc == 0 else f"FAIL(rc={rc})"
    print(f"verified: {name} {status} in {dur}s -> {show(path, root)}", file=sys.stderr)
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
