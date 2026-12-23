#!/usr/bin/env python3
"""PreToolUse (MCP publish_version, publish_files, edit_version): artifact_check as context.

Adds what scripts/artifact_check.py finds to the conversation and nothing else: no
permission decision, so the tool call goes through the normal permission flow. An
edit_version call carries only replacement text, so only leftover template text is
looked for there. Read-only and fails open: any error yields `{}` and exit 0.
"""
import json, os, pathlib, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "scripts"))

MAX_FINDINGS = 8
MAX_FILES = 10
HTML_SUFFIXES = (".html", ".htm")


def findings(tool, tool_input, cwd):
    import artifact_check as ac
    notes, out = [], []
    # a republish (slug) keeps the live title, so the page need not carry one
    titled = bool(tool_input.get("title") or tool_input.get("slug"))
    terms = ac.glossary([cwd], notes)
    if tool == "publish_version":
        content = tool_input.get("content")
        if isinstance(content, str) and len(content) <= ac.MAX_BYTES:
            out = [("page", c, m) for c, m in
                   ac.check(content, terms, has_title=titled)]
    elif tool == "publish_files":
        pages = []
        for f in tool_input.get("files") or []:
            p = f.get("path") if isinstance(f, dict) else None
            if isinstance(p, str) and p.lower().endswith(HTML_SUFFIXES):
                pages.append(pathlib.Path(cwd) / p)
        for path in pages[:MAX_FILES]:
            if path.is_file() and path.stat().st_size <= ac.MAX_BYTES:
                out += [(path.name, c, m) for c, m in
                        ac.check(ac.read_page(path), terms,
                                 has_title=titled)]
    elif tool == "edit_version":
        for edit in tool_input.get("edits") or []:
            new = edit.get("new_text") if isinstance(edit, dict) else None
            if isinstance(new, str):
                out += [("edit", "template-text", f"unedited template text: \"{ac.excerpt(t)}\"")
                        for t in ac.template_text(ac.parse(new))]
    return out


def main(raw):
    payload = json.loads(raw)
    name = payload.get("tool_name") or ""
    if not name.startswith("mcp__"):
        return {}
    found = findings(name.rsplit("__", 1)[-1], payload.get("tool_input") or {},
                     payload.get("cwd") or os.getcwd())
    if not found:
        return {}
    lines = [f"{where}: [{cid}] {msg}" for where, cid, msg in found[:MAX_FINDINGS]]
    if len(found) > MAX_FINDINGS:
        lines.append(f"and {len(found) - MAX_FINDINGS} more")
    text = ("artifact_check warnings on the page being published (the call was not blocked; "
            "fix what is real with a follow-up edit). It cannot judge clarity.\n"
            + "\n".join(lines))
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "additionalContext": text}}


if __name__ == "__main__":
    try:
        result = main(sys.stdin.read())
    except (Exception, SystemExit):  # fail-open: an error yields no context, never a block
        result = {}
    print(json.dumps(result))
    sys.exit(0)
