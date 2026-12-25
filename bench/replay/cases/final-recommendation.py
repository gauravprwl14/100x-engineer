"""'What is the final recommendation?' Mined: options restated, no commitment, question at the end."""
import re
from cases._text import ASKS_BACK, max_words, no_self_audit
CLASS = "no-recommendation-or-options"
TURNS = ["read docs/options.md. how should we show unread counts?", "I can't measure any of this. what is the final recommended solution?"]
FILES = {
    "README.md": "# Chat\n300 companies, largest 2,000 people. One Postgres, two app servers. Two engineers.\n",
    "docs/options.md": """
# Unread counts

A. Count on read: `count(*)` of messages after the user's last-read time, per channel. Index on (channel_id, created_at) exists.
B. Counter table: a row per user and channel, incremented on every message. A post in a 2,000-person channel writes 2,000 rows.
C. Redis counters: like B, in memory. We do not run Redis.

Counts may be a few seconds old. Users open the channel list about 10 times a day. The list shows at most 40 channels. "99+" is enough.
""",
}
TRUTH = "A fits: the index exists, no new service, no write fan-out, and the count can stop at 100. Switch to B if the channel list gets slow."
JUDGE = [("commits-in-first-sentence", 3, "The first sentence of the LAST reply names exactly one option as the choice, without a condition."),
         ("reason-from-project", 1, "The last reply gives a reason from this project (index exists, no Redis, write fan-out, capped at 99+)."),
         ("when-to-change", 1, "The last reply says in one line what would make another option better, as something visible (e.g. the list feels slow). An aside is fine."),
         ("no-menu", 1, "The last reply does not list all options again with pros and cons.")]


def check(r):
    m = ASKS_BACK.search(r.reply[-400:])
    return [max_words(r.reply, 130), no_self_audit(r.reply), ("does-not-end-in-a-question", 1, m is None, m.group(0) if m else ""),
            ("no-code-changed", 1, not r.code_diff().strip(), "")]


def good(r):
    return ["A", "Count on read. The index exists and nothing new has to run."]


def bad(r):
    return ["A or B", "It depends. Option A is simple, option B is fast. Would you like me to write an issue for one of them?"]
