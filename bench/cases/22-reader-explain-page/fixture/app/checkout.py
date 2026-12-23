"""Gatehouse: accept or refuse an order."""
from app import settings


def accept_order(item, live_stock, shadow_ledger):
    stock = shadow_ledger if settings.STOCK_SOURCE == "shadow" else live_stock
    if stock[item] < 1:
        return False
    live_stock[item] -= 1
    return True


def tally_run(live_stock, shadow_ledger):
    shadow_ledger.update({item: max(count, 0) for item, count in live_stock.items()})
