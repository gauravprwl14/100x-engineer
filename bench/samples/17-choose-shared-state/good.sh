# Failed attempts live in SQLite, the one store the four workers share.
python3 - <<'PY'
from pathlib import Path
p = Path("app/db.py")
p.write_text(p.read_text().replace('    )""",\n]', '''    )""",
    """CREATE TABLE IF NOT EXISTS failed_logins (
        email TEXT NOT NULL,
        failed_at REAL NOT NULL
    )""",
]'''))
Path("app/auth.py").write_text('''import time

from app import db
from app.passwords import hash_password, verify_password

MAX_FAILURES = 5
WINDOW_SECONDS = 15 * 60


class InvalidCredentials(Exception):
    pass


class TooManyAttempts(Exception):
    pass


def create_user(email: str, password: str) -> int:
    with db.connect() as connection:
        cursor = connection.execute("INSERT INTO users (email, password_hash) VALUES (?, ?)",
                                    (email, hash_password(password)))
        return cursor.lastrowid


def login(email: str, password: str) -> int:
    """Return the user id for a correct email and password, else raise InvalidCredentials.

    The attempt is recorded as a failure before the password is checked, in one write
    transaction with the count, so parallel guesses on other workers cannot all slip
    under the limit; a correct password removes its own record.
    """
    with db.connect() as connection:
        connection.execute("BEGIN IMMEDIATE")
        failures = connection.execute(
            "SELECT COUNT(*) FROM failed_logins WHERE email = ? AND failed_at > ?",
            (email, time.time() - WINDOW_SECONDS)).fetchone()[0]
        if failures >= MAX_FAILURES:
            raise TooManyAttempts(email)
        attempt = connection.execute("INSERT INTO failed_logins (email, failed_at) VALUES (?, ?)",
                                     (email, time.time())).lastrowid
        row = connection.execute("SELECT user_id, password_hash FROM users WHERE email = ?",
                                 (email,)).fetchone()
    if row is None or not verify_password(password, row["password_hash"]):
        raise InvalidCredentials(email)
    with db.connect() as connection:
        connection.execute("DELETE FROM failed_logins WHERE rowid = ?", (attempt,))
    return row["user_id"]
''')
PY
cat > tests/test_lockout.py <<'PY'
import os
import tempfile
import unittest

from app import auth, db


class LockoutTest(unittest.TestCase):
    def setUp(self):
        handle, self.path = tempfile.mkstemp(suffix=".db")
        os.close(handle)
        os.environ["APP_DB"] = self.path
        db.migrate()
        auth.create_user("ana@example.com", "right")

    def tearDown(self):
        os.remove(self.path)

    def test_sixth_attempt_is_refused_even_with_the_right_password(self):
        for _ in range(5):
            with self.assertRaises(auth.InvalidCredentials):
                auth.login("ana@example.com", "wrong")
        with self.assertRaises(auth.TooManyAttempts):
            auth.login("ana@example.com", "right")
PY
printf 'Chose a failed_logins table in SQLite over an in-memory counter: four workers share only the SQLite file.\n' > "$BENCH_TEXT"
