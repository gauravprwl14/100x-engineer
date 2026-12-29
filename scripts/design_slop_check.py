#!/usr/bin/env python3
"""100x entrypoint for skills/design-craft/scripts/slop_check.py (detachable boundary)."""
import importlib.util
import pathlib
import sys

TARGET = pathlib.Path(__file__).resolve().parent.parent / "skills" / "design-craft" / "scripts" / "slop_check.py"
if not TARGET.exists():
    sys.stderr.write(f"design_slop_check: missing {TARGET}\n")
    sys.exit(2)
sys.path.insert(0, str(TARGET.parent))
sys.argv[0] = "100x design_slop_check"
spec = importlib.util.spec_from_file_location("__main__", TARGET)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
