#!/usr/bin/env python3
"""UserPromptSubmit: compact UX pattern & DESIGN.md nudge on UI/product build prompts.

Across 146 real sessions, passive UI/planning skills fired 0 times when users wrote
natural-language prompts ("redesign Idea Library", "build the dashboard panel",
"add tag filters"). This hook adds one compact line (<= 300 chars) ONLY when a prompt
asks to build, redesign, or change a UI surface or agentic workflow, naming the exact
`100x ux_pattern show` lookup (and `DESIGN.md` taste rules when present).

Adds context only, never blocks. Zero network, no subprocess, fail-open.
HUNDREDX_UX_PATTERN=off turns it off.
SOURCE: original (research/43-findings-product-manager-skill-eval.md)
"""
import json, os, pathlib, re, sys

SCRIPTS = pathlib.Path(__file__).resolve().parent.parent / "scripts"
MAX_CHARS = 8000
MIN_PROMPT_CHARS = 15
MAX_SKIP_CHARS = 120
FENCE = re.compile(r"```.*?```", re.S)
PASTED = re.compile(r"<pasted_content\b.*?</pasted_content[^>]*>", re.S | re.I)

# Must have BOTH a build/change intent verb AND a UI/UX/screen/agentic-surface noun.
# Keeps false positives near zero on status checks, approvals, git/PR ops, and backend fixes.
INTENT_RX = re.compile(
    r"\b(?:build|create|add|redesign|design|rework|revamp|make|improve|update|change|wire|"
    r"integrate|implement|polish|clean\s+up|simplify|refactor|prototype|mockup|preview)\b",
    re.I,
)
SURFACE_RX = re.compile(
    r"\b(?:ui|ux|ui/ux|screen|screens|page|pages|dashboard|sidebar|navbar|header|toolbar|"
    r"filter|filters|facet|facets|tag\s+filter|tags|chip|chips|combobox|dropdown|modal|"
    r"drawer|card|cards|grid|feed|library|studio|carousel|thumbnail|thumbnails|layout|"
    r"checkout|onboarding|settings\s+page|form|wizard|stepper|button|buttons|picker|"
    r"mockup|mock|preview|agentic|orchestrator|showrunner|workspace|canvas|artifact|"
    r"data\s+tables?|table\s+views?|bulk\s+actions?|empty\s+states?|bottom\s+sheets?|"
    r"bottom\s+nav|pull\s+to\s+refresh|side\s+panels?|chrome\s+extensions?|"
    r"browser\s+extensions?|content\s+scripts?|shadow\s+dom|"
    r"(?:ui|page|dom|extension)\s+overlays?)\b",
    re.I,
)
# Skip pure git/PR/merge/review/status prompts even if a branch name contains a UI word.
SKIP_RX = re.compile(
    r"^\s*(?:yes|yep|yeah|ok|okay|sure|go\s+ahead|push|merge|commit|rebase|pull|deploy|"
    r"what\s+is\s+the\s+status|check\s+status|open\s+(?:a\s+)?pr|review\s+(?:the\s+)?pr)\b",
    re.I,
)
REDESIGN_RX = re.compile(r"\b(?:redesign|rework|revamp|replace\s+(?:the\s+)?(?:ui|screen|page)|make\s+it\s+(?:look|feel))\b", re.I)


def should_fire(prompt):
    if not isinstance(prompt, str):
        return False
    stripped = prompt.lstrip()
    if not stripped or stripped.startswith("/"):
        return False
    cleaned = PASTED.sub("", FENCE.sub("", stripped))
    if len(cleaned) > MAX_CHARS or len(cleaned.strip()) < MIN_PROMPT_CHARS:
        return False
    if SKIP_RX.match(cleaned) and len(cleaned.strip()) < MAX_SKIP_CHARS:
        return False
    return bool(INTENT_RX.search(cleaned) and SURFACE_RX.search(cleaned))


def main(payload):
    if os.environ.get("HUNDREDX_UX_PATTERN", "").strip().lower() == "off":
        return None
    prompt = payload.get("prompt") if isinstance(payload, dict) else None
    if not should_fire(prompt):
        return None
    if str(SCRIPTS) not in sys.path:
        sys.path.insert(0, str(SCRIPTS))
    import ux_pattern
    cwd = payload.get("cwd") if isinstance(payload.get("cwd"), str) else os.getcwd()
    reg = ux_pattern.load_registry(cwd=cwd)
    arch, mods = ux_pattern.resolve_query(prompt, reg)
    parts = ["100x ux_pattern show"]
    if arch:
        parts.append(f"--app {arch['id']}")
    if mods:
        parts.append("--modules " + ",".join(m["id"] for m in mods))
    design_md = ux_pattern.find_design_md(cwd=cwd)
    taste_count = len(ux_pattern.parse_taste_log(design_md)) if design_md else 0
    if taste_count:
        parts.append("--taste")
    cmd = " ".join(parts)
    extra = []
    if taste_count:
        extra.append(f"DESIGN.md has {taste_count} taste rules (T1..T{taste_count})")
    if REDESIGN_RX.search(prompt):
        extra.append("ship redesigns as a switchable preview before replacing production UI")
    tail = ("; " + "; ".join(extra)) if extra else ""
    note = f"UX pattern match — run `{cmd}` for cardinality/progressive-disclosure rules & refs before coding{tail}."
    return {"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": note}}


if __name__ == "__main__":
    try:
        raw = sys.stdin.read()
        try:
            payload = json.loads(raw) if raw.strip() else None
        except ValueError:
            payload = None
        out = main(payload)
        if out:
            print(json.dumps(out))
    except Exception:  # fail-open: a prompt hook that crashes would block every message
        pass
    sys.exit(0)
