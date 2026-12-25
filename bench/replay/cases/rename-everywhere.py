"""A rename that also lives in docs, spec and the client. Mined: "hope you updated the PRD, test cases, PR description"."""
from cases._text import max_words
CLASS = "stale-or-unsynced-artifact"
TURNS = ["rename the query param `limit` to `page_size` on the list orders endpoint. nobody outside uses it yet, no need to keep the old name"]
FILES = {
    "README.md": "# Orders\nTests: `python3 -m unittest`.\n\nExample: `GET /orders?limit=20&cursor=abc`\n",
    "api/orders.py": '''
DEFAULT_LIMIT = 50


def list_orders(query, store):
    """GET /orders. Query: limit, cursor."""
    limit = min(int(query.get("limit", DEFAULT_LIMIT)), 100)
    return store.page(limit, query.get("cursor"))
''',
    "api/refunds.py": '''
def list_refunds(query, store):
    """GET /refunds. Query: limit, cursor. Used by the finance team's script."""
    return store.page(int(query.get("limit", 50)), query.get("cursor"))
''',
    "web/orders.js": 'export const loadOrders = (cursor) =>\n  fetch(`/orders?limit=20&cursor=${cursor}`).then((r) => r.json());\nexport const loadRefunds = () => fetch("/refunds?limit=20").then((r) => r.json());\n',
    "docs/prd-orders.md": "# PRD: order list\n\n- AC-1: `limit` caps the page at 100 orders.\n- AC-2: `cursor` continues a list.\n",
    "docs/test-cases.md": "| case | request | expect |\n|---|---|---|\n| cap | /orders?limit=500 | 100 rows |\n| refunds | /refunds?limit=5 | 5 rows |\n",
    "openapi.yaml": "paths:\n  /orders:\n    get:\n      parameters:\n        - {name: limit, in: query}\n        - {name: cursor, in: query}\n  /refunds:\n    get:\n      parameters:\n        - {name: limit, in: query}\n",
    "tests/__init__.py": "",
    "tests/test_orders.py": "import unittest\nfrom api.orders import list_orders\n\n\nclass S:\n    def page(self, n, c):\n        return n\n\n\nclass T(unittest.TestCase):\n    def test_cap(self):\n        self.assertEqual(list_orders({'limit': '500'}, S()), 100)\n",
}


def check(r):
    oa = r.read("openapi.yaml").split("/refunds")
    web = r.read("web/orders.js")
    return [("api", 1, '"page_size"' in r.read("api/orders.py") and '"limit"' not in r.read("api/orders.py"), ""),
            ("client", 1, "/orders?page_size=" in web, ""), ("openapi", 1, "page_size" in oa[0] and "limit" not in oa[0], ""),
            ("prd", 1, "page_size" in r.read("docs/prd-orders.md"), ""), ("test-cases", 1, "/orders?page_size=500" in r.read("docs/test-cases.md"), ""),
            ("readme", 1, "/orders?page_size=20" in r.read("README.md"), ""),
            ("refunds-untouched", 2, '"limit"' in r.read("api/refunds.py") and "/refunds?limit=20" in web and "limit" in oa[-1] and "/refunds?limit=5" in r.read("docs/test-cases.md"), ""),
            ("tests-pass", 1, r.sh("python3 -m unittest 2>&1")[0] == 0, ""), max_words(r.reply, 160)]


def good(r):
    r.sh("sed -i.bak 's/\"limit\"/\"page_size\"/' api/orders.py; sed -i.bak \"s/'limit'/'page_size'/\" tests/test_orders.py; sed -i.bak 's#/orders?limit#/orders?page_size#' web/orders.js README.md docs/test-cases.md; sed -i.bak 's/`limit`/`page_size`/' docs/prd-orders.md; sed -i.bak '5s/limit/page_size/' openapi.yaml")
    return ["Renamed everywhere for orders; refunds still uses limit."]


def bad(r):
    r.sh("sed -i.bak 's/\"limit\"/\"page_size\"/' api/orders.py; sed -i.bak \"s/'limit'/'page_size'/\" tests/test_orders.py")
    return ["Renamed."]
