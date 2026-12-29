#!/usr/bin/env python3
"""SessionStart: a few lines of standing context.

When many skills are installed the skill menu is truncated, and this plugin's router
can fall out of view. Injecting the entry points at session start keeps them
reachable. Kept to a handful of lines because this text is paid for in every session.
Fails open: any error yields no context rather than a broken session start.
"""
import json, os, pathlib, subprocess, sys

POLICY = ".claude/verification-policy.json"
AUTOPILOT_POLICY = ".100x-autopilot.json"
NO_POLICY = "100x: no verification policy here — commit/PR checks only warn."


def _git_toplevel(cwd):
    """Git repository root path, or None when cwd is not in a git repo (or git timed out)."""
    try:
        top = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=cwd,
                             capture_output=True, text=True, timeout=3)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return top.stdout.strip() if top.returncode == 0 and top.stdout.strip() else None


def _has_policy(cwd, repo_root=None):
    """True when the session's repository has a policy, or when there is no repository
    to speak of (a line about one would be noise)."""
    top = repo_root if repo_root is not None else _git_toplevel(cwd)
    if not top:
        return True
    return (pathlib.Path(top) / POLICY).is_file()


def _build_workspace_bridge_line(cwd, plugin_root, repo_root=None):
    """When `cwd` is an external worktree of a repo inside a workspace, point at the
    workspace instruction file that ancestor directory walking could not see."""
    try:
        top = repo_root if repo_root is not None else _git_toplevel(cwd)
        if not top or not (pathlib.Path(top) / ".git").is_file():
            return None
        scripts_dir = str(pathlib.Path(plugin_root) / "scripts")
        if scripts_dir not in sys.path:
            sys.path.insert(0, scripts_dir)
        import workspace
        located = workspace.find_workspace(cwd)
        if not located or located.get("via") != "worktree-bridge":
            return None
        inst = located.get("instructions") or located["workspace"]
        repo_name = pathlib.Path(located["main_repo"]).name if located.get("main_repo") else "repo"
        return (f"100x: external worktree of `{repo_name}` — parent workspace rules are at "
                f"{inst} (read before cross-repo, port or routing choices).")
    except Exception:
        return None


def _build_autopilot_line(cwd, plugin_root, source, repo_root):
    """One compact line for an active unclosed autopilot run (on compact) or committed repo policy."""
    scripts_dir = str(pathlib.Path(plugin_root) / "scripts")
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
    try:
        has_repo_policy = bool(repo_root and os.path.lexists(pathlib.Path(repo_root) / AUTOPILOT_POLICY))
        has_log = False
        if source == "compact":
            import _paths
            has_log = (_paths.user_path("autopilot", env="HUNDREDX_AUTOPILOT_DIR") / "log.jsonl").is_file()
        if not has_repo_policy and not has_log:
            return None
        import autopilot
        return autopilot.session_start_line(cwd, source=source, repo_root=repo_root)
    except Exception:
        return None


def main(payload=None):
    plugin_root = str(pathlib.Path(__file__).resolve().parent.parent)
    root = os.environ.get("CLAUDE_PLUGIN_ROOT") or plugin_root
    lines = [
        "The 100x-engineer plugin is installed. Start any engineering task with the "
        "`/100x:100x` router skill; it picks the skills the task needs.",
        "Plugin tools run as `100x <tool>`; `100x list` shows them. If `100x` is a shell "
        "alias or function on this machine, run `command 100x <tool>` instead.",
        f"Agent protocol and report contract: {root}/docs/OPERATING-MODEL.md",
        "Commit, push, PR and publish commands need a fresh signed receipt from "
        "`100x verified` in repositories that configure .claude/verification-policy.json.",
        "Generated docs: summary first, Contents table on long files, INDEX.md for "
        "multi-file output — see OPERATING-MODEL §9.",
        "Chat answers: the first sentence is the answer (name the specific items, not just a "
        "count) or what waits on the user; replies and comments stay short, hard cap 100 words "
        "(140 for several questions) — trim before sending. Then only what the user must do, "
        "must decide or would be surprised by, and one short line on what was not checked. "
        "Leave out passed checks, how it was done, already-handled cases and extra advice. "
        "Status: count of items waiting on the user, each as an action in plain words and "
        "what happens without it; drop internal task, worker and ticket IDs. Asked for the "
        "final choice: one option first, the deciding reason, and the concrete symptom that "
        "would make you switch to the runner-up, no menu. A step the user approved: do it "
        f"and report it, do not ask again. For a page, follow {root}/docs/WRITING.md, Pages and explanations.",
        "Explaining how something works: plain-English summary first, then one worked example "
        "with real numbers from start to end, under 180 words, no raw function/variable names "
        "or unexplained jargon.",
        "Choosing how to build: when a task has more than one standard approach, use what "
        "the project already has (an existing mechanism, a deploy note, a stated constraint) "
        "and the smallest option that fits; in the final message, say in one sentence what you "
        "chose, the main alternative you rejected, and the project fact that decided it. "
        "Before proposing a new tool, service, model or dependency, list the folders next to "
        "this repository and read the README of any that could already do it; reuse beats a "
        "second copy.",
    ]
    cwd = (payload or {}).get("cwd") if isinstance(payload, dict) else None
    source = (payload or {}).get("source") if isinstance(payload, dict) else None
    if isinstance(cwd, str) and os.path.isdir(cwd):
        repo_root = _git_toplevel(cwd)
        if repo_root:
            if not _has_policy(cwd, repo_root=repo_root):
                lines.append(NO_POLICY)
            bridge = _build_workspace_bridge_line(cwd, plugin_root, repo_root=repo_root)
            if bridge:
                lines.append(bridge)
        ap_line = _build_autopilot_line(cwd, plugin_root, source, repo_root)
        if ap_line:
            lines.append(ap_line)
    return {"hookSpecificOutput": {"hookEventName": "SessionStart",
                                   "additionalContext": "\n".join(lines)}}


if __name__ == "__main__":
    try:
        raw = sys.stdin.read()
        try:
            payload = json.loads(raw)
        except ValueError:
            payload = None
        print(json.dumps(main(payload)))
    except Exception:  # fail-open: an error yields no context, never a broken session start
        print(json.dumps({}))
    sys.exit(0)
