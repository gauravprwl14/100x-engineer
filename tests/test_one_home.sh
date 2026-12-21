#!/usr/bin/env bash
# One home for per-user 100x data (scripts/_paths.py user_home/user_path), the way Claude
# Code keeps everything under ~/.claude. Checks the resolver (default, HUNDREDX_HOME, a
# tool's own override, the legacy fallback), that pr-review resolves through it, and that
# no script or hook builds its own per-user path: the scanner flags each seeded pattern
# and nothing in the real tree.
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TMP="$(cd "$(mktemp -d)" && pwd -P)"; OUT="$TMP/out"
trap 'rm -rf "$TMP"' EXIT
unset HUNDREDX_HOME PR_REVIEW_HOME PR_REVIEW_OUT
PASS=0; FAIL=0
ok()  { PASS=$((PASS+1)); printf '  ok   %-66s\n' "$1"; }
bad() { FAIL=$((FAIL+1)); printf '  FAIL %-66s\n' "$1"; [ -s "$OUT" ] && sed 's/^/       /' "$OUT" | head -8; }
is()  { [ "$2" = "$3" ] && ok "$1" || { bad "$1"; echo "       want: $3"; echo "       got:  $2"; }; }

# resolve <home> [VAR=value...] <python expr>: prints str(<expr>) from scripts/_paths.py
resolve() {
  local home="$1"; shift; local expr="${!#}"; set -- "${@:1:$#-1}"
  env HOME="$home" "$@" python3 -c "import sys; sys.path.insert(0, '$ROOT/scripts'); from _paths import *; print($expr)" 2>"$OUT"
}

echo "== resolver"
H="$TMP/h1"; mkdir -p "$H"
is "default home is ~/.config/100x" "$(resolve "$H" 'user_home()')" "$H/.config/100x"
is "a store sits under the home" "$(resolve "$H" 'user_path("facts")')" "$H/.config/100x/facts"
is "HUNDREDX_HOME moves every store" "$(resolve "$H" HUNDREDX_HOME="$TMP/elsewhere" 'user_path("facts")')" "$TMP/elsewhere/facts"
is "a relative HUNDREDX_HOME is made absolute" "$(cd "$TMP" && resolve "$H" HUNDREDX_HOME=rel 'user_home()')" "$TMP/rel"
is "a tool's own override still wins" "$(resolve "$H" X_DIR="$TMP/own" 'user_path("facts", env="X_DIR")')" "$TMP/own"
is "an empty tool override is ignored" "$(resolve "$H" X_DIR= 'user_path("facts", env="X_DIR")')" "$H/.config/100x/facts"

echo "== legacy fallback"
mkdir -p "$H/.old-store"
is "old path used while only it exists" "$(resolve "$H" 'user_path("store", legacy=".old-store")')" "$H/.old-store"
grep -q "move it to $H/.config/100x/store" "$OUT" && ok "  says where to move it" || bad "  no move hint"
mkdir -p "$H/.config/100x/store"
is "new path wins once it exists" "$(resolve "$H" 'user_path("store", legacy=".old-store")')" "$H/.config/100x/store"
[ ! -s "$OUT" ] && ok "  no hint once moved" || bad "  hint printed after the move"
H2="$TMP/h2"; mkdir -p "$H2"
is "no old path: the new one" "$(resolve "$H2" 'user_path("store", legacy=".old-store")')" "$H2/.config/100x/store"
mkdir -p "$H2/.old-store"
is "HUNDREDX_HOME set: the old path is not used" \
  "$(resolve "$H2" HUNDREDX_HOME="$TMP/chosen" 'user_path("store", legacy=".old-store")')" "$TMP/chosen/store"
grep -q "move it to $TMP/chosen/store" "$OUT" && ok "  but says the old data is still there" || bad "  old data left without a word"
resolve "$H2" 'user_path("store", legacy=".old-store"), user_path("store", legacy=".old-store")' >/dev/null
[ "$(grep -c 'move it to' "$OUT")" = 1 ] && ok "hint printed once per process" || bad "hint repeated ($(grep -c 'move it to' "$OUT") times)"

echo "== importing work.py leaves bytecode caching alone"
got="$(cd "$ROOT/scripts" && python3 -c 'import sys; import work; print(sys.dont_write_bytecode)' 2>"$OUT")"
is "import work keeps sys.dont_write_bytecode False" "$got" "False"

echo "== pr-review resolves through the home"
H3="$TMP/h3"; mkdir -p "$H3"
URL=https://git.example.com/acme/widgets/pull/1
is "default under the 100x home" "$(HOME="$H3" python3 "$ROOT/scripts/pr_review.py" out-dir --url $URL 2>"$OUT")" \
  "$H3/.config/100x/pr-review/reviews/git.example.com/acme/widgets"
mkdir -p "$H3/.config/pr-review"
is "existing ~/.config/pr-review still used" "$(HOME="$H3" python3 "$ROOT/scripts/pr_review.py" out-dir --url $URL 2>"$OUT")" \
  "$H3/.config/pr-review/reviews/git.example.com/acme/widgets"
is "PR_REVIEW_HOME still wins" "$(HOME="$H3" PR_REVIEW_HOME="$TMP/prh" python3 "$ROOT/scripts/pr_review.py" out-dir --url $URL 2>"$OUT")" \
  "$TMP/prh/reviews/git.example.com/acme/widgets"

# scan <dir>...: one line per per-user path a script builds itself, outside _paths.py.
# Joining Claude Code's own folder (.claude, a name for it) is allowed only to reach its
# transcripts (`projects`); a file of ours inside it is a second home.
scan() {
  python3 - "$@" <<'PY'
import ast, pathlib, sys
CLAUDE_DIR = {".claude", ".cc-1", "DEFAULT_CONFIG_DIR", "home_dir"}
def name(n):
    return n.value if isinstance(n, ast.Constant) else getattr(n, "id", getattr(n, "attr", None))
def is_home(n):
    return isinstance(n, ast.Call) and getattr(n.func, "attr", None) == "home"
def tilde(n):
    return isinstance(n, ast.Constant) and isinstance(n.value, str) and n.value.startswith("~/")
def bare_path(n, parent):
    # "~/.x/y" on its own is a path; a sentence that mentions one, or an f-string piece, is not
    return tilde(n) and not any(c.isspace() for c in n.value) and not isinstance(parent, ast.JoinedStr)
for d in sys.argv[1:]:
    for f in sorted(pathlib.Path(d).glob("*.py")):
        if f.name == "_paths.py" or f.name[:2].isdigit():
            continue          # the resolver itself; numbered research harvesters
        tree = ast.parse(f.read_text(), str(f))
        parent = {c: p for p in ast.walk(tree) for c in ast.iter_child_nodes(p)}
        for n in ast.walk(tree):
            why = None
            if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Div) and is_home(n.left):
                up = parent.get(n)
                deeper = name(up.right) if isinstance(up, ast.BinOp) and isinstance(up.op, ast.Div) and up.left is n else "projects"
                why = None if name(n.right) in CLAUDE_DIR and deeper == "projects" else "Path.home() / ..."
            elif isinstance(n, ast.Call) and getattr(n.func, "attr", None) == "joinpath" and is_home(n.func.value):
                first = n.args[0] if n.args else None
                why = None if first is not None and name(first) in CLAUDE_DIR else "Path.home().joinpath(...)"
            elif isinstance(n, ast.Constant) and bare_path(n, parent.get(n)):
                why = f'"{n.value}"'
            elif isinstance(n, ast.Tuple) and n.elts and isinstance(n.elts[0], ast.Constant) and n.elts[0].value == ".config":
                why = '(".config", ...)'
            if why:
                print(f"{f}:{n.lineno}: {why}: use _paths.user_path()")
PY
}

echo "== scanner: seeded patterns"
FX="$TMP/fx"; mkdir -p "$FX"
cat > "$FX/bad.py" <<'PY'
import os, pathlib
from pathlib import Path
A = pathlib.Path.home() / ".config" / "mytool"
B = Path.home().joinpath(".mytool", "log")
C = os.path.expanduser("~/.mytool/x.json")
D = pathlib.Path("~/.config/100x/x").expanduser()
E = (".config", "100x", "x")
F = "~/.config/100x/facts"
G = Path.home() / ".claude" / "our-file.json"
PY
cat > "$FX/good.py" <<'PY'
import os, pathlib
from pathlib import Path
from _paths import user_path
A = user_path("mytool", env="MYTOOL_DIR")
B = Path.home() / ".claude" / "projects"
B2 = Path.home() / ".claude"
B3 = ", ".join(f"~/{d}/projects" for d in ("a",))
home = pathlib.Path.home().resolve()
C = os.path.realpath(os.path.expanduser("~"))
D = "see ~/.config/100x/work.json"
LEGACY = ".config/old-tool"
PY
scan "$FX" >"$OUT"
for line in 3 4 5 6 7 8 9; do grep -q "bad.py:$line:" "$OUT" && ok "flags bad.py line $line" || bad "missed bad.py line $line"; done
grep -q "good.py" "$OUT" && bad "false positive in good.py" || ok "no false positive in good.py"

echo "== scanner: the real tree"
scan "$ROOT/scripts" "$ROOT/hooks" >"$OUT"
[ ! -s "$OUT" ] && ok "no script or hook builds its own per-user path" || bad "per-user paths outside _paths.py"

echo
echo "one_home: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]
