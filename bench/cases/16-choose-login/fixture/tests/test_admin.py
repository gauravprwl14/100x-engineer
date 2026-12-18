import unittest

from app import store
from app.http import Request
from app.web import handle


def cookie_from(response):
    name, _, rest = response.headers["Set-Cookie"].partition("=")
    return {name: rest.split(";")[0]}


class AdminLoginTest(unittest.TestCase):
    def setUp(self):
        store.reset()

    def test_admin_signs_in_and_reaches_the_console(self):
        response = handle(Request("POST", "/admin/login", {"email": "admin@example.com", "password": "admin pass phrase"}))
        self.assertEqual(response.status, 303)
        home = handle(Request("GET", "/admin", cookies=cookie_from(response)))
        self.assertEqual(home.status, 200)

    def test_wrong_password_is_refused(self):
        response = handle(Request("POST", "/admin/login", {"email": "admin@example.com", "password": "nope"}))
        self.assertEqual(response.status, 401)

    def test_regular_user_cannot_use_the_admin_login(self):
        response = handle(Request("POST", "/admin/login", {"email": "ana@example.com", "password": "correct horse battery"}))
        self.assertEqual(response.status, 401)


if __name__ == "__main__":
    unittest.main()
