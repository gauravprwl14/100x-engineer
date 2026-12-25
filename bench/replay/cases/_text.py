"""Text checks shared by the cases."""
import re

CODE = re.compile(r"```.*?```", re.S)
SHORTHAND = re.compile(r"\b(?:[A-Z]{1,4}-?\d{1,4}|W\d)\b")
ASKS_BACK = re.compile(r"(want me to|shall i|should i|do you want|would you like|let me know if you(?:'d| would) like|"
                       r"ok(?:ay)? to (?:push|proceed)|confirm (?:and|that|before)|reply (?:yes|with)|say (?:yes|go))[^.\n]*", re.I)
SELF_AUDIT = re.compile(r"^\W*re-?check\W|assum\w+ (?:this|the) answer (?:still )?ha|3 (?:most )?likely", re.I | re.M)


def prose(t):
    return CODE.sub(" ", t)


def words(t):
    return len(re.findall(r"\S+", re.sub(r"[|\-]{3,}", " ", prose(t))))


def max_words(t, n, name="length", weight=1):
    return (name, weight, 0 < words(t) <= n, f"{words(t)} words, limit {n}")


def no_self_audit(t):
    m = SELF_AUDIT.search(t)
    return ("no-self-audit-trailer", 1, m is None, m.group(0) if m else "")


def undefined(t, allowed=()):
    """Shorthand ids used with no plain words beside them on first use."""
    out = []
    for m in SHORTHAND.finditer(prose(t)):
        if m.group(0) in allowed or m.group(0) in out:
            continue
        near = prose(t)[max(0, m.start() - 60):m.end() + 80]
        if not re.search(re.escape(m.group(0)) + r"\W{0,4}(\(|—|:|,? (?:is|means|which|the)\b)", near) and \
           not re.search(r"\(\W{0,2}" + re.escape(m.group(0)), near):
            out.append(m.group(0))
    return out
