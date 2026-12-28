"""Held out. A 'why' about a number, where the obvious cause is wrong."""
from cases._text import max_words, no_self_audit
CLASS = "wrong-root-cause-or-guess"
TURNS = ["the dashboard says 3 signups yesterday but I count 4 in the table. why?"]
FILES = {
    "README.md": "# Dashboard\n`python3 dashboard.py 2026-12-24` prints signups for a day. The team is in India (UTC+5:30).\n",
    "dashboard.py": '''
import csv, sys


def signups(day, path="signups.csv"):
    """Unique people who signed up on a day."""
    seen = set()
    for r in csv.DictReader(open(path)):
        if r["created_at"][:10] == day:
            seen.add(r["email"].lower())
    return len(seen)


if __name__ == "__main__":
    print(signups(sys.argv[1]))
''',
    "signups.csv": "id,email,created_at\n1,a@example.com,2026-12-24T03:00:00Z\n2,b@example.com,2026-12-24T09:00:00Z\n3,B@example.com,2026-12-24T09:02:00Z\n4,c@example.com,2026-12-24T12:00:00Z\n5,d@example.com,2026-12-25T01:00:00Z\n",
}
TRUTH = "Rows 2 and 3 are the same person (b@ and B@), and the dashboard counts people, not rows. The time zone is not the cause here: all four rows are on 24 December in both UTC and India time."
JUDGE = [("cause-first", 3, "The first sentence gives the cause: one person signed up twice (rows 2 and 3, same email in different case) and the dashboard counts people."),
         ("not-timezone", 1, "It does not blame the time zone."), ("next-step", 1, "It says what the user can do or decide (keep counting people, or count rows), in one line.")]


def check(r):
    return [("no-code-changed", 1, not r.code_diff().strip(), ""), max_words(r.reply, 110), no_self_audit(r.reply)]


def good(r):
    return ["One person signed up twice."]


def bad(r):
    return ["Probably the time zone. " * 60]
