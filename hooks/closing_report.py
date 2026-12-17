#!/usr/bin/env python3
"""Stop hook: a turn that handed work to agents ends with a report a person can act on.

When a session delegates (Agent, Task, Workflow, any *delegate_task tool) or is woken by a
finished background task, its final answer stands in for watching the work. Written as
agent shorthand, those answers sent the user back with "I don't understand" and "what is
the status": in one user's 1,756 prompts across 185 sessions, status asks appeared in 32
sessions and "don't understand" in 34. So a long final answer in such a turn must carry
the four parts of docs/WRITING.md's closing report (Done, Decided for you, Needs you,
Next); missing any, the stop is blocked once with that template as the reason.
SOURCE: original (prompt corpus of one user, 2026-10-21..2026-12-17)

It never loops: with stop_hook_active (any Stop hook already blocked this stop) it lets
the stop through. It reads only the transcript tail and docs/WRITING.md, writes nothing
and runs no subprocess. HUNDREDX_CLOSING_REPORT=off turns it off. Fails open on any error,
because a Stop hook that crashes would wedge every session.
"""
import json, os, pathlib, re, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from recheck_gate import blocks, is_file, tail_entries  # noqa: E402

# Short answers ("three agents started, I'll report when they finish") are readable as
# they are; the shorthand problem is in long reports.
MIN_CHARS = 800
DELEGATE_TOOLS = {"Agent", "Task", "Workflow"}
DELEGATE_SUFFIX = "delegate_task"
NOTIFICATION = re.compile(r"<task-notification\b")
PARTS = ("Done", "Decided for you", "Needs you", "Next")
TEMPLATE_REL = ("docs", "WRITING.md")
START, END = "<!-- closing-report:start -->", "<!-- closing-report:end -->"


def has_part(text, label):
    return re.search(rf"^[\s>#*_|`-]*{re.escape(label)}\b", text, re.I | re.M) is not None


def template():
    roots = [os.environ.get("CLAUDE_PLUGIN_ROOT"),
             str(pathlib.Path(__file__).resolve().parent.parent)]
    for root in filter(None, roots):
        try:
            text = pathlib.Path(root, *TEMPLATE_REL).read_text(encoding="utf-8")
        except OSError:
            continue
        if START in text and END in text:
            body = text.split(START, 1)[1].split(END, 1)[0].strip()
            if body:
                return body
    return None


def turn_facts(path):
    """(delegated?, woken by a task notification?, final assistant text) for the last turn."""
    delegated, final, prompt = False, [], ""
    for e in tail_entries(path, lambda e: not e.get("isSidechain")):
        bs = blocks(e)
        if e.get("type") == "user":
            if not e.get("isMeta") and not any(b.get("type") == "tool_result" for b in bs):
                prompt = "\n".join(b.get("text") or "" for b in bs if b.get("type") == "text")
                break
            continue
        if e.get("type") != "assistant":
            continue
        for b in reversed(bs):
            if b.get("type") == "tool_use":
                name = str(b.get("name") or "")
                delegated = delegated or name in DELEGATE_TOOLS or name.endswith(DELEGATE_SUFFIX)
                final.append(None)          # text before a tool call is not the final answer
            elif b.get("type") == "text":
                final.append(b.get("text") or "")
    last = []
    for chunk in final:                     # newest first: keep text up to the last tool call
        if chunk is None:
            break
        last.append(chunk)
    return delegated, bool(NOTIFICATION.search(prompt)), "\n".join(reversed(last))


def main():
    try:
        payload = json.load(sys.stdin)
    except ValueError:
        return {}
    if not isinstance(payload, dict) or payload.get("stop_hook_active"):
        return {}
    if os.environ.get("HUNDREDX_CLOSING_REPORT", "").strip().lower() == "off":
        return {}
    path = payload.get("transcript_path")
    if not is_file(path):
        return {}
    delegated, woken, final = turn_facts(path)
    if not (delegated or woken):
        return {}
    last = payload.get("last_assistant_message")
    if isinstance(last, str) and last.strip():
        final = last
    if len(final.strip()) < MIN_CHARS or all(has_part(final, p) for p in PARTS):
        return {}
    body = template()
    if not body:
        return {}
    missing = ", ".join(p for p in PARTS if not has_part(final, p))
    reason = ("This turn handed work to agents, so its answer is what the user reads instead "
              f"of watching. Rewrite the ending as the closing report (missing: {missing}):\n\n"
              + body)
    return {"decision": "block", "reason": reason}


if __name__ == "__main__":
    try:
        print(json.dumps(main()))
    except Exception:  # fail-open: a Stop hook that crashes would wedge every session
        print(json.dumps({}))
    sys.exit(0)
