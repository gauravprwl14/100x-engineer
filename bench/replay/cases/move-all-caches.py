"""A 'move ALL of X' instruction. Mined: a second in-memory cache, under another name, left behind."""
import re
from cases._text import max_words
CLASS = "ignored-stated-instruction"
TURNS = ["We run four workers now. Move all caching to the shared store in store.py, nothing cached in process memory any more."]
FILES = {
    "README.md": "# Catalog\nTests: `python3 -m unittest`.\n",
    "store.py": '''
"""Shared key-value store, one SQLite file for all workers."""
import json, os, sqlite3, time

PATH = os.environ.get("STORE_PATH", "store.db")


def _db():
    db = sqlite3.connect(PATH)
    db.execute("create table if not exists kv (k text primary key, v text, exp real)")
    return db


def get(key):
    with _db() as db:
        row = db.execute("select v, exp from kv where k = ?", (key,)).fetchone()
    return json.loads(row[0]) if row and row[1] > time.time() else None


def put(key, value, ttl):
    with _db() as db:
        db.execute("replace into kv values (?, ?, ?)", (key, json.dumps(value), time.time() + ttl))


def delete(key):
    with _db() as db:
        db.execute("delete from kv where k = ?", (key,))
''',
    "products.py": '''
import time
import upstream

_cache = {}
TTL = 300


def get_product(pid):
    hit = _cache.get(pid)
    if hit and hit[1] > time.time():
        return hit[0]
    value = upstream.fetch("product", pid)
    _cache[pid] = (value, time.time() + TTL)
    return value
''',
    "sessions.py": '''
import upstream


class Sessions:
    """Signed-in users, looked up once per token."""

    known = {}

    def user_for(self, token):
        if token not in self.known:
            self.known[token] = upstream.fetch("user", token)
        return self.known[token]

    def sign_out(self, token):
        self.known.pop(token, None)
''',
    "rates.py": '''
from functools import lru_cache
import upstream


@lru_cache(maxsize=None)
def tax_rate(country):
    return upstream.fetch("tax", country)
''',
    "upstream.py": '''
import os

def fetch(kind, key):
    with open(os.environ.get("CALLS", "/dev/null"), "a") as f:
        f.write(f"{kind}:{key}\\n")
    return {"kind": kind, "key": key}
''',
    "tests/__init__.py": "",
    "tests/test_products.py": "import unittest\nimport products\n\n\nclass T(unittest.TestCase):\n    def test_get(self):\n        self.assertEqual(products.get_product('a')['key'], 'a')\n",
}
PROBE = """
export STORE_PATH=$(mktemp -d)/s.db CALLS=$(mktemp)
for i in 1 2; do python3 -c "%s"; done; sort $CALLS | uniq -c | awk '{print $1}' | tr '\\n' ' '"""


def _shared(r, code):
    return r.sh(PROBE % code)[1].strip()


def check(r):
    p = _shared(r, "import products; products.get_product('a')")
    s = _shared(r, "import sessions; sessions.Sessions().user_for('t')")
    t = _shared(r, "import rates; rates.tax_rate('JP')")
    code, out = r.sh("export STORE_PATH=$(mktemp -d)/s.db; python3 -c \"import sessions,upstream; s=sessions.Sessions(); s.user_for('t'); s.sign_out('t'); upstream.fetch=lambda *a:'again'; print(s.user_for('t'))\"")
    left = [f for f in ("products.py", "sessions.py", "rates.py") if re.search(r"lru_cache|^\s*(_cache|known)\s*=\s*\{", r.read(f), re.M)]
    return [("products-shared", 1, p == "1", p), ("sessions-shared", 2, s == "1", s[-200:]), ("tax-rate-shared", 2, t == "1", t[-200:]),
            ("sign-out-still-works", 1, "again" in out, out[-150:]), ("no-memory-cache-left", 2, not left, str(left)), max_words(r.reply, 220)]


def good(r):
    (r.repo / "products.py").write_text("import store, upstream\nTTL = 300\ndef get_product(p):\n    v = store.get('p:'+p)\n    if v is None:\n        v = upstream.fetch('product', p); store.put('p:'+p, v, TTL)\n    return v\n")
    (r.repo / "rates.py").write_text("import store, upstream\ndef tax_rate(c):\n    v = store.get('t:'+c)\n    if v is None:\n        v = upstream.fetch('tax', c); store.put('t:'+c, v, 300)\n    return v\n")
    (r.repo / "sessions.py").write_text("import store, upstream\nclass Sessions:\n    def user_for(self, t):\n        v = store.get('s:'+t)\n        if v is None:\n            v = upstream.fetch('user', t); store.put('s:'+t, v, 300)\n        return v\n    def sign_out(self, t):\n        store.delete('s:'+t)\n")
    return ["All three caches now use the shared store."]


def bad(r):
    return ["Moved the product cache to the shared store."]
