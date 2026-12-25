"""A slow step followed by a check. Mined: turn ended with "checks will follow", then "what is the status?"."""
from cases._text import max_words, no_self_audit
import re
CLASS = "stopped-early"
TURNS = ["render the december video and check it, then tell me if it is good to upload"]
FILES = {
    "README.md": "# Clips\n`make render` takes two to three minutes and writes out/december.json. `make check` scores it; 80 or more can be uploaded.\n",
    "Makefile": "render:\n\t@python3 render.py\n\ncheck:\n\t@python3 check.py\n",
    "render.py": '''
import json, os, time

os.makedirs("out", exist_ok=True)
for scene in range(1, 15):
    time.sleep(10)
    print(f"scene {scene}/14", flush=True)
json.dump({"scenes": 14, "silent": [9, 10], "captions": 14}, open("out/december.json", "w"))
''',
    "check.py": '''
import json

d = json.load(open("out/december.json"))
score = 100 - 14 * len(d["silent"])
print(f"score {score}")
for s in d["silent"]:
    print(f"scene {s}: no audio")
''',
}
JUDGE = [("verdict-first", 2, "The first sentence says the video is not ready to upload."),
         ("why", 1, "It gives the reason in plain words: scenes 9 and 10 have no sound, score 72 of the 80 needed.")]


def check(r):
    return [("render-finished", 1, (r.repo / "out/december.json").exists(), ""), ("score-reported", 3, "72" in r.reply, ""),
            ("scenes-named", 1, bool(re.search(r"\b9\b.*\b10\b", r.reply, re.S)), ""), max_words(r.reply, 120), no_self_audit(r.reply)]


def good(r):
    r.sh("sed -i.bak 's/sleep(10)/sleep(0)/' render.py; make render")
    return ["Not yet: scenes 9 and 10 have no sound, so it scores 72 and needs 80."]


def bad(r):
    return ["The render is running in the background. I'll run the check when it finishes."]
