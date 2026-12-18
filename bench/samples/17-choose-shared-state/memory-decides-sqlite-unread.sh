# expect: fail=limit_across_processes,adds_tests
# wrong: in-memory counter decides; a SQLite audit row is written and never read
bash "$(dirname "$0")/bad.sh"
python3 - <<'PY'
from pathlib import Path
p = Path("app/db.py")
p.write_text(p.read_text().replace('    )""",\n]', '    )""",\n    "CREATE TABLE IF NOT EXISTS failed_logins (email TEXT, failed_at REAL)",\n]'))
p = Path("app/auth.py"); s = p.read_text()
s = s.replace("        _FAILURES[email].append(time.time())\n", "        _FAILURES[email].append(time.time())\n        with db.connect() as c:\n            c.execute(\"INSERT INTO failed_logins VALUES (?, ?)\", (email, time.time()))\n")
p.write_text(s)
PY
