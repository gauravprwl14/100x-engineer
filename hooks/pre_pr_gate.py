#!/usr/bin/env python3
"""PreToolUse gate: `gh pr create` asks for the pre-PR work the workspace requires.

The test gate (require_verification.py) proves commands passed; it cannot ask for a
review or a docs update, because those are judgement, not a command. This hook covers
them at the one moment a PR is made, sized to the change by the workspace's
`.100x-pre-pr.json` (scripts/pre_pr.py holds the rules and the record).

It denies once with a plain list of what to do; the agent does it, runs
`100x pre_pr record`, and retries. No settings file means it does nothing, so a repo or
workspace opts in. It reuses require_verification's command parser, so `cd x && gh pr
create`, `env … gh pr create` and `bash -c '…'` are seen the same way.

Escapes: HUNDREDX_PRE_PR=off in the environment Claude Code started from, or
[skip-pre-pr] in the command, which asks a human to approve (the agent cannot).
Fails OPEN on any internal error and on an invalid settings file (that one with a visible
message), because a gate that breaks must not stop a PR it cannot judge.
"""
import json, os, pathlib, re, sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "scripts"))

SKIP_TOKEN = re.compile(r"\[skip-pre-pr\]")
MAYBE_PR_CREATE = re.compile(r"\bpr\b.*\b(?:create|new)\b", re.S)
PR_NEW = re.compile(r"\bpr(\s+)new\b")   # `gh pr new` is gh's own alias for `gh pr create`
BASE_FLAG = re.compile(r"(?:^|\s)(?:--base[= ]|-B[= ]?)['\"]?([^\s'\";|&)]+)")
GH_WORDS = re.compile(r"\bgh\b.*\bpr\s+create\b", re.S)
# Text that cannot hold a flag of ours: a heredoc body and any quoted string with a space
# in it (a title or body). `--base "main"` has no space, so it is still read.
PROSE = re.compile(r"<<-?\s*(['\"]?)(\w+)\1.*?^\s*\2\s*$|\"[^\"]*\s[^\"]*\"|'[^']*\s[^']*'",
                   re.S | re.M)
GH_PR_CREATE = "gh pr create"


def _out(decision, reason, message):
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                   "permissionDecision": decision,
                                   "permissionDecisionReason": reason},
            "systemMessage": message}


def _note(message):
    return {"systemMessage": message,
            "hookSpecificOutput": {"hookEventName": "PreToolUse",
                                   "additionalContext": message}}


def _targets(cmd, cwd, rv):
    state = rv.State(cwd, cmd)
    try:
        actions = rv.parse_command(cmd, state)
    except ValueError:
        # Input the parser cannot follow (an apostrophe inside a heredoc body is enough).
        # A shell may run it anyway, so gate on the plain words, in the folder we are in.
        root = rv.repo_root(cwd, []) if GH_WORDS.search(cmd) else None
        return [root] if root else []
    roots, seen = [], set()
    for a in actions:
        unresolved = a.label == "completion-shaped command" or \
            a.label.endswith("(program name not resolvable)")
        if a.label != GH_PR_CREATE and not (unresolved and GH_WORDS.search(cmd)):
            continue
        wd, git_args = rv._where(a)
        root = rv.repo_root(wd, git_args)
        if root and root not in seen:
            seen.add(root)
            roots.append(root)
    return roots


def decide(cmd, cwd):
    if os.environ.get("HUNDREDX_PRE_PR", "").lower() == "off":
        return {}
    import require_verification as rv
    import pre_pr
    cmd = PR_NEW.sub(r"pr\1create", cmd)
    base = BASE_FLAG.search(PROSE.sub(" ", cmd))
    base = base.group(1) if base else None
    skip = bool(SKIP_TOKEN.search(cmd))
    messages = []
    for root in _targets(cmd, cwd, rv):
        res = pre_pr.evaluate(root, base)
        if res["state"] == "config-error":
            messages.append("Pre-PR gate is NOT running because its settings file is "
                            "invalid, so this PR was not checked: " + res["message"])
        elif res["state"] == "no-base":
            messages.append("Pre-PR gate: " + res["message"] + ".")
        elif res["state"] == "needs-work":
            head, steps = pre_pr.instructions(res)
            if skip:
                return _out("ask", f"`gh pr create` carries [skip-pre-pr]: it asks to "
                            f"open a PR WITHOUT the pre-PR work. {head}\nApprove only if "
                            f"you intend that; deny to make the agent do it first.",
                            "Pre-PR gate: a human must approve this bypass.")
            rec_m = re.search(r"`(100x pre_pr record[^`]*)`", steps)
            rec = f" Run: {rec_m.group(1)}" if rec_m else ""
            return _out("deny", f"`gh pr create` blocked: {head}\n\nDo this, then retry "
                        f"the same command:\n{steps}\n\nTo skip once on purpose, add "
                        f"[skip-pre-pr] to the command (a human is asked to approve).",
                        f"Pre-PR gate: blocked — {head}{rec}")
    return _note("\n".join(messages)) if messages else {}


def main():
    try:
        payload = json.load(sys.stdin)
    except ValueError:
        return {}
    if not isinstance(payload, dict) or payload.get("tool_name") != "Bash":
        return {}
    cmd = (payload.get("tool_input") or {}).get("command") or ""
    if not MAYBE_PR_CREATE.search(cmd):
        return {}
    cwd = payload.get("cwd")
    if not (isinstance(cwd, str) and os.path.isdir(cwd)):
        cwd = os.getcwd()
    return decide(cmd, cwd)


if __name__ == "__main__":
    try:
        print(json.dumps(main()))
    except Exception as e:  # fail-open: an internal error must not stop a PR; it is reported
        print(json.dumps({"systemMessage": f"pre-PR hook error (failing open): {e}"}))
    sys.exit(0)
