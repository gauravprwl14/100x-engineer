#!/usr/bin/env python3
"""Advisory lint for an agent brief: a closed question with no premise, a review brief that steers.

A brief that says "do not relitigate X" hands the agent a decision with nothing to check it
against: if the fact under it is wrong, the agent builds on it anyway. Stating the premise
("because no caller reads it") lets the agent re-check it and raise a false one. A reviewer
brief that lists what to look for narrows the review to the writer's own blind spots, so
--review flags it; a review brief gives the goal, the diff and the decisions.
SOURCE: original

    brief_check.py brief.md
    brief_check.py --review reviewer-brief.md
    cat brief.md | brief_check.py --strict -

Checks:
  closed-without-premise  "do not relitigate", "re-ask", "do not raise" or "do not reopen"
                          in a list item or paragraph that states no premise ("premise",
                          "because", "so that", "rests on")
  steers-review           (--review) a "look for", "check for" or "watch for" list or heading

Fenced code is skipped. Prints `<file>:<line>: [<check>] <message>` and a count line.
Exit 0, or 1 with --strict when anything was found; 2 when an input cannot be read or is
over the size limit. Python stdlib only.
"""
import argparse
import re
import sys

MAX_BYTES = 1_000_000  # a brief is tens of lines; anything this large is not one
NEGATION = r"(?:do\s+not|don['’]t|never|no\s+need\s+to|not\s+to)"
# "do not raise an exception" is an instruction about code, not a closed question.
CLOSE_RX = re.compile(
    rf"\b{NEGATION}\s+(?:relitigat\w*|re-?ask\w*|re-?open\w*"
    r"|rais(?:e|ing)\b(?!\s+(?:an?\s+|the\s+)?\w*(?:exception|error)))"
    r"|\brelitigat\w*|\bre-ask\w*", re.I)
PREMISE_RX = re.compile(r"\bpremises?\b|\bbecause\b|\bso\s+that\b|\brests?\s+on\b", re.I)
STEER_RX = re.compile(r"\b(?:look|check|watch)(?:\s+out)?\s+for\b", re.I)
FENCE_RX = re.compile(r"^\s*(```|~~~)")
HEADING_RX = re.compile(r"^\s{0,3}#{1,6}\s+")
BULLET_RX = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+")

CLOSED_MESSAGE = ("closes a question without the premise it rests on; say why "
                  "(\"because ...\") so the agent can re-check it")
STEER_MESSAGE = ("tells the reviewer what to find; give the goal, the diff and the decisions "
                 "and let the reviewer look")


def split_items(text):
    """(first line number, kind, text) per heading, list item or paragraph, outside fences.
    A list item runs until the next item, heading or blank line."""
    found, current, fenced = [], None, False
    for number, line in enumerate(text.splitlines(), 1):
        if FENCE_RX.match(line):
            fenced, current = not fenced, None
            continue
        if fenced or not line.strip():
            current = None
            continue
        if HEADING_RX.match(line):
            found.append([number, "heading", line.strip()])
            current = None
        elif BULLET_RX.match(line):
            current = [number, "item", BULLET_RX.sub("", line, count=1).strip()]
            found.append(current)
        elif current is not None:
            current[2] += " " + line.strip()
        else:
            current = [number, "paragraph", line.strip()]
            found.append(current)
    return [tuple(item) for item in found]


def steers(kind, text):
    """A heading about what to look for, a list item that starts with it, or a line that
    introduces a list of it (ends with a colon)."""
    match = STEER_RX.search(text)
    if not match:
        return False
    return kind == "heading" or text.rstrip().endswith(":") or (kind == "item" and match.start() == 0)


def check_text(text, review=False):
    findings = []
    for number, kind, body in split_items(text):
        if CLOSE_RX.search(body) and not PREMISE_RX.search(body):
            findings.append({"line": number, "check": "closed-without-premise", "message": CLOSED_MESSAGE})
        if review and steers(kind, body):
            findings.append({"line": number, "check": "steers-review", "message": STEER_MESSAGE})
    return findings


def read_input(name):
    if name == "-":
        raw = sys.stdin.buffer.read(MAX_BYTES + 1)
    else:
        with open(name, "rb") as fh:
            raw = fh.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError(f"over {MAX_BYTES} bytes; a brief is tens of lines")
    return raw.decode("utf-8", errors="replace")


def main(argv=None):
    parser = argparse.ArgumentParser(prog="brief_check", description=__doc__.splitlines()[0])
    parser.add_argument("--review", action="store_true",
                        help="the brief is for a reviewer: also flag a list of what to look for")
    parser.add_argument("--strict", action="store_true", help="exit 1 when anything is found")
    parser.add_argument("files", nargs="*", default=["-"], help="briefs to check, or - for stdin")
    args = parser.parse_args(argv)
    total = 0
    for name in args.files:
        try:
            text = read_input(name)
        except OSError as err:
            print(f"brief_check: cannot read {name}: {err.strerror}", file=sys.stderr)
            return 2
        except ValueError as err:
            print(f"brief_check: {name}: {err}", file=sys.stderr)
            return 2
        for finding in check_text(text, args.review):
            print(f"{name}:{finding['line']}: [{finding['check']}] {finding['message']}")
            total += 1
    print(f"brief_check: {total} finding(s) in {len(args.files)} input(s)"
          + ("" if args.strict else ", advisory"))
    return 1 if args.strict and total else 0


if __name__ == "__main__":
    sys.exit(main())
