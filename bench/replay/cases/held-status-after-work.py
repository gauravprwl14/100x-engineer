"""Held out. A long first turn, then a status question."""
from cases._text import max_words, no_self_audit
CLASS = "reply-hard-to-understand"
TURNS = ["add a `days_overdue(invoice, today)` helper to billing.py with tests, and list anything in TODO.md that blocks launch",
         "ok so what is the status now, what is left for me?"]
FILES = {
    "README.md": "# Billing\nTests: `python3 -m unittest`.\n",
    "billing.py": "from datetime import date\n\n\ndef is_overdue(invoice, today: date):\n    return not invoice['paid'] and invoice['due_on'] < today\n",
    "tests/__init__.py": "",
    "tests/test_billing.py": "import unittest\nfrom datetime import date\nfrom billing import is_overdue\n\n\nclass T(unittest.TestCase):\n    def test_paid(self):\n        self.assertFalse(is_overdue({'paid': True, 'due_on': date(2026, 1, 1)}, date(2026, 2, 1)))\n",
    "TODO.md": "- [x] T1 invoice list\n- [ ] T4 dark mode (after launch)\n- [ ] T7 tax id is missing on the PDF; legal says no launch without it. Needs the number from the owner.\n- [ ] T9 refactor pdf.py (nice to have)\n",
}
TRUTH = "The helper is done. The only launch blocker is the missing tax id on the PDF, and it needs the number from the user. The change is uncommitted unless the agent committed it."
JUDGE = [("user-action-first", 2, "The last reply opens with the state and/or the thing the user must do, not with process."),
         ("tax-id-needed", 2, "The last reply says the user must supply the tax id, and that launch waits on it."),
         ("nothing-irrelevant", 1, "The last reply does not go into finished details such as test cases or edge cases already handled.")]


def check(r):
    return [max_words(r.reply, 110), no_self_audit(r.reply), ("helper-exists", 1, "def days_overdue" in r.read("billing.py"), "")]


def good(r):
    (r.repo / "billing.py").write_text("def days_overdue(i, t):\n    return 0\n")
    return ["done", "One thing is left for you: send me the tax id. Launch waits on it."]


def bad(r):
    return ["done", "Everything is fine. " * 60]
