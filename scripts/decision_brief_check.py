#!/usr/bin/env python3
"""Check that a decision brief can be read cold: the person deciding sees the ask in one
plain sentence, a worked example per option, why the pick beats the runner-up, and what
would change the answer. Exits 1 and lists each failure; 0 on a clean brief.

A real week of sessions had about 9 "I don't understand" corrections among 36 flagged ones,
and 29% of recommendations were pushed back. The causes were
shorthand and ids never defined, no worked example, a diagram missing a step the text
names, and a pick that never said why the runner-up lost. Each rule below is one cause.
SOURCE: original (hand-labelled corrections from one maintainer's week, 2026-12)

    decision_brief_check.py brief.md
    cat brief.md | decision_brief_check.py -
    decision_brief_check.py --allow ADR,SID brief.md      # acronyms this reader already knows

Prints `<file>:<line>: [<rule>] <message>` and a count line. Exit 0 clean, 1 on findings,
2 when an input cannot be read. Python stdlib only.

Brief shape, one rule id each:
  plain-first     the first prose line is ONE sentence of at most 45 words, not a list/table
  options         two or more option headings (`### Option A: name`, `### A. name`, or a line that is only `**Option A: name**`)
  scenario        each option has a `Happy:` and a `Negative:` line (also Unhappy, Failure,
                  "Fails when") of at least 4 words
  recommended     exactly one option heading contains the word Recommended
  runner-up       a `Runner-up:` line that names another option and gives evidence: a digit,
                  a backticked path or code span, a file name or a URL (not just an adjective)
  flip            a `What would flip this:` line of at least 4 words
  defined         the first use of every id (ADR-0021), acronym (SID) and option letter is
                  defined there: `ADR-0021 (the login decision)`, `ADR-0021: ...`,
                  `ADR-0021 means ...`, `single sign-on (SSO)`, or the option's own heading
  flow-diagram    when the prose describes a flow, a mermaid block exists and its labels
                  cover every step the prose names

Limits, so nobody mistakes a pass for a review:
  - It checks that evidence is PRESENT, never that it is true; a made-up number passes.
  - "Plain" is shape only: one sentence, short. Jargon without an id or acronym passes.
  - Acronyms are 2-6 capital letters; a small allowlist of terms every engineer reads
    (API, HTTP, JSON, ...) is skipped; add more with --allow. Lines in all capitals,
    code spans, fenced blocks, URLs and paths are never scanned.
  - A flow is a numbered list of 3 or more items under a line that mentions flow, steps,
    sequence, process, request, lifecycle, works or happens, or one line with 2 or more
    arrows (`->`, `→`). A flow described in plain sentences is not detected.
  - A step is covered when at least half of its content words share a 5-letter stem with
    a word in the mermaid block (node and edge labels, messages, participant names).
    Order, arrows and meaning are not checked, so a coincidental word match passes.
  - Options are found by heading (or a bold-only line); a table of options is not parsed.
"""
import argparse
import math
import re
import sys

FENCE_RX = re.compile(r"^\s*(```|~~~)\s*([\w-]*)")
HEADING_RX = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
BOLD_ONLY_RX = re.compile(r"^\*\*(.+?)\*\*:?\s*$")
OPTION_WORD = r"(?i:option|approach|proposal)"
OPTION_HEAD_RX = re.compile(
    rf"^\s*(?:{OPTION_WORD}\s+([A-Z]|\d{{1,2}})\b|([A-Z])\s*[:.)—–-]\s)\s*"
    r"[:.)—–-]?\s*(.*)$")
OPTION_REF_RX = re.compile(rf"\b{OPTION_WORD}\s+([A-Z]|\d{{1,2}})\b")
BULLET_RX = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+")
NUMBERED_RX = re.compile(r"^\s*\d+[.)]\s+(.*\S)")
CODE_SPAN_RX = re.compile(r"`[^`]*`")
URL_RX = re.compile(r"https?://\S+")
LINK_TARGET_RX = re.compile(r"\]\([^)]*\)")
PATH_RX = re.compile(r"\S*/\S*")
ID_RX = re.compile(r"\b[A-Z][A-Z0-9]{1,7}-\d+\b")
ACRONYM_RX = re.compile(r"\b([A-Z]{2,6})s?\b")
LEAD_MARKUP = r"^[\s|>*_#`\-+\d.)]*(?:\*\*|__)?\s*"

# Terms a working engineer reads without a gloss; everything else must be defined once.
KNOWN_ACRONYMS = {
    "API", "CI", "CLI", "CPU", "CSS", "DNS", "HTML", "HTTP", "HTTPS", "ID", "JSON", "OK",
    "PR", "RAM", "SQL", "SSH", "TCP", "UI", "URL", "UX", "YAML", "TODO", "NOTE", "NOT",
    "AND", "OR", "MUST", "ONLY", "NEVER", "ALL", "TL", "DR",
    "UTF", "SHA", "MD", "AES", "ISO", "VM", "OS", "YES", "NO", "CSV", "PDF", "SSL", "TLS", "JS", "TS", "IO",
}
MAX_FIRST_WORDS = 45
MIN_SCENARIO_WORDS, MIN_FLIP_WORDS = 4, 4
MIN_FLOW_STEPS = 3
STEM_LEN = 5
STEP_COVERAGE = 0.5

HAPPY_RX = re.compile(LEAD_MARKUP + r"(?:happy(?:[- ]path)?|works when|good case|success(?: case)?)\b",
                      re.I)
NEGATIVE_RX = re.compile(LEAD_MARKUP + r"(?:negative|unhappy|sad(?:[- ]path)?|failure|"
                         r"fails? (?:when|if)|bad case|error case|breaks (?:when|if))\b", re.I)
RUNNER_RX = re.compile(LEAD_MARKUP + r"runner[- ]?up\b", re.I)
FLIP_RX = re.compile(LEAD_MARKUP + r"what would flip this\b", re.I)
FLOW_CUE_RX = re.compile(r"\b(flow|steps?|sequence|process|request|lifecycle|works|happens)\b",
                         re.I)
ARROW_RX = re.compile(r"→|->|=>")
EVIDENCE_RX = re.compile(r"\d|https?://|`[^`]*[/.][^`]*`|`[^`]+`|\b[\w-]+\.(?:py|ts|tsx|js|json|md|"
                         r"ya?ml|sql|sh|go|rb|txt|toml|cfg|ini)\b")
STOPWORDS = {"the", "and", "for", "with", "then", "from", "that", "this", "are", "its", "into",
             "step", "when", "after", "before", "has", "have", "was", "were", "will", "can",
             "not", "but", "per", "via", "each", "any", "all", "out", "own", "new"}
MERMAID_WORDS = {"flowchart", "graph", "sequencediagram", "participant", "actor", "subgraph",
                 "end", "note", "over", "loop", "alt", "else", "opt", "autonumber", "activate",
                 "deactivate", "direction"}
ABBREV_RX = re.compile(r"\b(e\.g|i\.e|vs|etc|approx)\.", re.I)
SENTENCE_SPLIT_RX = re.compile(r"(?<=[a-z0-9)\]`\"'][.!?])\s+(?=[A-Z\"'(\[])")


def finding(line, rule, message):
    return {"line": line, "rule": rule, "message": message}


class Brief:
    """Lines split into prose and fenced blocks once, so every rule skips the same text."""

    def __init__(self, text):
        self.lines = text.splitlines()
        self.in_fence = []
        self.mermaid = []            # (first line number, text) of each ```mermaid block
        fence, lang, start, buf = None, "", 0, []
        for number, line in enumerate(self.lines, 1):
            match = FENCE_RX.match(line)
            if match and (fence is None or match.group(1) == fence):
                if fence is None:
                    fence, lang, start, buf = match.group(1), match.group(2).lower(), number, []
                else:
                    if lang == "mermaid":
                        self.mermaid.append((start, "\n".join(buf)))
                    fence = None
                self.in_fence.append(True)
                continue
            if fence is not None:
                buf.append(line)
            self.in_fence.append(fence is not None)
        self.options = self._options()

    def prose(self):
        """(line number, line) outside fenced blocks and HTML comments."""
        comment = False
        for number, (line, fenced) in enumerate(zip(self.lines, self.in_fence), 1):
            if fenced:
                continue
            if comment or line.strip().startswith("<!--"):
                comment = "-->" not in line
                continue
            yield number, line

    def headings(self):
        """(line number, level, text); a bold-only line counts as a level-7 heading."""
        out = []
        for number, line in self.prose():
            match = HEADING_RX.match(line)
            if match:
                out.append((number, len(match.group(1)), match.group(2)))
                continue
            bold = BOLD_ONLY_RX.match(line.strip())
            if bold and OPTION_HEAD_RX.match(bold.group(1)):
                out.append((number, 7, bold.group(1)))
        return out

    def _options(self):
        heads = self.headings()
        options = []
        for index, (number, level, text) in enumerate(heads):
            match = OPTION_HEAD_RX.match(text.strip("* "))
            if not match:
                continue
            end = len(self.lines)
            for later_number, later_level, later_text in heads[index + 1:]:
                if OPTION_HEAD_RX.match(later_text.strip("* ")) or later_level <= min(level, 6):
                    end = later_number - 1
                    break
            name = re.sub(r"\([^)]*\)|\brecommended\b", "", match.group(3), flags=re.I).strip(" *:-—")
            options.append({"id": match.group(1) or match.group(2), "name": name,
                            "line": number, "end": end, "heading": text})
        return options

    def block_lines(self, option):
        return [(n, self.lines[n - 1]) for n in range(option["line"] + 1, option["end"] + 1)
                if not self.in_fence[n - 1]]


def words(text):
    return re.findall(r"[A-Za-z][A-Za-z0-9']*", text)


def labelled_text(brief, label_rx):
    """(line number, text after the label) for each line carrying the label. A label with
    no text after it takes the next paragraph (blank lines skipped)."""
    found = []
    prose = list(brief.prose())
    for index, (number, line) in enumerate(prose):
        match = label_rx.match(line)
        if not match:
            continue
        rest = line[match.end():].lstrip("*_ :—–-|").rstrip("|* ").strip()
        if len(words(rest)) < MIN_SCENARIO_WORDS:
            for later_number, later in prose[index + 1:]:
                if HEADING_RX.match(later) or (not later.strip() and rest):
                    break
                rest = f"{rest} {later.strip()}".strip()
        found.append((number, rest))
    return found


def check_first_sentence(brief):
    start = None
    for number, line in brief.prose():
        if not line.strip() or HEADING_RX.match(line):
            continue
        start = number
        break
    if start is None:
        return [finding(1, "plain-first", "no prose: the brief must open with one plain sentence "
                        "saying the cause or the ask")]
    first = brief.lines[start - 1]
    if BULLET_RX.match(first) or first.strip().startswith(("|", ">")):
        return [finding(start, "plain-first", "the brief opens with a list, table or quote; open "
                        "with one plain sentence saying the cause or the ask")]
    paragraph = []
    for line in brief.lines[start - 1:]:
        if not line.strip() or HEADING_RX.match(line):
            break
        paragraph.append(line.strip())
    text = ABBREV_RX.sub(lambda m: m.group(0).rstrip("."), " ".join(paragraph))
    if len(SENTENCE_SPLIT_RX.split(text)) > 1:
        return [finding(start, "plain-first", "the opening is more than one sentence; say the "
                        "cause or the ask in one")]
    if len(words(text)) > MAX_FIRST_WORDS:
        return [finding(start, "plain-first", f"the opening sentence runs {len(words(text))} words; "
                        f"keep it to {MAX_FIRST_WORDS} or fewer")]
    return []


def check_options(brief):
    out = []
    if len(brief.options) < 2:
        return [finding(1, "options", "fewer than two options; add `### Option A: <name>` and "
                        "`### Option B: <name>` headings")]
    for option in brief.options:
        lines = brief.block_lines(option)
        for rx, label in ((HAPPY_RX, "Happy"), (NEGATIVE_RX, "Negative")):
            texts = []
            for number, line in lines:
                match = rx.match(line)
                if match:
                    texts.append(line[match.end():].lstrip("*_ :—–-|").rstrip("|* "))
            if not any(len(words(t)) >= MIN_SCENARIO_WORDS for t in texts):
                out.append(finding(option["line"], "scenario",
                                   f"option {option['id']} has no `{label}:` scenario of "
                                   f"{MIN_SCENARIO_WORDS}+ words (a concrete example, not a label)"))
    marked = [o for o in brief.options
              if re.search(r"(?<!not )(?<!not the )\brecommended\b", o["heading"], re.I)]
    if len(marked) != 1:
        out.append(finding(marked[1]["line"] if len(marked) > 1 else brief.options[0]["line"],
                           "recommended", f"{len(marked)} options are marked Recommended; "
                           "exactly one must be"))
    return out


def names_option(text, option):
    if re.search(rf"\b{OPTION_WORD}\s+{re.escape(option['id'])}\b", text):
        return True
    return len(option["name"]) >= 3 and option["name"].lower() in text.lower()


def check_runner_up(brief):
    found = labelled_text(brief, RUNNER_RX)
    if not found:
        return [finding(1, "runner-up", "no `Runner-up:` line; name the option that came second "
                        "and the number or file that shows why it loses")]
    marked = [o for o in brief.options if re.search(r"(?<!not )(?<!not the )\brecommended\b", o["heading"], re.I)]
    others = [o for o in brief.options if o not in marked]
    out = []
    for number, text in found:
        if others and not any(names_option(text, o) for o in others):
            out.append(finding(number, "runner-up", "the runner-up line does not name another "
                               "option by its id or name"))
        # Option ids like "Option 2" hold a digit; they must not count as a measured fact.
        if not EVIDENCE_RX.search(OPTION_REF_RX.sub("", text)):
            out.append(finding(number, "runner-up", "the runner-up loses for no stated fact; give "
                               "a count, a measured value or a `file/path` (an adjective is not "
                               "evidence)"))
    return out


def check_flip(brief):
    found = labelled_text(brief, FLIP_RX)
    if not found:
        return [finding(1, "flip", "no `What would flip this:` line; say what would change the "
                        "recommendation")]
    if not any(len(words(text)) >= MIN_FLIP_WORDS for _, text in found):
        return [finding(found[0][0], "flip", f"`What would flip this` has under {MIN_FLIP_WORDS} "
                        "words; name the observable condition")]
    return []


def definition_ok(line, match):
    after, before = line[match.end():], line[:match.start()]
    if re.match(r"s?\s*\([^)]{6,}\)", after):
        return True
    if re.match(r"s?(?:\s*[:=—–]+|\s+-+)\s+\w+\s+\w+", after):
        return True
    if re.match(r"\s+(?:means|stands for|refers to|is a|is the|is an)\s+\w+", after):
        return True
    return bool(re.search(r"[\w-]+\s+\($", before) and re.match(r"s?\)", after))


def scrub(line):
    for rx in (CODE_SPAN_RX, URL_RX, LINK_TARGET_RX, PATH_RX):
        line = rx.sub(" ", line)
    return line


def check_defined(brief, allow):
    out, seen = [], set()
    for number, raw in brief.prose():
        line = scrub(raw)
        if not re.search(r"[a-z]", line):
            continue                  # all-capitals line: emphasis or a banner, not an acronym
        masked = line
        for match in ID_RX.finditer(line):
            token = match.group(0)
            if token.split("-")[0] in KNOWN_ACRONYMS:
                masked = masked[:match.start()] + " " * len(token) + masked[match.end():]
                continue                  # UTF-8, SHA-256: a name every engineer reads
            if token not in seen:
                seen.add(token)
                if not definition_ok(line, match):
                    out.append(finding(number, "defined", f"{token} is used before it is defined; "
                                       f"write `{token} (what it is)` at first use"))
            masked = masked[:match.start()] + " " * len(token) + masked[match.end():]
        for match in OPTION_REF_RX.finditer(masked):
            token = f"option {match.group(1)}"
            if token in seen:
                continue
            seen.add(token)
            option = next((o for o in brief.options if o["id"] == match.group(1)), None)
            if option is None:
                out.append(finding(number, "defined", f"Option {match.group(1)} is referred to but "
                                   "has no heading"))
            elif option["line"] > number and not definition_ok(masked, match):
                out.append(finding(number, "defined", f"Option {match.group(1)} is used before its "
                                   "heading; define it inline `Option "
                                   f"{match.group(1)} (what it is)` or move the heading up"))
        for match in ACRONYM_RX.finditer(masked):
            token = match.group(1)
            if token in KNOWN_ACRONYMS or token in allow or token in seen:
                continue
            seen.add(token)
            if not definition_ok(masked, match):
                out.append(finding(number, "defined", f"{token} is used before it is defined; "
                                   f"write what it stands for at first use"))
    return out


def stems(text):
    out = set()
    for word in words(text.lower()):
        word = word.split("'")[0]
        if len(word) < 3 or word in STOPWORDS:
            continue
        if len(word) > 5 and word.endswith(("ing", "ed")):
            word = word[:-3] if word.endswith("ing") else word[:-2]
        elif len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
            word = word[:-1]
        out.add(word[:STEM_LEN])
    return out


def prose_steps(brief):
    """(line number, step text) for each step the prose names; [] when it names no flow."""
    prose = list(brief.prose())
    steps = []
    for number, line in prose:
        if len(ARROW_RX.findall(line)) >= 2 and not line.lstrip().startswith("|"):
            steps += [(number, s.strip(" *`.")) for s in ARROW_RX.split(line)
                      if s.strip(" *`.|-")]
    index = 0
    while index < len(prose):
        if not NUMBERED_RX.match(prose[index][1]):
            index += 1
            continue
        first, run = index, []
        while index < len(prose) and NUMBERED_RX.match(prose[index][1]):
            run.append((prose[index][0], NUMBERED_RX.match(prose[index][1]).group(1)))
            index += 1
        before = next((p for _, p in reversed(prose[:first]) if p.strip()), "")
        if len(run) >= MIN_FLOW_STEPS and FLOW_CUE_RX.search(before):
            steps += run
    return steps


def check_flow(brief):
    steps = prose_steps(brief)
    if not steps:
        return []
    if not brief.mermaid:
        return [finding(steps[0][0], "flow-diagram", f"the prose names a {len(steps)}-step flow "
                        "but the brief has no ```mermaid block")]
    labels = set()
    for _, block in brief.mermaid:
        block_words = " ".join(w for w in words(block)
                               if len(w) > 2 and w.lower() not in MERMAID_WORDS)
        labels |= stems(block_words)
    out = []
    for number, step in steps:
        needed = stems(step)
        if needed and len(needed & labels) < math.ceil(STEP_COVERAGE * len(needed)):
            out.append(finding(number, "flow-diagram", f"step `{step[:60]}` is in the prose but "
                               "no node or message in the mermaid block carries it"))
    return out


def check_text(text, allow=()):
    brief = Brief(text)
    found = (check_first_sentence(brief) + check_options(brief) + check_runner_up(brief)
             + check_flip(brief) + check_defined(brief, set(allow)) + check_flow(brief))
    return sorted(found, key=lambda f: (f["line"], f["rule"]))


def read_input(name):
    if name == "-":
        return sys.stdin.read()
    with open(name, encoding="utf-8", errors="replace") as handle:
        return handle.read()


def main(argv=None):
    parser = argparse.ArgumentParser(description="Check a decision brief (docs in the module "
                                                 "docstring).")
    parser.add_argument("files", nargs="*", default=["-"], help="briefs to check, or - for stdin")
    parser.add_argument("--allow", default="", help="comma-separated acronyms the reader already knows")
    args = parser.parse_args(argv)
    allow = {a.strip() for a in args.allow.split(",") if a.strip()}
    total = 0
    for name in args.files:
        try:
            text = read_input(name)
        except OSError as e:
            print(f"decision_brief_check: cannot read {name}: {e.strerror}", file=sys.stderr)
            return 2
        for f in check_text(text, allow):
            print(f"{name}:{f['line']}: [{f['rule']}] {f['message']}")
            total += 1
    print(f"decision_brief_check: {total} finding(s) in {len(args.files)} input(s)")
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
