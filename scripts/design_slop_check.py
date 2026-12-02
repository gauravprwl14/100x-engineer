#!/usr/bin/env python3
"""100x entrypoint for skills/design-craft/scripts/slop_check.py (detachable boundary)."""
import pathlib
import runpy
import sys

TARGET = pathlib.Path(__file__).resolve().parent.parent / "skills" / "design-craft" / "scripts" / "slop_check.py"
if not TARGET.exists():
    sys.stderr.write(f"design_slop_check: missing {TARGET}\n")
    sys.exit(2)
sys.path.insert(0, str(TARGET.parent))
runpy.run_path(str(TARGET), run_name="__main__")
