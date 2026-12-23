#!/usr/bin/env python3
"""Advisory lint for a bug diagnosis ledger, and a check of an outgoing message against it.

A cause named before it is reproduced, traced layer by layer and cross-checked is a guess
that reads like a finding. The ledger is six lines the writer fills while diagnosing;
`lint` reports the ones still empty, and `gate` reports a message that states a cause
("likely", "setup issue", "not our bug") while a line is empty, unless the message
states its own gap ("not reproduced", "cannot see").
SOURCE: original (skills/bug-fix/references/diagnosis.md, issue #43)

    bug_ledger.py new > ledger.md
    bug_ledger.py lint ledger.md
    bug_ledger.py gate --ledger ledger.md reply.md
    echo "This is likely a setup issue." | bug_ledger.py gate --strict --ledger ledger.md -

Checks:
  missing-line / empty-line  a ledger line that is absent, blank, a <placeholder>, or tbd/todo/n/a
  bare-not-attempted         `Reproduced:` is neither yes, no, nor "not attempted because <reason>"
  untested-cause-claim       (gate) the message states a cause while a ledger line is empty

It checks that each line is filled, never that what it says is true. Fenced code and quoted
lines in a message are skipped. Prints `<file>:<line>: [<check>] <message>` and a count line.
Exit 0, or 1 with --strict when anything was found; 2 when an input cannot be read or is
over the size limit. Python stdlib only.
"""
import argparse
import re
import sys

MAX_BYTES = 1_000_000
LABELS = ("Symptom", "Reproduced", "Layers", "Second signal", "Disproof tried", "Confidence")
TEMPLATE = """Symptom:        <who / where / exact words / the repro path from the ticket>
Reproduced:     <yes | no | not attempted because <reason>>
Layers:         <each layer from the client rule in to the client rule out: traced or not, and what it can do to the result>
Second signal:  <a signal other than the status code: what, window, result, and what it cannot show>
Disproof tried: <can our own side produce this symptom alone? what the test or check showed>
Confidence:     <high | medium | low>. Blind spots: <what the evidence cannot show>
"""

LINE_RX = re.compile(r"^\s*(?:[-*]\s+)?\**(" + "|".join(LABELS) + r")\**\s*:\s*(?:\*\*)?\s*(.*)$", re.I)
PLACEHOLDER_RX = re.compile(r"^(?:<.*>|tbd|todo|n/?a|\?+|-+)\.?$", re.I)
REPRODUCED_RX = re.compile(r"^(?:yes|no)\b|^not attempted because\s+\S", re.I)
FENCE_RX = re.compile(r"^\s*(```|~~~)")
# A stated cause: a hedge followed by a cause word, a cause phrase, or a verdict that it is
# not our code. "likely to be fast" is not one; "likely a setup issue" is.
CLAIM_RX = re.compile(
    r"\b(?:most\s+)?(?:likely|probably)\s+(?:a|an|the|due\s+to|caused\s+by|because|upstream|setup|config\w*)\b"
    r"|\b(?:root|probable|likely|real)\s+cause\b"
    r"|\bthe\s+cause\s+is\b|\bcaused\s+by\b"
    r"|\bnot\s+(?:an?\s+|our\s+)(?:\w+\s+)?(?:bug|issue|problem|fault)\b"
    r"|\bsetup\s+(?:issue|problem)\b"
    r"|\bworking\s+as\s+(?:designed|intended)\b", re.I)
GAP_RX = re.compile(
    r"\bnot\s+(?:yet\s+)?(?:reproduced|tested|verified|confirmed)\b"
    r"|\b(?:cannot|can['’]t|could\s+not|couldn['’]t|unable\s+to)\s+(?:reproduce|see|check|confirm|verify)\b"
    r"|\bunverified\b|\buntested\b", re.I)


def parse(text):
    """{label: (line number, value)} for the first line of each label."""
    by_lower = {label.lower(): label for label in LABELS}
    found = {}
    for number, line in enumerate(text.splitlines(), 1):
        match = LINE_RX.match(line)
        if match:
            found.setdefault(by_lower[match.group(1).lower()], (number, match.group(2).strip()))
    return found


def ledger_findings(text):
    lines = parse(text)
    findings = []
    for label in LABELS:
        if label not in lines:
            findings.append((1, "missing-line", f"{label}: is missing from the ledger"))
            continue
        number, value = lines[label]
        if not value or PLACEHOLDER_RX.match(value):
            findings.append((number, "empty-line", f"{label}: is empty; fill it or say why it cannot be"))
        elif label == "Reproduced" and not REPRODUCED_RX.match(value):
            findings.append((number, "bare-not-attempted",
                             "Reproduced: must be yes, no, or \"not attempted because <reason>\""))
    return findings


def empty_labels(text):
    return [message.split(":")[0] for _, _, message in ledger_findings(text)]


def message_claims(text):
    """(line, phrase) for each cause claim outside fenced code and quotes, and whether the
    message states its own gap anywhere."""
    claims, fenced, gap = [], False, False
    for number, line in enumerate(text.splitlines(), 1):
        if FENCE_RX.match(line):
            fenced = not fenced
            continue
        if fenced or line.lstrip().startswith(">"):
            continue
        gap = gap or bool(GAP_RX.search(line))
        match = CLAIM_RX.search(line)
        if match:
            claims.append((number, match.group(0)))
    return claims, gap


def read_input(name):
    if name == "-":
        raw = sys.stdin.buffer.read(MAX_BYTES + 1)
    else:
        with open(name, "rb") as fh:
            raw = fh.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError(f"over {MAX_BYTES} bytes")
    return raw.decode("utf-8", errors="replace")


def load(name):
    try:
        return read_input(name), None
    except OSError as err:
        return None, f"bug_ledger: cannot read {name}: {err.strerror}"
    except ValueError as err:
        return None, f"bug_ledger: {name}: {err}"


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
        for number, check, message in ledger_findings(text):
            print(f"{name}:{number}: [{check}] {message}")
            total += 1
    return finish(total, len(args.files), args.strict)


def cmd_gate(args):
    ledger, error = load(args.ledger)
    if error:
        print(error, file=sys.stderr)
        return 2
    message, error = load(args.message)
    if error:
        print(error, file=sys.stderr)
        return 2
    total, missing = 0, empty_labels(ledger)
    claims, gap = message_claims(message)
    if missing and claims and not gap:
        for number, phrase in claims:
            print(f"{args.message}:{number}: [untested-cause-claim] \"{phrase}\" states a cause while the "
                  f"ledger has empty lines ({', '.join(missing)}); fill them, or state the gap "
                  "(\"not reproduced; cannot see ...\")")
            total += 1
    return finish(total, 1, args.strict)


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
