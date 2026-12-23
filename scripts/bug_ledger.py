#!/usr/bin/env python3
"""Advisory lint for a bug diagnosis ledger, and a check of an outgoing message against it.

A cause named before it is reproduced, traced layer by layer and cross-checked is a guess
that reads like a finding. The ledger is six lines the writer fills while diagnosing;
`lint` reports the ones still empty, and `gate` reports a message that states a cause
("likely a setup issue", "not our bug") while a line is empty, unless the claim's own
paragraph states a gap ("not reproduced", "cannot see", "unknown").
SOURCE: original (skills/bug-fix/references/diagnosis.md, issue #43)

    bug_ledger.py new > ledger.md
    bug_ledger.py lint ledger.md
    bug_ledger.py gate --ledger ledger.md reply.md
    echo "This is likely a setup issue." | bug_ledger.py gate --strict --ledger ledger.md -

Checks:
  missing-line / empty-line  a ledger line that is absent, blank, still carries the template's
                             own text, or says only tbd, todo, n/a, unknown or none
  bare-not-attempted         `Reproduced:` is neither yes, no, nor "not attempted because <reason>"
  high-unreproduced          `Confidence: high` while `Reproduced:` is not yes
  untested-cause-claim       (gate) a paragraph states a cause while a ledger line is empty

A value may sit on the next indented line, and a label may be wrapped in `*`, `_` or backticks.
It checks that each line is filled, never that what it says is true. The cause and gap words are
English and a heuristic: a paraphrase, or a message in another language, passes. A gap sentence
in the same paragraph clears that paragraph's claims even when it is about something else.
A separate tool, not a `prose_check.py` option, because it reads a second input (the ledger) and
keeps its own short word list; nothing stores a filled ledger, paste it into the issue or thread.
Fenced code and quoted lines in a message are skipped. Prints `<file>:<line>: [<check>] <message>`
(at most 20 per input) and a count line. Exit 0, or 1 with --strict when anything was found; 2
when an input cannot be read, is over the size limit, or `gate` is given stdin for both inputs.
Python stdlib only.
"""
import argparse
import re
import sys

from _md import _Fences

MAX_BYTES = 1_000_000
MAX_PRINT = 20
LABELS = ("Symptom", "Reproduced", "Layers", "Second signal", "Disproof tried", "Confidence")
TEMPLATE = """Symptom:        <who / where / exact words / the repro path from the ticket>
Reproduced:     <yes | no | not attempted because <reason>>
Layers:         <each layer from the client rule in to the client rule out: traced or not, and what it can do to the result>
Second signal:  <a signal other than the status code: what, window, result, and what it cannot show>
Disproof tried: <can our own side produce this symptom alone? what the test or check showed>
Confidence:     <high | medium | low>. Blind spots: <what the evidence cannot show>
"""
# Text that only the unfilled template contains: the angle-bracket holes and its choice lists.
HOLES = tuple(dict.fromkeys(re.findall(r"<[^<>]*>", TEMPLATE))) + ("yes|no", "high|medium|low")

WRAP = r"[*`_]*"
LINE_RX = re.compile(r"^\s*(?:[-*]\s+)?" + WRAP + "(" + "|".join(LABELS) + ")" + WRAP
                     + r"\s*[:：]\s*" + WRAP + r"\s*(.*)$", re.I)
PLACEHOLDER_RX = re.compile(r"^(?:<.*>|tbd|todo|n/?a|unknown|none|nothing|\?+|-+)\.?$", re.I)
REPRODUCED_RX = re.compile(r"^(?:yes|no)\b|^not attempted because\s+(?!(?:tbd|todo|n/?a)\b)\S", re.I)
# A stated cause: a hedge followed by a cause word, a cause phrase, or a verdict that it is not
# our code. "likely to be fast" and "root cause analysis" are not one; "likely a setup issue" is.
# "is due to the cache" is a cause; "is due to ship Friday" is a schedule. "not a bug report" is a
# kind of ticket, not a verdict.
DET = r"(?:the|an?|our|your|their|its|this|that|these|those|some|\w+ing)\b"
NOT_A_REPORT = r"(?!\s+(?:report|ticket|tracker|template|label)\b)"
CAUSE_NOUN = r"(?:issue|problem|bug|cause|fault|setup|settings?|config(?:uration)?)"
CLAIM_RX = re.compile(
    r"\b(?:most\s+)?(?:likely|probably)\s+(?:due\s+to|caused\s+by|because|upstream|setup|config(?:uration)?)\b"
    rf"|\b(?:most\s+)?(?:likely|probably)\s+(?:an?|the)\s+(?:\w+\s+){{0,2}}{CAUSE_NOUN}\b"
    r"|\b(?:root|probable|likely|real)\s+cause\s+(?:is|was|seems|appears)\b"
    r"|\bis\s+the\s+(?:root|probable|likely|real)\s+cause\b"
    r"|\bthe\s+cause\s+is\b|\bcaused\s+by\b|\bthe\s+culprit\b"
    rf"|\b(?:is|was|are|were)\s+due\s+to\s+{DET}|(?:^|[.!?]\s+)due\s+to\s+{DET}"
    rf"|\bnot\s+(?:an?\s+|our\s+)(?:(?-i:[A-Z]\w*)\s+)?(?:bug|issue|problem|fault)\b{NOT_A_REPORT}"
    rf"|\b(?:isn['’]t|is\s+not)\s+an?\s+(?:bug|issue|problem)\b{NOT_A_REPORT}"
    r"|\bupstream\s+(?:bug|issue|problem)\b|\bsetup\s+(?:issue|problem)\b"
    r"|\b(?:is|was|it['’]s)\s+(?:the\s+)?expected\s+behaviou?r\b"
    r"|\b(?:working|works)\s+as\s+(?:designed|intended)\b", re.I)
GAP_RX = re.compile(
    r"\bnot\s+(?:yet\s+)?(?:reproduced|tested|verified|confirmed|known|understood)\b"
    r"|\b(?:cannot|can['’]t|could\s+not|couldn['’]t|unable\s+to)\s+(?:reproduce|see|check|confirm|verify)\b"
    r"|\bnot\s+ruled\s+out\b|\bunverified\b|\buntested\b|\bunknown\b|\bunclear\b", re.I)


def parse(text):
    """{label: (line number, value)} for the first line of each label. An empty value takes the
    next line when that line is indented and is not itself a label line."""
    by_lower = {label.lower(): label for label in LABELS}
    lines = text.splitlines()
    found = {}
    for index, line in enumerate(lines):
        match = LINE_RX.match(line)
        if not match:
            continue
        value = match.group(2).strip()
        if not value and index + 1 < len(lines):
            nxt = lines[index + 1]
            if nxt[:1] in (" ", "\t") and nxt.strip() and not LINE_RX.match(nxt):
                value = nxt.strip()
        found.setdefault(by_lower[match.group(1).lower()], (index + 1, value))
    return found


def is_empty(value):
    squeezed = re.sub(r"\s*\|\s*", "|", value)
    return not value or bool(PLACEHOLDER_RX.match(value)) or any(hole in squeezed for hole in HOLES)


def ledger_findings(text):
    """(line, check, label, message) per problem."""
    lines = parse(text)
    findings = []
    for label in LABELS:
        if label not in lines:
            findings.append((1, "missing-line", label, f"{label}: is missing from the ledger"))
            continue
        number, value = lines[label]
        if is_empty(value):
            findings.append((number, "empty-line", label, f"{label}: is empty; fill it or say why it cannot be"))
        elif label == "Reproduced" and not REPRODUCED_RX.match(value):
            findings.append((number, "bare-not-attempted", label,
                             "Reproduced: must be yes, no, or \"not attempted because <reason>\""))
    confidence, reproduced = lines.get("Confidence"), lines.get("Reproduced")
    if (confidence and reproduced and not is_empty(confidence[1])
            and re.match(r"high\b", confidence[1], re.I) and not re.match(r"yes\b", reproduced[1], re.I)):
        findings.append((confidence[0], "high-unreproduced", "Confidence",
                         "Confidence: high needs Reproduced: yes"))
    return findings


def empty_labels(text):
    return list(dict.fromkeys(label for _, _, label, _ in ledger_findings(text)))


def message_claims(text):
    """(line, phrase) for each cause claim, outside fenced code and quotes, whose own paragraph
    (a run of lines between blank lines) does not state a gap."""
    fences, paragraphs, current = _Fences(), [], []
    for number, line in enumerate(text.splitlines(), 1):
        if fences.step(line) or line.lstrip().startswith(">"):
            continue
        if line.strip():
            current.append((number, line))
        elif current:
            paragraphs.append(current)
            current = []
    if current:
        paragraphs.append(current)
    claims = []
    for paragraph in paragraphs:
        joined = " ".join(line.strip() for _, line in paragraph)
        if GAP_RX.search(joined):
            continue
        for match in CLAIM_RX.finditer(joined):
            offset, number = match.start(), paragraph[0][0]
            for first, line in paragraph:
                if offset < len(line.strip()) + 1:
                    number = first
                    break
                offset -= len(line.strip()) + 1
            claims.append((number, " ".join(match.group(0).split())[:40]))
    return claims


def read_input(name):
    if name == "-":
        raw = sys.stdin.buffer.read(MAX_BYTES + 1)
    else:
        with open(name, "rb") as fh:
            raw = fh.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError(f"over {MAX_BYTES} bytes")
    return raw.decode("utf-8-sig", errors="replace")


def load(name):
    try:
        return read_input(name), None
    except OSError as err:
        return None, f"bug_ledger: cannot read {name}: {err.strerror}"
    except ValueError as err:
        return None, f"bug_ledger: {name}: {err}"


def report(lines):
    for line in lines[:MAX_PRINT]:
        print(line)
    if len(lines) > MAX_PRINT:
        print(f"... and {len(lines) - MAX_PRINT} more")


def finish(total, count, strict):
    print(f"bug_ledger: {total} finding(s) in {count} input(s)" + ("" if strict else ", advisory"))
    return 1 if strict and total else 0


def cmd_lint(args):
    total = 0
    for name in args.files:
        text, error = load(name)
        if error:
            print(error, file=sys.stderr)
            return 2
        found = [f"{name}:{number}: [{check}] {message}" for number, check, _, message in ledger_findings(text)]
        report(found)
        total += len(found)
    return finish(total, len(args.files), args.strict)


def cmd_gate(args):
    if args.ledger == "-" and args.message == "-":
        print("bug_ledger: stdin cannot be both the ledger and the message", file=sys.stderr)
        return 2
    ledger, error = load(args.ledger)
    if error:
        print(error, file=sys.stderr)
        return 2
    message, error = load(args.message)
    if error:
        print(error, file=sys.stderr)
        return 2
    missing, found = empty_labels(ledger), []
    if missing:
        found = [f"{args.message}:{number}: [untested-cause-claim] \"{phrase}\" states a cause while the "
                 f"ledger has empty or inconsistent lines ({', '.join(missing)}); fix them, or state the gap "
                 "(\"not reproduced; cannot see ...\")" for number, phrase in message_claims(message)]
    report(found)
    return finish(len(found), 1, args.strict)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="bug_ledger", description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("new", help="print the empty ledger")
    lint = sub.add_parser("lint", help="report empty ledger lines")
    gate = sub.add_parser("gate", help="report a cause claim in a message while the ledger is incomplete")
    for p in (lint, gate):
        p.add_argument("--strict", action="store_true", help="exit 1 when anything is found")
    lint.add_argument("files", nargs="+", help="ledger files")
    gate.add_argument("--ledger", required=True, help="the ledger file")
    gate.add_argument("message", nargs="?", default="-", help="the outgoing message, or - for stdin")
    args = parser.parse_args(argv)
    if args.cmd == "new":
        sys.stdout.write(TEMPLATE)
        return 0
    return cmd_lint(args) if args.cmd == "lint" else cmd_gate(args)


if __name__ == "__main__":
    sys.exit(main())
