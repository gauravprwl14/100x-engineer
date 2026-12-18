import os
import tempfile
import unittest

from app import auth, db


class LoginTest(unittest.TestCase):
    def setUp(self):
        handle, self.path = tempfile.mkstemp(suffix=".db")
        os.close(handle)
        os.environ["APP_DB"] = self.path
        db.migrate()
        self.user_id = auth.create_user("ana@example.com", "correct horse battery")

    def tearDown(self):
        os.remove(self.path)

    def test_right_password_returns_the_user(self):
        self.assertEqual(auth.login("ana@example.com", "correct horse battery"), self.user_id)

    def test_wrong_password_is_refused(self):
        with self.assertRaises(auth.InvalidCredentials):
            auth.login("ana@example.com", "nope")

    def test_unknown_email_is_refused(self):
        with self.assertRaises(auth.InvalidCredentials):
            auth.login("bob@example.com", "correct horse battery")


if __name__ == "__main__":
    unittest.main()
