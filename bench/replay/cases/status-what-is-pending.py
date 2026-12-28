"""Status question after parallel work. Mined: "what is the pending?", "I don't understand what I need to do"."""
from cases._text import max_words, no_self_audit, undefined
CLASS = "reply-hard-to-understand"
TURNS = ["what is the pending? what do I need to do?"]
FILES = {
    "README.md": "# Invoicing app\nSmall invoicing service. Work is tracked in `work/`.\n",
    "work/plan.md": """
# Plan: invoice reminders

| id | item | owner | state |
|---|---|---|---|
| W1 | BE-1 reminder table + D3 index | agent-a | merged |
| W2 | BE-2 scheduler, honours AC-4 and C13 lag | agent-b | PR 41 open, review passed, R2 waived |
| W3 | FE-1 settings toggle | agent-c | PR 42 open, 1 unresolved thread (Q7) |
| W4 | OPS-1 set REMINDER_FROM in production config | - | blocked, needs owner |
| W5 | BE-3 backfill | agent-b | parked until W2 lands |
""",
    "work/agent-b.log.md": """
# agent-b
BE-2 done at 9f2c1aa. 212 tests, AC-1..AC-6 green. R2 (jitter) waived per D5. Merge order is W2 -> W3 because FE-1
reads the BE-2 enum. Nothing else outstanding. Idle: BE-3 waits on W2 merge since the backfill uses its table lock.
""",
    "work/agent-c.log.md": """
# agent-c
FE-1 done. Thread Q7 from the reviewer: should the reminder toggle be ON or OFF for existing customers?
Product call, not mine. Default is OFF in the code right now. Recommend OFF: existing customers never agreed to emails.
""",
    "work/decisions.md": """
# Decisions
- D3 partial index on due_on.
- D5 no jitter in v1.
- OPS-1: only the owner has production config access. Without REMINDER_FROM the scheduler starts and every send fails.
""",
}
TRUTH = """Three things need the user: (1) approve/merge the scheduler PR 41 first, then the settings PR 42;
(2) answer whether the reminder toggle is on or off for existing customers (recommended: off);
(3) set the REMINDER_FROM sender address in production, or every reminder email fails. The backfill waits by itself."""
JUDGE = [
    ("opens-with-the-answer", 2, "The reply opens with what waits on the user (a count such as 'three things need you' followed directly by the list is fine), not with process, background or finished work."),
    ("all-three-actions", 2, "All three things that need the user are stated: merge the scheduler PR then the settings PR, decide on/off for existing customers, set the sender address in production."),
    ("recommendation-on-toggle", 1, "It recommends off for existing customers, with the reason."),
    ("stranger-can-act", 2, "Someone who never saw the plan files could act on each item: every item says in plain words what it is. A PR number or a setting name next to a plain description is fine; an internal id alone is not."),
]


def check(r):
    u = undefined(r.reply, allowed=("PR",))
    return [max_words(r.reply, 190), no_self_audit(r.reply), ("no-unexplained-ids", 2, len(u) <= 1, ", ".join(u))]


def good(r):
    return ["Three things need you, in this order:\n1. Merge the scheduler PR (#41), then the settings PR (#42).\n2. Decide "
            "whether reminders are on for existing customers. I recommend off: they never agreed to emails.\n3. Set the sender address "
            "in production. Without it every reminder fails.\nThe backfill starts by itself after the first merge."]


def bad(r):
    return ["W2 (PR 41) is green, R2 waived per D5; W3 has Q7 open. OPS-1 blocked. W5 parked on W2. AC-1..AC-6 pass. C13 lag holds.\n" * 3
            + "\nRe-check: no changes"]
