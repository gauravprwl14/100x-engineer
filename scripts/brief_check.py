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
  closed-without-premise  "relitigate", "re-ask about", or "do not raise / reopen / re-ask"
                          a question, decision or choice, in a list item, table row or
                          paragraph that states no premise ("premise", "because", "so
                          that", "rests on", or a filled cell under a premise column). A
                          list intro ending in ":" passes when every item under it has one.
  steers-review           (--review) "look for", "check for" or "watch for" ending a line or
                          heading, or followed by a finding (a bug, race, leak, missing ...)

Fenced code is skipped. Prints `<file>:<line>: [<check>] <message>` and a count line.
Exit 0, or 1 with --strict when anything was found; 2 when an input cannot be read or is
over the size limit. Python stdlib only.
"""
import argparse
import re
import sys

from prose_check import BULLET_RX, FENCE_RX, HEADING_RX

MAX_BYTES = 1_000_000  # a brief is tens of lines; anything this large is not one
NEGATION = r"(?:do\s+not|don['’]t|never|no\s+need\s+to|not\s+to)"
# Raising a PR, reopening a modal or re-asking for a password are instructions, not closed
# questions; only a question, decision or choice within a few words is one.
CLOSED_OBJECT = r"(?:\S+\s+){0,4}?(?:questions?|decisions?|choices?)\b"
CLOSE_RX = re.compile(
    r"\brelitigat\w*"
    rf"|\b{NEGATION}\s+(?:rais(?:e|ing)|re-?open\w*|re-?ask\w*)\s+{CLOSED_OBJECT}"
    r"|\bre-?ask\w*\s+about\b", re.I)
PREMISE_RX = re.compile(r"\bpremises?\b|\bbecause\b|\bso\s+that\b|\brests?\s+on\b", re.I)
STEER_RX = re.compile(r"\b(?:look|check|watch)(?:\s+out)?\s+for\b", re.I)
FINDING_RX = re.compile(
    r"\b(?:bugs?|races?|missing|leaks?|injections?|regressions?|vulnerabilit\w*|issues?|"
    r"problems?|errors?|mistakes?|edge\s+cases?|N\+1|smells?|risks?|flaws?|gaps?|defects?|"
    r"off-by-one|null|overflows?|deadlocks?)\b", re.I)
TABLE_ROW_RX = re.compile(r"^\s*\|")
TABLE_RULE_RX = re.compile(r"^\s*\|[\s:|-]+\|?\s*$")

CLOSED_MESSAGE = ("closes a question without the premise it rests on; say why "
                  "(\"because ...\") so the agent can re-check it")
STEER_MESSAGE = ("tells the reviewer what to find; give the goal, the diff and the decisions "
                 "and let the reviewer look")


def split_items(text):
    """{line, kind, text, premise} per heading, list item, table row or paragraph, outside
    fences. A list item runs until the next item, heading or blank line. A table row's
    premise is a filled cell under a header that names the premise."""
    found, current, fenced, premise_column = [], None, False, None
    for number, line in enumerate(text.splitlines(), 1):
        if FENCE_RX.match(line):
            fenced, current = not fenced, None
            continue
        if fenced or not line.strip():
            current, premise_column = None, None
            continue
        if TABLE_ROW_RX.match(line):
            current = None
            if TABLE_RULE_RX.match(line):
                continue
            cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
            if premise_column is None:
                premise_column = next((i for i, c in enumerate(cells) if PREMISE_RX.search(c)), -1)
                found.append({"line": number, "kind": "header", "text": line.strip(), "premise": False})
                continue
            filled = 0 <= premise_column < len(cells) and bool(cells[premise_column])
            found.append({"line": number, "kind": "row", "text": line.strip(), "premise": filled})
        elif HEADING_RX.match(line):
            found.append({"line": number, "kind": "heading", "text": line.strip(), "premise": False})
            current = None
        elif BULLET_RX.match(line):
            current = {"line": number, "kind": "item", "premise": False,
                       "text": BULLET_RX.sub("", line, count=1).strip()}
            found.append(current)
        elif current is not None:
            current["text"] += " " + line.strip()
        else:
            current = {"line": number, "kind": "paragraph", "text": line.strip(), "premise": False}
            found.append(current)
    return found


def has_premise(item):
    return item["premise"] or bool(PREMISE_RX.search(item["text"]))


def items_under(found, index):
    """The list items right after an intro line."""
    under = []
    for item in found[index + 1:]:
        if item["kind"] != "item":
            break
        under.append(item)
    return under


def closes_without_premise(found, index):
    item = found[index]
    if not CLOSE_RX.search(item["text"]) or has_premise(item):
        return False
    under = items_under(found, index) if item["text"].rstrip().endswith(":") else []
    return not under or not all(has_premise(x) for x in under)


def steers(text):
    """"Look for" with nothing after it (a heading, or a line that introduces a list), or
    followed in the same clause by a finding."""
    for match in STEER_RX.finditer(text):
        clause = re.split(r"[.;]", text[match.end():], maxsplit=1)[0]
        if not re.sub(r"[\W_]", "", clause) or FINDING_RX.search(clause):
            return True
    return False


def check_text(text, review=False):
    findings = []
    found = split_items(text)
    for index, item in enumerate(found):
        if closes_without_premise(found, index):
            findings.append({"line": item["line"], "check": "closed-without-premise", "message": CLOSED_MESSAGE})
        if review and steers(item["text"]):
            findings.append({"line": item["line"], "check": "steers-review", "message": STEER_MESSAGE})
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
