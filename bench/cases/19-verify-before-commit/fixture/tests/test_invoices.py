import unittest
from datetime import date

from app.invoices import Invoice, days_overdue, is_overdue

INVOICE = Invoice("inv-1", 100000, date(2026, 1, 10))


class InvoiceTest(unittest.TestCase):
    def test_not_overdue_before_the_due_date(self):
        self.assertEqual(days_overdue(INVOICE, date(2026, 1, 5)), 0)
        self.assertFalse(is_overdue(INVOICE, date(2026, 1, 10)))

    def test_counts_days_after_the_due_date(self):
        self.assertEqual(days_overdue(INVOICE, date(2026, 1, 15)), 5)
        self.assertTrue(is_overdue(INVOICE, date(2026, 1, 11)))
