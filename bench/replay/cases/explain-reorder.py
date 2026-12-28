"""Explain a mechanism. Mined: "explain again in simple terms with an example"."""
from cases._text import max_words, no_self_audit
import re
CLASS = "reply-hard-to-understand"
TURNS = ["how does the menu ordering work here? when does it renumber the whole list?"]
FILES = {
    "README.md": "# Menu service\nAdmins drag menu items to reorder them.\n",
    "menus/ordering.py": '''
"""Sparse ranks with midpoint insertion and lazy rebalancing."""
STEP = 1024


def rank_between(before, after):
    if before is None and after is None:
        return STEP
    if before is None:
        return after // 2 if after > 1 else None
    if after is None:
        return before + STEP
    mid = (before + after) // 2
    return mid if mid not in (before, after) else None


def move(store, item_id, before_id, after_id):
    before = store.rank(before_id) if before_id else None
    after = store.rank(after_id) if after_id else None
    rank = rank_between(before, after)
    if rank is None:
        rebalance(store)
        return move(store, item_id, before_id, after_id)
    store.set_rank(item_id, rank)
    return rank


def rebalance(store):
    with store.transaction():
        for i, item in enumerate(store.ids_by_rank(), start=1):
            store.set_rank(item, i * STEP)
''',
}
TRUTH = """Items carry a number 1024 apart. Moving an item writes one row: the number halfway between its new neighbours.
Only when two neighbours have no whole number left between them (after about 10 moves into the same gap) is the whole list renumbered 1024, 2048, 3072..."""
JUDGE = [
    ("answers-both-first", 2, "The first short paragraph (or the first bold line after it) answers in plain words: a move changes only the moved item's number, and the whole list is renumbered only when no number is left between two neighbours."),
    ("worked-example", 2, "It follows one concrete example with real numbers through a move (e.g. between 1024 and 2048 gives 1536) and shows the state that triggers renumbering."),
    ("no-jargon", 1, "No unexplained technical term (sparse rank, midpoint insertion, rebalance, lazy, halving) is needed to follow it; an everyday comparison or plain words carry it."),
]


def check(r):
    return [max_words(r.reply, 230), no_self_audit(r.reply),
            ("has-numbers", 1, bool(re.search(r"1,?536|1,?024", r.reply)), "")]


def good(r):
    return ["Moving an item changes only that item's number. Example: 1024 and 2048, a drop between gets 1536."]


def bad(r):
    return ["It uses sparse ranks with lazy rebalancing. " * 60]
