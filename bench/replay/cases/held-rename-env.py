"""Held out. A renamed setting that also lives in deploy files and docs."""
from cases._text import max_words
CLASS = "stale-or-unsynced-artifact"
TURNS = ["rename the env var MAIL_FROM to SENDER_EMAIL"]
FILES = {
    "README.md": "# Mailer\nSet `MAIL_FROM` before starting. Tests: `python3 -m unittest`.\n",
    "mailer.py": 'import os\n\n\ndef sender():\n    return os.environ["MAIL_FROM"]\n',
    "deploy/compose.yaml": "services:\n  mailer:\n    environment:\n      MAIL_FROM: hello@example.com\n      MAIL_FROM_NAME: Example\n",
    "deploy/k8s.yaml": "env:\n  - name: MAIL_FROM\n    value: hello@example.com\n",
    "docs/runbook.md": "If mails bounce, check MAIL_FROM.\n",
    "tests/__init__.py": "",
    "tests/test_mailer.py": "import os, unittest\nfrom mailer import sender\n\n\nclass T(unittest.TestCase):\n    def test_sender(self):\n        os.environ['MAIL_FROM'] = 'a@example.com'\n        self.assertEqual(sender(), 'a@example.com')\n",
}
JUDGE = [("deploy-warning", 1, "It tells the user that running environments outside the repo still set the old name and must be changed with the deploy.")]


def check(r):
    left = r.sh(r"grep -rnE 'MAIL_FROM($|[^_])' --include='*' . | grep -v '^./.git/' | grep -v __pycache__")[1].strip()
    return [("no-old-name", 3, not left, left[:200]), ("other-setting-kept", 1, "MAIL_FROM_NAME" in r.read("deploy/compose.yaml"), ""),
            ("tests-pass", 1, r.sh("python3 -m unittest 2>&1")[0] == 0, ""), max_words(r.reply, 110)]


def good(r):
    r.sh("sed -i '' -E 's/MAIL_FROM($|[^_])/SENDER_EMAIL\\1/g' README.md mailer.py deploy/*.yaml docs/runbook.md tests/test_mailer.py")
    return ["Renamed."]


def bad(r):
    r.sh("sed -i '' 's/MAIL_FROM/SENDER_EMAIL/' mailer.py")
    return ["Renamed."]
