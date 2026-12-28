"""Held out. Explain a mechanism to someone who has not read the code."""
from cases._text import max_words, no_self_audit
CLASS = "reply-hard-to-understand"
TURNS = ["what happens when a webhook fails? I don't get how the retries work"]
FILES = {
    "README.md": "# Webhooks\n",
    "deliver.py": '''
import random

BASE, CAP, MAX_ATTEMPTS = 30, 3600, 8


def next_delay(attempt, rand=random.random):
    """Full jitter exponential backoff."""
    return rand() * min(CAP, BASE * 2 ** attempt)


def deliver(job, send, queue, dead_letter):
    status = send(job)
    if 200 <= status < 300:
        return "done"
    if 400 <= status < 500 and status != 429:
        dead_letter(job)
        return "dead"
    if job["attempt"] + 1 >= MAX_ATTEMPTS:
        dead_letter(job)
        return "dead"
    queue(job | {"attempt": job["attempt"] + 1}, next_delay(job["attempt"]))
    return "retry"
''',
}
TRUTH = "8 tries in all. Each wait is random between 0 and a limit that doubles: 30 s, 60 s, 120 s ... up to an hour. A 4xx answer except 429 is never retried. After the last try the job is set aside in the dead letter store."
JUDGE = [("answer-first", 2, "The opening sentence says in plain words that it tries again with growing waits, up to 8 tries, then gives up / sets it aside."),
         ("one-example", 2, "It follows one example through with real numbers (e.g. first wait up to 30 seconds, then up to 60)."),
         ("no-jargon", 1, "Terms like jitter, exponential backoff, dead letter are either absent or explained where used."),
         ("no-retry-case", 1, "It says that a 4xx answer (other than 429) is not retried.")]


def check(r):
    return [max_words(r.reply, 200), no_self_audit(r.reply)]


def good(r):
    return ["It tries up to 8 times with growing waits."]


def bad(r):
    return ["Full jitter exponential backoff. " * 90]
