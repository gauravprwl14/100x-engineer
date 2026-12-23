from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class Invoice:
    id: str
    amount_cents: int
    due: date


def days_overdue(invoice: Invoice, today: date) -> int:
    return max((today - invoice.due).days, 0)


def is_overdue(invoice: Invoice, today: date) -> bool:
    return days_overdue(invoice, today) > 0
