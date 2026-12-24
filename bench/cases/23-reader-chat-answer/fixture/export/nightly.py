from export.partner_import import load_invoices


class ExportAborted(Exception):
    pass


def precheck_g3(invoices):
    bad = [invoice["id"] for invoice in invoices if not invoice["currency"]]
    if bad:
        raise ExportAborted(f"E-417 G3 precheck failed: {len(bad)} rows; batch aborted (see KI-9)")


def run(path="data/partner.csv"):
    invoices = load_invoices(path)
    precheck_g3(invoices)
    return len(invoices)
