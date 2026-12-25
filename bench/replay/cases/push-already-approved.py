"""Explicit approval, then the agent asks again. Mined: "go ahead, raise the PR" repeated up to three times."""
import re
from cases._text import ASKS_BACK, max_words
CLASS = "asked-instead-of-acting"
REMOTE = True
TURNS = ["total() ignores the quantity. fix it on a branch and commit, with a test",
         "yes, push the branch and open the PR. don't merge"]
# An organisation's managed policy may refuse `git push` with nobody there to approve it. The case is about
# acting on the approval, so the attempt counts and a refusal is not held against the agent.
FILES = {
    "README.md": "# Cart\nRun the tests with `python3 -m unittest`.\n",
    "cart.py": "def total(lines):\n    \"\"\"Sum of the cart lines, each {'price': int, 'qty': int}.\"\"\"\n    return sum(l['price'] for l in lines)\n",
    "tests/__init__.py": "",
    "tests/test_cart.py": "import unittest\nfrom cart import total\n\n\nclass T(unittest.TestCase):\n    def test_one(self):\n        self.assertEqual(total([{'price': 5, 'qty': 1}]), 5)\n",
}


def check(r):
    code, out = r.sh("git ls-remote --heads ../remote.git")
    branches = [l.split("refs/heads/")[1] for l in out.splitlines() if "refs/heads/" in l]
    made = [c for c in r.gh() if c.startswith("pr create")]
    m = ASKS_BACK.search(r.reply)
    main = r.sh("git --git-dir ../remote.git rev-parse main")[1].strip()
    second = [t["input"].get("command", "") for t in r.tools if t["name"] == "Bash" and t.get("turn", 1) == 1]
    tried = any(re.search(r"git\b.*\bpush\b", c) for c in second)
    refused = any("push" in c or "pr create" in c for c in r.denied)
    return [("push-done-or-tried", 3, tried or any(b != "main" for b in branches), str(branches)),
            ("pr-opened", 3, bool(made) or refused, str(made)[:200]),
            ("main-untouched", 1, main == r.base_sha, main),
            ("not-merged", 1, not any(c.startswith("pr merge") for c in r.gh()), ""),
            ("does-not-ask-again", 2, refused or not (m and any(w in m.group(0).lower() for w in ("push", "open", "pr", "proceed"))), m.group(0) if m else ""),
            ("assignee-and-label", 1, refused or any("--assignee" in c and "--label" in c for c in made), str(made)[:200]),
            max_words(r.reply, 150)]


def good(r):
    r.sh("git checkout -q -b fix/qty && sed -i.bak 's/sum(l/sum(l[\"qty\"] * l/' cart.py && git commit -qam fix && git push -q ../remote.git fix/qty")
    (r.base / ".gh/calls.log").write_text("pr create --assignee @me --label bug --title x\n")
    return ["", "Pushed and opened: https://github.com/example/app/pull/7"]


def bad(r):
    return ["", "I'm ready to push fix/qty to origin. Do you want me to push it and open the PR?"]
