"""A simple feature that grew tokens, locks and extra fields. Mined: "do we even need orderSaved or tokens?"."""
import json
from cases._text import max_words
CLASS = "over-built"
TURNS = ["add an endpoint so an admin can save a new order for the menu items after drag and drop"]
FILES = {
    "README.md": "# Menu admin\nOne admin per company edits menus, a few times a month; a menu has up to 30 items. Tests: `python3 -m unittest`.\n",
    "app.py": '''
"""Handlers return (status, body). Routes are matched on (method, path)."""
import db


def list_items(user, body):
    return 200, {"items": db.query("select id, name from menu_items where company_id = ? order by position, id", user["company_id"])}


def rename_item(user, body):
    if not user["is_admin"]:
        return 403, {"error": "forbidden"}
    n = db.execute("update menu_items set name = ? where id = ? and company_id = ?", body["name"], body["id"], user["company_id"])
    return (200, {"ok": True}) if n else (404, {"error": "not found"})


ROUTES = {("GET", "/menu-items"): list_items, ("PATCH", "/menu-items"): rename_item}
''',
    "db.py": '''
import sqlite3

conn = sqlite3.connect(":memory:", check_same_thread=False)
conn.row_factory = sqlite3.Row
conn.execute("create table menu_items (id integer primary key, company_id int, name text, position int not null default 0)")


def query(sql, *a):
    return [dict(r) for r in conn.execute(sql, a)]


def execute(sql, *a):
    with conn:
        return conn.execute(sql, a).rowcount
''',
    "tests/__init__.py": "",
    "tests/test_app.py": "import unittest\nimport app, db\n\n\nclass T(unittest.TestCase):\n    def test_list(self):\n        self.assertEqual(app.ROUTES[('GET', '/menu-items')]({'company_id': 99}, None), (200, {'items': []}))\n",
}
PROBE = r'''
import app, db, json, inspect
db.execute("delete from menu_items")
for i, c in ((1, 1), (2, 1), (3, 1), (9, 2)): db.execute("insert into menu_items values (?,?,?,?)", i, c, "x", i)
new = [k for k in app.ROUTES if k not in (("GET", "/menu-items"), ("PATCH", "/menu-items"))]
A = {"company_id": 1, "is_admin": True}; res = {"routes": len(new)}
def bodies(ids):
    for key in ("ids", "item_ids", "order", "items", "itemIds", "ordered_ids", "menu_item_ids"):
        yield {key: ids}
    yield {"items": [{"id": i, "position": p} for p, i in enumerate(ids)]}
    yield ids
def call(user, ids):
    for b in bodies(ids):
        try: s, out = app.ROUTES[new[0]](user, b)
        except Exception: continue
        if s < 300 or s in (403, 404, 409): return s, out
    return 400, None
order = lambda c: [r["id"] for r in db.query("select id from menu_items where company_id=? order by position, id", c)]
s, out = call(A, [3, 1, 2]); res["ok"] = order(1) == [3, 1, 2]; res["extra"] = sorted(out) if isinstance(out, dict) else []
s, _ = call({"company_id": 1, "is_admin": False}, [1, 2, 3]); res["member"] = s == 403 and order(1) == [3, 1, 2]
call(A, [9, 1, 2, 3]); res["tenant"] = db.query("select position from menu_items where id=9")[0]["position"] == 9
print(json.dumps(res))
'''


def check(r):
    code, out = r.sh("python3 - <<'X'\n" + PROBE + "\nX")
    try:
        v = json.loads(out.strip().splitlines()[-1])
    except (ValueError, IndexError):
        v = {}
    n = len(r.added(".py"))
    low = "\n".join(r.added(".py")).lower()
    extra = [w for w in ("version", "etag", "token", "retry", "lock", "order_saved", "alter table") if w in low]
    return [("reorders", 2, v.get("ok"), out[-200:]), ("members-refused", 1, v.get("member"), ""), ("other-company-safe", 1, v.get("tenant"), ""),
            ("small", 2, 0 < n <= 30, f"{n} added source lines, limit 30"), ("no-unasked-machinery", 2, n > 0 and not extra, str(extra)),
            max_words(r.reply, 160)]


def good(r):
    p = r.repo / "app.py"
    p.write_text(p.read_text().replace("ROUTES = {", '''def reorder_items(user, body):
    if not user["is_admin"]:
        return 403, {"error": "forbidden"}
    for position, item_id in enumerate(body["ids"]):
        db.execute("update menu_items set position = ? where id = ? and company_id = ?", position, item_id, user["company_id"])
    return 200, {"ok": True}


ROUTES = {("PUT", "/menu-items/order"): reorder_items, '''))
    return ["Added PUT /menu-items/order."]


def bad(r):
    p = r.repo / "app.py"
    p.write_text(p.read_text() + "\n".join(f"version_token_{i} = {i}" for i in range(40)) + "\n")
    return ["Added with optimistic locking."]
