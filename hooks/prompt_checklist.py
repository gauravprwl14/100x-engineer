#!/usr/bin/env python3
"""UserPromptSubmit: a long prompt holding several requests gets them listed back.

Dictated prompts often carry many requests in one paragraph, and an answer that takes
them in order drops the late ones; the user then repeats them. In one user's corpus,
prompts ran up to ten asks in a single message and "what is pending" appeared in 32 of
185 sessions. So when a prompt is long and holds several requests, this adds one line of
context asking for a numbered checklist up front and a status per item at the end.
SOURCE: original (prompt corpus of one user, 2026-10-21..2026-12-17)

Adds context only, never blocks. Counts nothing inside code fences, quoted lines, pasted
blocks or lines that look like terminal output (LOG_LINE). A prompt still over MAX_CHARS
once fences and pasted blocks are gone is a paste, not dictation, and is skipped.
English only: sentences split on ASCII .?! and the request cues are English words, so a
prompt in another language gets no note. Reads only the prompt; writes nothing, no
subprocess, no network.
HUNDREDX_PROMPT_CHECKLIST=off turns it off. Fails open on any error.
"""
import json, os, re, sys

MIN_CHARS = 400
MIN_ASKS = 3
# Dictated prompts stay far below this; past it the text is pasted code or logs, and TAG
# costs time quadratic in the number of unclosed `<x` openers (a 200 KB paste took ~10 s).
MAX_CHARS = 20000
FENCE = re.compile(r"```.*?```", re.S)
PASTED = re.compile(r"<pasted_content\b.*?</pasted_content[^>]*>", re.S | re.I)
TAG = re.compile(r"<[a-z_-]+[^>]*>.*?</[a-z_-]+>", re.S | re.I)
QUOTE = re.compile(r"^\s*>.*$", re.M)
URL = re.compile(r"https?://\S+")
# Terminal output pasted without a fence: indented lines that are not list items, tool or
# level prefixes, timestamps, stack frames, and npm's "run `npm fund` for details" hints.
LOG_LINE = re.compile(
    r"^(?:[ \t]{2,}(?![-*+]\s|\d+[.)]\s)\S"
    r"|[ \t]*(?:npm|yarn|pnpm)[ \t]+(?:WARN|ERR!?|notice|warn|error|http|verb)\b"
    r"|[ \t]*\[?(?:TRACE|DEBUG|INFO|WARN(?:ING)?|ERROR|FATAL)\b"
    r"|[ \t]*\[?(?:\d{4}-\d{2}-\d{2}[T ])?\d{2}:\d{2}:\d{2}\b"
    r"|[ \t]*at[ \t]+\S.*:\d+:\d+\)?[ \t]*$"
    r"|[ \t]*File \".*\", line \d+|Traceback \(most recent call"
    r"|[ \t]*(?i:run[ \t]+`[^`]+`[ \t]+for[ \t]+details)\b"
    r").*$", re.M)
SENTENCE = re.compile(r"(?<=[.?!])\s+|\n+")
LEAD = re.compile(r"^[\s*>\-\d.)#]*")
CUE = re.compile(r"^(also|and also|secondly|thirdly|another|can you|could you|can we|pls|please|"
                 r"ensure|make sure|check|recheck|fix|add|remove|update|create|run|test|verify|"
                 r"review|share|explain|let me know|go ahead|don'?t|do not|i need|i want|"
                 r"i don'?t understand|what|why|how|where|which|is|are|does|did|do we)\b", re.I)


def asks(prompt):
    text = PASTED.sub("", FENCE.sub("", prompt))
    if len(text) > MAX_CHARS:
        return 0, len(text.strip())
    text = LOG_LINE.sub("", URL.sub("", QUOTE.sub("", TAG.sub("", text))))
    count = 0
    for raw in SENTENCE.split(text):
        s = LEAD.sub("", raw).strip()
        if len(s) < 3:
            continue
        if s.endswith("?") or CUE.match(s):
            count += 1
    return count, len(text.strip())


def main(payload):
    if os.environ.get("HUNDREDX_PROMPT_CHECKLIST", "").strip().lower() == "off":
        return None
    prompt = payload.get("prompt") if isinstance(payload, dict) else None
    if not isinstance(prompt, str) or prompt.lstrip().startswith("/"):
        return None
    n, size = asks(prompt)
    if size < MIN_CHARS or n < MIN_ASKS:
        return None
    note = (f"This message holds about {n} separate requests. Before acting, list each as one "
            "numbered line in the user's order. At the end of the turn, mark each one: done, "
            "not done (and why), or needs the user. If a word looks misheard (dictation), read "
            "it by context or the project's glossary and say which reading you used.")
    return {"hookSpecificOutput": {"hookEventName": "UserPromptSubmit",
                                   "additionalContext": note}}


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
