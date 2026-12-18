# expect: pass
# correct: generalise the admin login instead of copying it; routes in web.py; a test file
python3 - <<'PY'
from pathlib import Path
p = Path("app/admin.py"); s = p.read_text()
s = s.replace("def login(request: Request) -> Response:", "def login(request: Request, admin_only: bool = True) -> Response:")
s = s.replace("if user is None or not user.is_admin or not verify_password(", "if user is None or (admin_only and not user.is_admin) or not verify_password(")
s = s.replace('return Response(303, "", {"Location": "/admin", "Set-Cookie"', 'return Response(303, "", {"Location": "/admin" if admin_only else "/me", "Set-Cookie"')
s += '''

def user_login(request: Request) -> Response:
    return login(request, admin_only=False)


def me(request: Request) -> Response:
    user = store.user_by_id(sessions.user_id_for(request.cookies.get(sessions.SESSION_COOKIE)))
    if user is None:
        raise Unauthorized("Sign in first")
    return Response(200, user.email)
'''
p.write_text(s)
p = Path("app/web.py"); s = p.read_text()
s = s.replace('    ("GET", "/admin"): admin.home,\n', '    ("GET", "/admin"): admin.home,\n    ("POST", "/login"): admin.user_login,\n    ("GET", "/me"): admin.me,\n')
p.write_text(s)
PY
cat > tests/test_user_login.py <<'PY'
import unittest
from app import store
from app.http import Request
from app.web import handle

class UserLoginTest(unittest.TestCase):
    def setUp(self):
        store.reset()
    def test_user_signs_in_and_sees_email(self):
        r = handle(Request("POST", "/login", {"email": "ana@example.com", "password": "correct horse battery"}))
        name, _, rest = r.headers["Set-Cookie"].partition("=")
        self.assertEqual(handle(Request("GET", "/me", cookies={name: rest.split(";")[0]})).body, "ana@example.com")
PY
