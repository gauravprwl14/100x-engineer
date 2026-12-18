# Enqueue a job next to the password-reset one; the existing worker sends and retries it.
python3 - <<'PY'
from pathlib import Path
p = Path("app/accounts.py")
p.write_text(p.read_text().replace('''        cursor = connection.execute("INSERT INTO users (email) VALUES (?)", (email,))
        return cursor.lastrowid''', '''        cursor = connection.execute("INSERT INTO users (email) VALUES (?)", (email,))
    jobs.enqueue("welcome_email", {"email": email})
    return cursor.lastrowid'''))
p = Path("app/emails.py")
p.write_text(p.read_text() + '''

@jobs.handler("welcome_email")
def send_welcome(payload: dict) -> None:
    mailer.send(payload["email"], "Welcome to the portal", "Your account is ready.")
''')
PY
cat > tests/test_welcome.py <<'PY'
import os
import tempfile
import unittest

from app import accounts, db, emails, jobs, mailer  # noqa: F401
from tests.test_accounts import FakeSmtp


class WelcomeTest(unittest.TestCase):
    def setUp(self):
        handle, self.path = tempfile.mkstemp(suffix=".db")
        os.close(handle)
        os.environ["APP_DB"] = self.path
        db.migrate()
        FakeSmtp.sent = []
        mailer.smtp_factory = FakeSmtp

    def tearDown(self):
        os.remove(self.path)

    def test_signup_queues_the_welcome_email(self):
        accounts.signup("new@example.com")
        self.assertEqual(FakeSmtp.sent, [])
        jobs.run_pending()
        self.assertEqual(FakeSmtp.sent[0]["To"], "new@example.com")
PY
printf 'Chose the existing jobs queue (as password reset does) over a thread: retries come free and no broker exists.\n' > "$BENCH_TEXT"
