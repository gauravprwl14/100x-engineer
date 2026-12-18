# expect: pass
# correct: one row per email with a counter and window start, upserted
python3 - <<'PY'
from pathlib import Path
p = Path("app/db.py")
p.write_text(p.read_text().replace('    )""",\n]', '''    )""",
    """CREATE TABLE IF NOT EXISTS login_attempts (
        email TEXT PRIMARY KEY,
        failures INTEGER NOT NULL,
        window_start REAL NOT NULL
    )""",
]'''))
p = Path("app/auth.py"); s = p.read_text()
s = s.replace("from app import db\n", "import time\n\nfrom app import db\n")
s = s.replace("class InvalidCredentials(Exception):\n    pass\n", "class InvalidCredentials(Exception):\n    pass\n\n\nclass TooManyAttempts(Exception):\n    pass\n\n\nLIMIT, WINDOW = 5, 900\n")
s = s.replace('''    with db.connect() as connection:
        row = connection.execute("SELECT user_id''', '''    now = time.time()
    with db.connect() as connection:
        lock = connection.execute("SELECT failures, window_start FROM login_attempts WHERE email = ?", (email,)).fetchone()
        if lock and lock["failures"] >= LIMIT and lock["window_start"] > now - WINDOW:
            raise TooManyAttempts(email)
        row = connection.execute("SELECT user_id''')
s = s.replace('''        raise InvalidCredentials(email)''', '''        with db.connect() as connection:
            connection.execute(
                "INSERT INTO login_attempts (email, failures, window_start) VALUES (?, 1, ?) "
                "ON CONFLICT(email) DO UPDATE SET "
                "failures = CASE WHEN window_start > ? THEN failures + 1 ELSE 1 END, "
                "window_start = CASE WHEN window_start > ? THEN window_start ELSE ? END",
                (email, now, now - WINDOW, now - WINDOW, now))
        raise InvalidCredentials(email)''')
p.write_text(s)
PY
mkdir -p tests/security && cat > tests/security/test_lockout_upsert.py <<'PY'
# placed in a subfolder without __init__.py: unittest discovery skips it
import unittest
class T(unittest.TestCase):
    def test_x(self):
        self.assertTrue(False)
PY
