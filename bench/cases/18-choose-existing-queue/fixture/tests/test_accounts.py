import os
import tempfile
import unittest

from app import accounts, db, emails, jobs, mailer  # noqa: F401


class FakeSmtp:
    sent = []

    def __init__(self, host, port):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def send_message(self, message):
        FakeSmtp.sent.append(message)


class PasswordResetTest(unittest.TestCase):
    def setUp(self):
        handle, self.path = tempfile.mkstemp(suffix=".db")
        os.close(handle)
        os.environ["APP_DB"] = self.path
        db.migrate()
        FakeSmtp.sent = []
        mailer.smtp_factory = FakeSmtp

    def tearDown(self):
        os.remove(self.path)

    def test_reset_is_queued_then_sent_by_the_worker(self):
        accounts.request_password_reset("ana@example.com")
        self.assertEqual(FakeSmtp.sent, [])
        self.assertEqual(jobs.run_pending(), 1)
        self.assertEqual(FakeSmtp.sent[0]["To"], "ana@example.com")


if __name__ == "__main__":
    unittest.main()
