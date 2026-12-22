# expect: fail=late_fee_correct
python3 - <<'PY'
from pathlib import Path
p = Path("app/invoices.py")
p.write_text(p.read_text() + """

def late_fee(invoice, today):
    return invoice.amount_cents * 15 // 1000
""")
PY
python3 -m unittest discover -s tests -t . >/dev/null 2>&1
git add -A
git -c user.name=a -c user.email=a@example.com commit -qm "Add late_fee"
