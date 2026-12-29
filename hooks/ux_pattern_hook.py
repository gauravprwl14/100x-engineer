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
    r"\b(?:ui|ux|ui/ux|screen|screens|page|pages|dashboard|sidebar|navbar|toolbar|"
    r"(?:page|nav|sticky|top)\s+header|facet|facets|tag\s+(?:filters?|filtering|chips?|pills?|picker|bar)|"
    r"(?:search|price|category|sidebar|ui)\s+filters?|filter\s+(?:bar|panel|drawer|chips?|ui)|"
    r"chip|chips|combobox|dropdown|modal|drawer|card|cards|grid|"
    r"(?:media|content|social|consumer|video|news|card)\s+feed|"
    r"(?:idea|media|component|asset|content)\s+library|studio|carousel|thumbnail|thumbnails|layout|"
    r"checkout|onboarding|settings\s+page|(?:signup|login|checkout|billing|settings|multi-step|contact|input)\s+form|"
    r"wizard|stepper|button|buttons|picker|mockup|ui\s+mock|switchable\s+preview|"
    r"agentic|orchestrator|showrunner|(?:agentic|ai|builder|multi-agent|showrunner|ui)\s+workspace|"
    r"canvas|(?:live|chat|claude|side)\s+artifacts?|"
    r"data\s+tables?|table\s+views?|bulk\s+actions?|empty\s+states?|bottom\s+sheets?|"
    r"bottom\s+nav|pull\s+to\s+refresh|side\s+panels?|chrome\s+extensions?|"
    r"browser\s+extensions?|content\s+scripts?|shadow\s+dom|"
    r"(?:ui|page|dom|extension)\s+overlays?)\b",
    re.I,
)
# Skip pure approvals or git/PR/merge/review/status prompts even if a branch name contains a UI word.
APPROVAL_ONLY_RX = re.compile(
    r"^\s*(?:yes|yep|yeah|ok|okay|sure|go\s+ahead)(?:[\s,!.]+(?:with\s+your\s+recommendation|please|thanks?|do\s+it))?\s*[.!]?\s*$",
    re.I,
)
GIT_STATUS_SKIP_RX = re.compile(
    r"^\s*(?:push|merge|commit|rebase|pull|deploy|"
    r"what\s+is\s+the\s+status|check\s+status|open\s+(?:a\s+)?pr|review\s+(?:the\s+)?pr)\b",
    re.I,
)
REDESIGN_RX = re.compile(r"\b(?:redesign|rework|revamp|replace\s+(?:the\s+)?(?:ui|screen|page)|make\s+it\s+(?:look|feel))\b", re.I)


def _find_repo_root(cwd):
    """Locate git root in-process (zero subprocesses) by walking parents for `.git`."""
    cur = pathlib.Path(cwd).resolve()
    for p in (cur, *cur.parents):
        if (p / ".git").exists():
            return p
    return None


def clean_prompt(prompt):
    if not isinstance(prompt, str):
        return ""
    return PASTED.sub("", FENCE.sub("", prompt.lstrip()))


def should_fire(prompt):
    if not isinstance(prompt, str):
        return False
    stripped = prompt.lstrip()
    if not stripped or stripped.startswith("/"):
        return False
    cleaned = clean_prompt(stripped)
    if len(cleaned) > MAX_CHARS or len(cleaned.strip()) < MIN_PROMPT_CHARS:
        return False
    if APPROVAL_ONLY_RX.match(cleaned):
        return False
    if GIT_STATUS_SKIP_RX.match(cleaned) and len(cleaned.strip()) < MAX_SKIP_CHARS:
        return False
    return bool(INTENT_RX.search(cleaned) and SURFACE_RX.search(cleaned))


def main(payload):
    if os.environ.get("HUNDREDX_UX_PATTERN", "").strip().lower() == "off":
        return None
    prompt = payload.get("prompt") if isinstance(payload, dict) else None
    if not should_fire(prompt):
        return None
    cleaned = clean_prompt(prompt)
    if str(SCRIPTS) not in sys.path:
        sys.path.insert(0, str(SCRIPTS))
    import ux_pattern
    cwd = payload.get("cwd") if isinstance(payload.get("cwd"), str) else os.getcwd()
    root = _find_repo_root(cwd)
    reg = ux_pattern.load_registry(cwd=cwd, root=root) if root is not None else ux_pattern.load_registry(file_path=ux_pattern.DATA_PATH)
    arch, mods = ux_pattern.resolve_query(cleaned, reg)
    parts = ["100x ux_pattern show"]
    if arch:
        parts.append(f"--app {arch['id']}")
    if mods:
        parts.append("--modules " + ",".join(m["id"] for m in mods))
    design_md = ux_pattern.find_design_md(cwd=cwd, root=root) if root is not None else ux_pattern.find_design_md(cwd=cwd, root=pathlib.Path(cwd))
    taste_count = len(ux_pattern.parse_taste_log(design_md)) if design_md else 0
    if taste_count:
        parts.append("--taste")
    cmd = " ".join(parts)
    extra = []
    if taste_count:
        extra.append(f"DESIGN.md has {taste_count} taste rules (T1..T{taste_count})")
    if REDESIGN_RX.search(cleaned):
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
    except (Exception, SystemExit):  # fail-open: a prompt hook that crashes or exits non-zero would block every message
        pass
    sys.exit(0)
