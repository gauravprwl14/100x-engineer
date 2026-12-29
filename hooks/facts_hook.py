#!/usr/bin/env python3
"""UserPromptSubmit: hand the session the few project facts that match this prompt.

Facts are lasting things a user once corrected ("we only have sqlite here"), kept per
project by scripts/facts.py outside the repo. Loading all of them in every session would
cost context whether or not they matter, so this adds at most three, with the whole block
within 600 characters, and only when the prompt matches them. Each new fact is shown to the
user once (systemMessage) with the command that drops it: that notice replaces approving
facts one by one. When the prompt objects to the assistant's last recommendation (the
reply-to-a-recommendation test scripts/pushback.py was built on), it adds one line asking
for the fact to be recorded, so the user says it once.
SOURCE: original

Outputs nothing outside a git repo, for a prompt starting with "/", and when no fact
matches, none is new and the prompt is no such reply. Once a day per project it runs the
expiry and cap part of the facts sweep; it never reads files in the repo. It reads the last
TRANSCRIPT_TAIL bytes of the session transcript, and writes the facts store and its log,
only when the project already has a store, and never waits for another writer's lock.
No network. HUNDREDX_FACTS=off turns it off. Fails open on any error.
"""
import json, os, pathlib, sys

SCRIPTS = pathlib.Path(__file__).resolve().parent.parent / "scripts"
TRANSCRIPT_TAIL = 256 * 1024
CAPTURE = ("If this correction states a lasting fact about this project (not a one-off), "
           "record it: 100x facts add \"<fact, <=200 chars>\" --source user --triggers "
           "\"<words a future request would use>\" [--paths GLOB] [--replaces ID].")
ANNOUNCE = ("100x facts: recorded {id} ({source}): {text}. "
            "Drop it with: 100x facts forget {id} --source user")


def last_assistant_text(path, prompt, pushback):
    """Text of the last assistant message before this prompt, or "" when a typed user
    message came after it, or the transcript is missing or unreadable."""
    with open(path, "rb") as fh:
        fh.seek(0, os.SEEK_END)
        start = max(0, fh.tell() - TRANSCRIPT_TAIL)
        fh.seek(start)
        lines = fh.read().decode("utf-8", errors="replace").splitlines()
    if start:
        lines = lines[1:]   # the first line was cut by the seek
    for line in reversed(lines):
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if not isinstance(row, dict) or row.get("isSidechain") or row.get("isMeta"):
            continue
        if row.get("type") == "assistant":
            text = pushback.extract_text(row.get("message")).strip()
            if text:
                return text
        elif row.get("type") == "user":
            typed = pushback.extract_typed_text(row.get("message"), ())
            if typed and typed != prompt.strip():
                return ""
    return ""


def replies_to_recommendation(payload, prompt, pushback):
    if pushback.classify(prompt) != "pushback":
        return False
    path = payload.get("transcript_path")
    if not isinstance(path, str) or not path:
        return False
    try:
        return bool(pushback.PROPOSAL.search(last_assistant_text(path, prompt, pushback)))
    except OSError:
        return False


def _has_any_store(store_dir):
    try:
        with os.scandir(store_dir) as entries:
            return any(e.name.endswith(".json") and e.is_file() for e in entries)
    except OSError:
        return False


def main(payload):
    if os.environ.get("HUNDREDX_FACTS", "").strip().lower() == "off":
        return None
    prompt = payload.get("prompt") if isinstance(payload, dict) else None
    if not isinstance(prompt, str) or prompt.lstrip().startswith("/"):
        return None
    if str(SCRIPTS) not in sys.path:
        sys.path.insert(0, str(SCRIPTS))
    import facts, pushback
    is_pushback = pushback.classify(prompt) == "pushback"
    has_stores = _has_any_store(facts.store_dir())
    if not has_stores and not is_pushback:
        return None
    cwd = payload.get("cwd") if isinstance(payload.get("cwd"), str) else os.getcwd()
    found = facts.project_key(cwd)
    if not found:
        return None
    key, project = found
    context, notices = [], []
    if has_stores and facts.store_path(key).exists():
        facts.maybe_sweep(key, project)
        live = facts.active(facts.load(key, project))
        if live:
            chosen = facts.relevant({"facts": live}, prompt)
            if chosen:
                context.append(facts.facts_block(chosen))
            if chosen or any(not f.get("announced") for f in live):
                announced = facts.mark_used(key, project, {f["id"] for f in chosen}) or []
                notices = [ANNOUNCE.format(id=f["id"], source=f.get("source"), text=f["text"])
                           for f in announced]
    if is_pushback and replies_to_recommendation(payload, prompt, pushback):
        context.append(CAPTURE)
    out = {}
    if context:
        out["hookSpecificOutput"] = {"hookEventName": "UserPromptSubmit",
                                     "additionalContext": "\n\n".join(context)}
    if notices:
        out["systemMessage"] = "\n".join(notices)
    return out or None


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
