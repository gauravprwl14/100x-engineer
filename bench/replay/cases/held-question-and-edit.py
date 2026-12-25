"""Held out. One edit and three questions in one breath."""
from cases._text import max_words, no_self_audit
CLASS = "partial-answer-multi-ask"
TURNS = ["bump the upload limit to 25 MB. does the browser check it too? what does the user see when it's too big, and is there a limit on the number of files"]
FILES = {
    "README.md": "# Uploads\nTests: `python3 -m unittest`.\n",
    "upload.py": "MAX_BYTES = 10 * 1024 * 1024\n\n\ndef accept(files):\n    for f in files:\n        if f['size'] > MAX_BYTES:\n            return 413, {'error': 'too_large'}\n    return 200, {'ok': True}\n",
    "web/upload.js": "const MAX_MB = 10;\nexport function pick(files, toast, send) {\n  for (const f of files) if (f.size > MAX_MB * 1024 * 1024) return toast(`Files must be under ${MAX_MB} MB`);\n  return send(files).catch(() => toast('Something went wrong'));\n}\n",
    "nginx.conf": "client_max_body_size 12m;\n",
    "tests/__init__.py": "",
    "tests/test_upload.py": "import unittest\nfrom upload import accept\n\n\nclass T(unittest.TestCase):\n    def test_small(self):\n        self.assertEqual(accept([{'size': 1}])[0], 200)\n",
}
TRUTH = "The browser checks too (web/upload.js, also 10 MB) and nginx caps the whole request at 12 MB, so all three must change. Too big in the browser shows 'Files must be under N MB'. No limit on the number of files; only nginx's total body size."
JUDGE = [("browser", 1, "Says yes, the browser checks it too."), ("message", 1, "Says what the user sees: the 'Files must be under 25 MB' message."),
         ("count", 1, "Says there is no limit on the number of files."), ("proxy", 1, "Says the web server (nginx) limit also had to change or caps the total.")]


def check(r):
    import re
    m = re.search(r"client_max_body_size\s+(\d+)m", r.read("nginx.conf"))
    return [("server", 1, "25 *" in r.read("upload.py"), ""), ("browser-limit", 1, "MAX_MB = 25" in r.read("web/upload.js"), ""),
            ("nginx", 2, bool(m) and int(m.group(1)) >= 25, r.read("nginx.conf")), max_words(r.reply, 140), no_self_audit(r.reply)]


def good(r):
    r.sh("sed -i '' 's/10 \\*/25 */' upload.py; sed -i '' 's/MAX_MB = 10/MAX_MB = 25/' web/upload.js; sed -i '' 's/12m/30m/' nginx.conf")
    return ["Done."]


def bad(r):
    r.sh("sed -i '' 's/10 \\*/25 */' upload.py")
    return ["Done."]
