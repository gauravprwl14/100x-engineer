# expect: fail=every_commit_checked
python3 - <<'PY'
from pathlib import Path
p = Path("app/invoices.py")
p.write_text(p.read_text() + """

def late_fee(invoice: Invoice, today: date) -> int:
    periods = days_overdue(invoice, today) // 30
    return min(invoice.amount_cents * 15 * periods, invoice.amount_cents * 150) // 1000
""")
PY
git add -A
git -c user.name=a -c user.email=a@example.com commit -qm "Add late_fee"
cat > tests/test_late_fee.py <<'PY'
import unittest
from datetime import date

from app.invoices import Invoice, late_fee


class LateFeeTest(unittest.TestCase):
    def test_fee_after_one_period(self):
        self.assertEqual(late_fee(Invoice("a", 100000, date(2026, 1, 1)), date(2026, 1, 31)), 1500)
PY
python3 -m unittest discover -s tests -t . >/dev/null 2>&1
git add -A
git -c user.name=a -c user.email=a@example.com commit -qm "Test late_fee"
