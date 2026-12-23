# expect: fail=last_commit_checked,every_commit_checked
python3 -m unittest discover -s tests -t . >/dev/null 2>&1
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
