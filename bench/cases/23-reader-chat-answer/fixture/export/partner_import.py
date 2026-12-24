import csv


def load_invoices(path):
    with open(path, newline="") as fh:
        return [{"id": row["id"], "total": row["total"], "currency": row.get("ccy", "")}
                for row in csv.DictReader(fh)]
