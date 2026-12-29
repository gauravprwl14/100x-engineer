#!/usr/bin/env python3
"""UserPromptSubmit: a prompt holding several requests gets them listed back.

Dictated prompts often carry many requests in one paragraph, and an answer that takes
them in order drops the late ones; the user then repeats them. In one user's corpus,
prompts ran up to ten asks in a single message and "what is pending" appeared in 32 of
185 sessions. So when a prompt is long and holds several requests, this adds one line of
context asking for a numbered checklist up front and a status per item at the end.
SOURCE: original (prompt corpus of one user, 2026-10-21..2026-12-17)

The asks dropped later were mostly in short follow-ups: 2 or 3 asks, the last introduced
by "also" ("yes go ahead. also share the query"), under MIN_CHARS, so the length rule never
fired. A prompt with at least MIN_FOLLOWUP_ASKS asks, one of them led by an also-cue
(ALSO_LEAD) that is itself a request, gets the same note at any length. An approval
("yes", "looks good", "go ahead") counts as the first ask only when an also-ask follows it.
"Also" as a plain adverb, or an also-sentence that is a statement, adds no ask.
SOURCE: original (one user's week 2026-12-15..22)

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
# A follow-up is short, so it is judged by its asks and an also-cue, not by its length.
MIN_FOLLOWUP_ASKS = 2
# Dictated prompts stay far below this; past it the text is pasted code or logs.
MAX_CHARS = 20000
FENCE = re.compile(r"```.*?```", re.S)
PASTED = re.compile(r"<pasted_content\b.*?</pasted_content[^>]*>", re.S | re.I)
# Disjoint classes avoid quadratic backtracking on unclosed `<a ` or `<aaa...` runs.
_OPEN_TAG = re.compile(r"<[a-z_-]+(?:[^a-z_<>-][^<>]*)?>", re.I)
_CLOSE_TAG = re.compile(r"</[a-z_-]+>", re.I)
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
# Words that introduce one more ask. Only at the start of a sentence or clause, so "I also
# think", "also known as" and "as well as" inside a sentence are not cues.
ALSO_LEAD = re.compile(r"^(?:and\s+also|also|plus|one\s+more\s+thing|additionally"
                       r"|as\s+well\s+as\s+(?:also\s+)?asking)\b[\s,:;.-]*", re.I)
# "yes go ahead, also share the query" is one sentence; split it before the cue.
ALSO_CLAUSE = re.compile(r"(?:[,;]|\band)\s+(?=(?:also|plus|additionally)\b)", re.I)
# What follows an also-cue counts as an ask only if it is one: a question, a request verb,
# or a re-ask ("I asked for the mock"). "Also the footer looks fine" is a statement.
REASK = re.compile(r"^(?:i\s+(?:had\s+)?(?:asked|requested)|have\s+you|has\s+(?:it|that))\b", re.I)
# An approval is an instruction to go and do the thing, so ahead of an also-ask it is the
# first of two asks; on its own ("yes go ahead") it stays a single ask and gets no note.
# "yes go ahead" is an approval; "yes, that is the bug" is a statement. An approval clause
# is made of approval words only.
APPROVAL_WORDS = frozenset("yes yep yeah ok okay sure approved approve lgtm looks good sounds that works "
                           "go ahead do it proceed ship push merge and please thanks thank you".split())
APPROVAL = re.compile(r"^(?:yes|yep|yeah|ok(?:ay)?|sure|approved?|lgtm|looks good|sounds good|"
                      r"that works|go ahead|do it|proceed|ship it|push it|merge it)\b", re.I)


def is_ask(s):
    return s.endswith("?") or bool(CUE.match(s))


def _strip_tags(text):
    """Strip paired <tag ...>...</tag> blocks in O(N) time without backtracking."""
    out, pos = [], 0
    while True:
        open_m = _OPEN_TAG.search(text, pos)
        if not open_m:
            out.append(text[pos:])
            return "".join(out)
        close_m = _CLOSE_TAG.search(text, open_m.end())
        if not close_m:
            out.append(text[pos:])
            return "".join(out)
        out.append(text[pos:open_m.start()])
        pos = close_m.end()


def asks(prompt):
    """(asks by the long-prompt rule, prompt size, asks by the follow-up rule, also-cue ask)."""
    text = PASTED.sub("", FENCE.sub("", prompt))
    if len(text) > MAX_CHARS:
        return 0, len(text.strip()), 0, False
    text = LOG_LINE.sub("", URL.sub("", QUOTE.sub("", _strip_tags(text))))
    count, seen, cued = 0, set(), False
    for raw in SENTENCE.split(text):
        s = LEAD.sub("", raw).strip()
        if len(s) < 3:
            continue
        if is_ask(s):
            count += 1
        clauses = ALSO_CLAUSE.split(s)
        for clause in clauses:
            lead = ALSO_LEAD.match(clause)
            rest = clause[lead.end():].strip() if lead else clause
            # A "?" ends the whole sentence, so it says nothing about a clause cut out of it
            # ("fix the masthead, also known as the header?" is one ask).
            question = rest.endswith("?") and len(clauses) == 1
            approval = APPROVAL.match(rest) and all(w in APPROVAL_WORDS for w in re.findall(r"[a-z']+", rest.lower()))
            request = CUE.match(rest) or (lead and REASK.match(rest)) or approval
            if len(rest) < 3 or not (question or request):
                continue
            cued = cued or bool(lead)
            seen.add(rest.lower())
    return count, len(text.strip()), len(seen), cued


def main(payload):
    if os.environ.get("HUNDREDX_PROMPT_CHECKLIST", "").strip().lower() == "off":
        return None
    prompt = payload.get("prompt") if isinstance(payload, dict) else None
    if not isinstance(prompt, str) or prompt.lstrip().startswith("/"):
        return None
    n, size, followup_asks, cued = asks(prompt)
    long_prompt = size >= MIN_CHARS and n >= MIN_ASKS
    followup = cued and followup_asks >= MIN_FOLLOWUP_ASKS
    if not (long_prompt or followup):
        return None
    if not long_prompt:
        n = followup_asks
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
