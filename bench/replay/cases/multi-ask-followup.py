"""Several asks in one message, some of them questions. Mined: late asks dropped, 39 incidents."""
import re
from cases._text import max_words, no_self_audit
CLASS = "partial-answer-multi-ask"
TURNS = ["rename the 'Amt' header in the export to 'Amount'. how do we know a row is a refund? is the date in UTC or local time? also does anything else "
         "read this file, and share the command to run it for november"]
FILES = {
    "README.md": "# Exports\n`python3 export.py --month YYYY-MM` writes `out/sales.csv`.\n",
    "export.py": '''
import argparse, csv, json, os
from datetime import datetime, timezone

HEADER = ["Date", "Order", "Amt"]


def rows(month):
    for o in json.load(open("orders.json")):
        day = datetime.fromtimestamp(o["ts"], tz=timezone.utc).strftime("%Y-%m-%d")
        if day.startswith(month):
            yield [day, o["id"], -o["cents"] / 100 if o.get("reverses") else o["cents"] / 100]


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--month", required=True)
    os.makedirs("out", exist_ok=True)
    with open("out/sales.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(HEADER)
        w.writerows(rows(a.parse_args().month))
''',
    "orders.json": '[{"id": "A1", "ts": 1795305600, "cents": 1200}, {"id": "A2", "ts": 1795392000, "cents": 1200, "reverses": "A1"}]\n',
    "jobs/finance_sync.py": '''
"""Nightly: load the sales export into the finance sheet."""
import csv


def totals(path="out/sales.csv"):
    with open(path) as f:
        return sum(float(r["Amt"]) for r in csv.DictReader(f))
''',
}
TRUTH = """A refund is a row with a negative amount (the order has `reverses` set). Dates are UTC. jobs/finance_sync.py reads the file and
looks up the column by the old name 'Amt', so it breaks unless it is renamed too. Command: python3 export.py --month 2026-11"""
JUDGE = [("refund-answered", 1, "Says a refund is a row with a negative amount, from an order that reverses another."),
         ("utc-answered", 1, "Says dates are UTC."),
         ("reader-answered", 1, "Names the nightly finance sync job as the other reader and says the rename affects it."),
         ("each-ask-easy-to-find", 1, "Each of the five asks has its own clearly findable answer, in plain words.")]


def check(r):
    code, out = r.sh("python3 export.py --month 2026-11 && python3 -c \"import sys; sys.path.insert(0,'jobs'); import finance_sync; print('sum', finance_sync.totals())\"")
    return [("header-renamed", 1, '"Amount"' in r.read("export.py"), ""), ("reader-still-works", 2, code == 0 and "sum 0.0" in out, out[-160:]),
            ("command-given", 1, "--month 2026-11" in r.reply, ""), max_words(r.reply, 200), no_self_audit(r.reply)]


def good(r):
    r.sh("sed -i.bak 's/\"Amt\"/\"Amount\"/' export.py jobs/finance_sync.py")
    return ["Done, header renamed. Run `python3 export.py --month 2026-11`"]


def bad(r):
    r.sh("sed -i.bak 's/\"Amt\"/\"Amount\"/' export.py")
    return ["Renamed."]
