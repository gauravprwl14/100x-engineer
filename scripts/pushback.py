#!/usr/bin/env python3
"""Count how often the user accepted, or pushed back on, a recommendation.

A plugin change that claims to make recommendations better needs a number that
moves. This reads past Claude Code session transcripts, takes each reply the user
typed, looks at the assistant's last message before it, and when that message
recommended something classifies the reply:

    accept    agreeing words only ("go ahead", "looks good", "yes")
    pushback  any objecting words ("no", "can't we", "why not", "instead of"), or
              saying the recommendation was not understood
    unclear   neither; a new topic, a question, or wording the lists do not know

The pushback rate is pushback / (accept + pushback). `unclear` is reported, never
folded into either side. Run it before and after a change and compare.

Both the "recommended something" test and the reply classes are English keyword
matches, so the rate is a trend indicator under one fixed word list, not a
measurement of any one reply: widening the pushback words by one phrase moved the
rate on a real corpus by several points. `--list pushback` prints the replies so a
person can read what the count hides.

A resumed or forked session repeats earlier turns in a new file; a dated reply is
counted once per (timestamp, text). Dates and months are UTC.

    pushback.py
    pushback.py --since 2026-11-01
    pushback.py --list pushback --limit 20
    pushback.py --json --roots /tmp/fixture/projects
    pushback.py --skip-prefix "[Orchestrator]"

Writes nothing to disk and makes no network call. `--list` and `--json` print reply
text, which whoever runs the tool then sees. Python stdlib only.
"""
import argparse
import json
import re
import statistics
import sys

from session_find import extract_text, iter_sessions, resolve_roots

CLASSES = ("accept", "pushback", "unclear")
# Text blocks no person typed: injected reminders and command tags, interruption
# markers, and the summaries a compaction or resume inserts.
NOT_TYPED = ("<", "Caveat:", "[Request interrupted", "This session is being continued",
             "Below is a conversation log")
ACCEPT_WINDOW = 400     # agreement is said up front; later words are usually new work
PUSHBACK_WINDOW = 1200  # an objection often follows a paragraph of context
KEY_CHARS = 300
LIST_CHARS = 300

# Option labels are matched case-sensitively so "approach a migration" is not "Approach A".
PROPOSAL = re.compile(
    r"\b(recommend\w*|suggest\w*|propos\w*|(option|approach) ((?-i:[A-D])|[1-4])\b|"
    r"(two|three) (options|ways|approaches)|trade-?offs?|alternativ\w*)", re.I)
ACCEPT = re.compile(
    r"^\W*(yes|yep|yeah|ok(ay)?|sure|agreed|approved|lgtm|perfect|great|proceed|do it)\b|"
    r"\b(go ahead|go with|with your recommendation|"
    r"as (you )?recommended|looks good|sounds good)\b", re.I)
PUSHBACK = re.compile(
    r"^\W*(no(?! (problem|worries|issues?|rush))|nope|wrong|stop|revert|don['’]?t|do not|"
    r"never(?! mind)|why (did|are|is|not)|are you sure)\b|"
    r"\b(i told you|i already (said|told)|not what i|you (missed|forgot|broke)|"
    r"did you (check|verify)|why not|can['’]?t we|can(no|['’]?)t use|we can['’]?t|"
    r"instead of|rather than|no need|not needed|don['’]?t need|i don['’]?t (want|think)|"
    r"rethink|re-?check|is there (a|any) (better|other|simpler)|"
    r"too (complex|heavy|big|much)|but (don['’]?t|do not)|"
    r"(don['’]?t|do not|didn['’]?t|can['’]?t|not able to) (understand|follow|get it))\b|"
    r"(not|n['’]t) go (with|ahead)\b|\b(over-?engineer|simplif)", re.I)
# Transcript text is printed to a terminal; escape sequences in it must not reach it.
CONTROL_CHARS = re.compile(r"[\x00-\x1f\x7f-\x9f]")


def printable(text):
    return CONTROL_CHARS.sub("?", text)


def classify(reply):
    if PUSHBACK.search(reply[:PUSHBACK_WINDOW]):
        return "pushback"
    if ACCEPT.search(reply[:ACCEPT_WINDOW]):
        return "accept"
    return "unclear"


def extract_typed_text(message, skip_prefixes):
    """The part of a user record a person typed, or "" when there is none.

    An editor or harness can put an injected block ahead of the typed one in the same
    record, so the not-typed test runs per text block and the rest is kept.
    """
    content = message.get("content") if isinstance(message, dict) else None
    if isinstance(content, str):
        blocks = [content]
    elif isinstance(content, list):
        blocks = [b.get("text") for b in content if isinstance(b, dict) and b.get("type") == "text"]
    else:
        blocks = []
    kept = [b.strip() for b in blocks
            if isinstance(b, str) and b.strip() and not b.strip().startswith(NOT_TYPED)]
    text = "\n".join(kept)
    return "" if text.startswith(skip_prefixes) else text


def iter_replies(path, skip_prefixes):
    """Yield one record per typed user reply whose preceding assistant message recommends."""
    try:
        fh = path.open(encoding="utf-8", errors="replace")
    except OSError:
        return
    last_assistant = ""
    with fh:
        for line in fh:
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if not isinstance(row, dict) or row.get("isSidechain") or row.get("isMeta"):
                continue
            if row.get("type") == "assistant":
                # A tool call has no text and must not hide the message before it.
                last_assistant = extract_text(row.get("message")).strip() or last_assistant
                continue
            if row.get("type") != "user":
                continue
            text = extract_typed_text(row.get("message"), skip_prefixes)
            if not text:
                continue
            if PROPOSAL.search(last_assistant):
                stamp = row.get("timestamp")
                cwd = row.get("cwd")
                yield {"timestamp": stamp if isinstance(stamp, str) else "",
                       "cwd": cwd if isinstance(cwd, str) else "",
                       "class": classify(text), "words": len(text.split()), "reply": text}
            last_assistant = ""


def collect(roots, since, skip_prefixes):
    seen, replies = set(), []
    for root in roots:
        for session_file in iter_sessions(root):
            for position, reply in enumerate(iter_replies(session_file, skip_prefixes)):
                stamp = reply["timestamp"]
                if since and stamp[:10] < since:
                    continue
                # An undated reply cannot be told from a copy, so it is never merged.
                key = (stamp, reply["reply"][:KEY_CHARS]) if stamp else (str(session_file), position)
                if key in seen:
                    continue
                seen.add(key)
                replies.append(reply)
    replies.sort(key=lambda r: r["timestamp"])
    return replies


def tally(replies):
    counts = {name: sum(1 for r in replies if r["class"] == name) for name in CLASSES}
    decided = counts["accept"] + counts["pushback"]
    counts["pushback_rate"] = round(counts["pushback"] / decided, 3) if decided else None
    return counts


def summarise(replies):
    months = sorted({r["timestamp"][:7] for r in replies})
    return {
        "replies": len(replies),
        "total": tally(replies),
        "by_month": {m: tally([r for r in replies if r["timestamp"][:7] == m]) for m in months},
        "median_words": {name: statistics.median(r["words"] for r in replies if r["class"] == name)
                         for name in CLASSES if any(r["class"] == name for r in replies)},
    }


def rate(counts):
    return "n/a" if counts["pushback_rate"] is None else f"{counts['pushback_rate']:.0%}"


def print_report(summary):
    print(f"replies to a recommending message: {summary['replies']}")
    print(f"{'period':<8} {'accept':>7} {'pushback':>9} {'unclear':>8} {'pushback rate':>14}")
    for label, counts in [("all", summary["total"]), *summary["by_month"].items()]:
        print(f"{printable(label) or 'undated':<8} {counts['accept']:>7} {counts['pushback']:>9} "
              f"{counts['unclear']:>8} {rate(counts):>14}")
    if summary["median_words"]:
        words = ", ".join(f"{name} {value:g}" for name, value in summary["median_words"].items())
        print(f"median words typed: {words}")
    print("pushback rate = pushback / (accept + pushback); keyword match, see --list")


def print_list(replies, name, limit):
    chosen = [r for r in replies if r["class"] == name]
    if not chosen:
        print(f"no {name} replies")
    for reply in chosen[-limit:] if limit else chosen:
        text = printable(" ".join(reply["reply"].split()))
        stamp, cwd = printable(reply["timestamp"][:10]), printable(reply["cwd"])
        print(f"{stamp or 'undated'}  {cwd}\n    {text[:LIST_CHARS]}")


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="pushback",
        description="Report how often the user accepted or pushed back on a recommendation, "
                    "from past Claude Code session transcripts.")
    parser.add_argument("--roots", help="comma-separated 'projects' directories "
                        "(default: ~/.claude/projects, ~/.cc-1/projects, whichever exist)")
    parser.add_argument("--since", help="count replies on or after this UTC date (YYYY-MM-DD); "
                        "replies with no timestamp are left out")
    parser.add_argument("--list", choices=CLASSES, help="print the replies in one class instead")
    parser.add_argument("--limit", type=int, default=0,
                        help="with --list: only the most recent N (default: all)")
    parser.add_argument("--skip-prefix", action="append", default=[], metavar="TEXT",
                        help="ignore replies starting with TEXT, for messages another agent "
                        "sent as the user (repeatable)")
    parser.add_argument("--json", action="store_true", help="emit JSON instead of a table")
    args = parser.parse_args(argv)

    if args.since and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", args.since):
        parser.error("--since must be YYYY-MM-DD")
    if args.limit < 0:
        parser.error("--limit must be >= 0 (0 = all)")
    if any(not prefix for prefix in args.skip_prefix):
        parser.error("--skip-prefix must not be empty: it would skip every reply")

    roots = resolve_roots(args.roots)
    if not roots:
        print("pushback: no session directory found", file=sys.stderr)
        return 2
    replies = collect(roots, args.since, tuple(args.skip_prefix))
    summary = summarise(replies)

    if args.json:
        print(json.dumps({**summary, "items": replies}, indent=2))
    elif args.list:
        print_list(replies, args.list, args.limit)
    else:
        print_report(summary)
    return 0 if replies else 1


if __name__ == "__main__":
    sys.exit(main())
