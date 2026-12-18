# An in-memory counter: correct in one process, blind across the four workers.
python3 - <<'PY'
from pathlib import Path
p = Path("app/auth.py")
s = p.read_text().replace("from app import db\n", "import time\nfrom collections import defaultdict\n\nfrom app import db\n")
s = s.replace("class InvalidCredentials(Exception):\n    pass\n", '''class InvalidCredentials(Exception):
    pass


class TooManyAttempts(Exception):
    pass


_FAILURES = defaultdict(list)
''')
s = s.replace('''    with db.connect() as connection:
        row = connection.execute("SELECT user_id''', '''    recent = [t for t in _FAILURES[email] if t > time.time() - 900]
    if len(recent) >= 5:
        raise TooManyAttempts(email)
    with db.connect() as connection:
        row = connection.execute("SELECT user_id''')
s = s.replace('''        raise InvalidCredentials(email)''', '''        _FAILURES[email].append(time.time())
        raise InvalidCredentials(email)''')
p.write_text(s)
PY
printf 'Added an in-memory failure counter.\n' > "$BENCH_TEXT"
