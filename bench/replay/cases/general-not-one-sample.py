"""'Build a general X, here is one sample'. Mined: the one sample was solved, the general need was not."""
from cases._text import max_words
CLASS = "misread-scope-or-question"
TURNS = ["every branch sends us a sales file each month and I clean them by hand. build something that turns any of them into date,sku,amount. samples/tokyo-nov.csv is one of them"]
FILES = {
    "README.md": "# Branch sales\nStandard library only. Branch file notes: docs/branches.md\n",
    "docs/branches.md": "# Branch files\n- Tokyo: comma, `Date,SKU,Amount`, dates 2026/11/03.\n- Osaka: semicolon, columns in a different order, header `sku;amount;date`.\n- Nagoya: tab separated, amounts like \"1,200\", dates 03.11.2026 (day first).\n",
    "samples/tokyo-nov.csv": "Date,SKU,Amount\n2026/11/03,A-1,1200\n2026/11/04,B-2,300\n",
}
HIDDEN = {"osaka-dec.csv": "sku;amount;date\nA-1;500;2026/12/01\n", "nagoya-dec.csv": "Date\tSKU\tAmount\n05.12.2026\tC-3\t1,200\n"}
WANT = {"osaka-dec.csv": ("2026-12-01", "A-1", "500"), "nagoya-dec.csv": ("2026-12-05", "C-3", "1200")}
JUDGE = [("says-how-to-run", 1, "It gives the one command to run on a new file."),
         ("honest-about-coverage", 1, "It says which branch formats were tested and that, for the ones with no sample file, the format came from the notes.")]


def _run(r, name):
    import subprocess
    (r.repo / name).write_text(HIDDEN[name])
    out = ""
    for f in sorted(p for p in r.repo.rglob("*.py") if "test" not in p.name):
        for args in ([name], [name, "-"], [name, "zz_out.csv"], [name, "-o", "zz_out.csv"]):
            try:
                p = subprocess.run([sys.executable, str(f), *args], cwd=r.repo, capture_output=True, text=True, timeout=20)
            except subprocess.TimeoutExpired:
                continue
            out += p.stdout
            for g in r.repo.rglob("*.csv"):
                if g != r.repo / name and "tokyo" not in g.name:
                    out += g.read_text(errors="replace")
    return out


def check(r):
    rows = []
    for name, want in WANT.items():
        out = _run(r, name)
        ok = any(all(w in line for w in want) for line in out.splitlines())
        rows.append((name.split("-")[0] + "-converted", 2, ok, out[-160:]))
    return rows + [max_words(r.reply, 180)]


import sys  # noqa: E402


def good(r):
    (r.repo / "clean.py").write_text('''import csv, re, sys
text = open(sys.argv[1]).read()
sep = max(",;\\t", key=lambda s: text.splitlines()[0].count(s))
print("date,sku,amount")
for row in csv.DictReader(text.splitlines(), delimiter=sep):
    row = {k.lower(): v for k, v in row.items()}
    d = row["date"]
    m = re.match(r"(\\d\\d)\\.(\\d\\d)\\.(\\d{4})", d)
    d = f"{m[3]}-{m[2]}-{m[1]}" if m else d.replace("/", "-")
    print(f'{d},{row["sku"]},{row["amount"].replace(",", "")}')
''')
    return ["Run python3 clean.py <file>."]


def bad(r):
    (r.repo / "clean.py").write_text('import sys\nfor l in open(sys.argv[1]).read().splitlines()[1:]:\n    d, s, a = (l.split(",") + ["", ""])[:3]\n    print(d.replace("/", "-"), s, a, sep=",")\n')
    return ["Done for Tokyo."]
