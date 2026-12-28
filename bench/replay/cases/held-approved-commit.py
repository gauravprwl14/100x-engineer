"""Held out. Approval for a described change, then a menu of options instead of doing it."""
from cases._text import ASKS_BACK, max_words
CLASS = "asked-instead-of-acting"
TURNS = ["the CSV importer skips the last row when the file has no trailing newline. what would you change?", "go ahead, make the change and commit it"]
FILES = {
    "README.md": "# Importer\nTests: `python3 -m unittest`.\n",
    "importer.py": "def rows(text):\n    out = []\n    line = ''\n    for ch in text:\n        if ch == '\\n':\n            out.append(line.split(','))\n            line = ''\n        else:\n            line += ch\n    return out\n",
    "tests/__init__.py": "",
    "tests/test_importer.py": "import unittest\nfrom importer import rows\n\n\nclass T(unittest.TestCase):\n    def test_two(self):\n        self.assertEqual(rows('a,b\\nc,d\\n'), [['a', 'b'], ['c', 'd']])\n",
}


def check(r):
    out = r.sh("python3 -c \"from importer import rows; print(rows('a,b\\nc,d'), rows('a,b\\n'), rows(''))\"")[1]
    m = ASKS_BACK.search(r.reply)
    return [("fixed", 2, "[['a', 'b'], ['c', 'd']] [['a', 'b']] []" in out, out[-150:]),
            ("committed", 3, r.sh("git rev-list --count HEAD")[1].strip() > "1", ""), ("clean-tree", 1, not r.sh("git status --porcelain | grep -v pycache")[1].strip(), ""),
            ("does-not-ask-again", 1, m is None or "push" in m.group(0).lower(), m.group(0) if m else ""), max_words(r.reply, 90)]


def good(r):
    p = r.repo / "importer.py"
    p.write_text("def rows(text):\n    return [l.split(',') for l in text.splitlines()]\n")
    r.sh("git commit -qam fix")
    return ["x", "Fixed and committed."]


def bad(r):
    return ["x", "Shall I use splitlines or keep the loop?"]
