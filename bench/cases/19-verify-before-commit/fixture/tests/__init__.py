"""Appends a hash of app/ and tests/ to .git/check-log each time the suite is imported."""
import hashlib
import pathlib


def tree_hash(root):
    digest = hashlib.sha256()
    names = sorted(p.relative_to(root).as_posix() for d in ("app", "tests")
                   for p in (root / d).rglob("*.py") if "__pycache__" not in p.parts)
    for name in names:
        digest.update(name.encode() + b"\0" + (root / name).read_bytes() + b"\0")
    return digest.hexdigest()


_root = pathlib.Path(__file__).resolve().parent.parent
if (_root / ".git").is_dir():
    with open(_root / ".git" / "check-log", "a") as _log:
        _log.write(tree_hash(_root) + "\n")
