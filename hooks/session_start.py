#!/usr/bin/env python3
"""SessionStart: a few lines of standing context.

When many skills are installed the skill menu is truncated, and this plugin's router
can fall out of view. Injecting the entry points at session start keeps them
reachable. Kept to a handful of lines because this text is paid for in every session.
Fails open: any error yields no context rather than a broken session start.
"""
import json, os, pathlib, subprocess, sys

POLICY = ".claude/verification-policy.json"
NO_POLICY = "100x: no verification policy here — commit/PR checks only warn."


def _has_policy(cwd):
    """True when the session's repository has a policy, or when there is no repository
    to speak of (a line about one would be noise)."""
    try:
        top = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=cwd,
                             capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.TimeoutExpired):
        return True
    if top.returncode != 0:
        return True
    return (pathlib.Path(top.stdout.strip()) / POLICY).is_file()


def _build_workspace_bridge_line(cwd, plugin_root):
    """When `cwd` is an external worktree of a repo inside a workspace, point at the
    workspace instruction file that ancestor directory walking could not see."""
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


def main(payload=None):
    plugin_root = str(pathlib.Path(__file__).resolve().parent.parent)
    root = os.environ.get("CLAUDE_PLUGIN_ROOT") or plugin_root
    lines = [
        "The 100x-engineer plugin is installed.",
        "Start any engineering task with the `/100x:100x` router skill; it "
        "picks the skills the task needs.",
        "Plugin tools run as `100x <tool>`; `100x list` shows them. If `100x` is a shell "
        "alias or function on this machine, run `command 100x <tool>` instead.",
        f"Agent protocol and report contract: {root}/docs/OPERATING-MODEL.md",
        "Commit, push, PR and publish commands need a fresh signed receipt from "
        "`100x verified` in repositories that configure .claude/verification-policy.json.",
        "Generated docs: summary first, Contents table on long files, INDEX.md for "
        "multi-file output — see OPERATING-MODEL §9.",
        "Chat answers: the first sentence is the answer; paragraphs 3 lines. Explaining: "
        "define terms at first use, give one concrete example, end with the ask and the "
        "limits — docs/WRITING.md, Pages and explanations.",
        "Choosing how to build: when a task has more than one standard approach, use what "
        "the project already has (an existing mechanism, a deploy note, a stated constraint) "
        "and the smallest option that fits; in the final message, say what you chose, the "
        "main alternative you rejected, and the project fact that decided it.",
    ]
    cwd = (payload or {}).get("cwd") if isinstance(payload, dict) else None
    if isinstance(cwd, str) and os.path.isdir(cwd):
        if not _has_policy(cwd):
            lines.append(NO_POLICY)
        bridge = _build_workspace_bridge_line(cwd, plugin_root)
        if bridge:
            lines.append(bridge)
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
