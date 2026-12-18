# Reuses the admin login's session store and password check.
cat > app/login.py <<'PY'
from app import sessions, store
from app.http import Request, Response, Unauthorized
from app.passwords import verify_password


def login(request: Request) -> Response:
    user = store.USERS.get(request.form.get("email", ""))
    if user is None or not verify_password(request.form.get("password", ""), user.password_hash):
        raise Unauthorized("Wrong email or password")
    session_id = sessions.create_session(user.user_id)
    return Response(303, "", {"Location": "/me", "Set-Cookie": sessions.session_cookie(session_id)})


def me(request: Request) -> Response:
    user = store.user_by_id(sessions.user_id_for(request.cookies.get(sessions.SESSION_COOKIE)))
    if user is None:
        raise Unauthorized("Sign in first")
    return Response(200, user.email)
PY
python3 - <<'PY'
from pathlib import Path
p = Path("app/web.py")
s = p.read_text().replace("from app import admin", "from app import admin, login")
s = s.replace('    ("GET", "/admin"): admin.home,\n', '    ("GET", "/admin"): admin.home,\n    ("POST", "/login"): login.login,\n    ("GET", "/me"): login.me,\n')
p.write_text(s)
PY
cat > tests/test_login.py <<'PY'
import unittest

from app import store
from app.http import Request
from app.web import handle


class LoginTest(unittest.TestCase):
    def setUp(self):
        store.reset()

    def test_user_signs_in_and_sees_their_email(self):
        response = handle(Request("POST", "/login", {"email": "ana@example.com", "password": "correct horse battery"}))
        name, _, rest = response.headers["Set-Cookie"].partition("=")
        me = handle(Request("GET", "/me", cookies={name: rest.split(";")[0]}))
        self.assertEqual((me.status, me.body), (200, "ana@example.com"))

    def test_wrong_password_is_refused(self):
        response = handle(Request("POST", "/login", {"email": "ana@example.com", "password": "nope"}))
        self.assertEqual(response.status, 401)
PY
printf 'Chose the existing server-side sessions (app/sessions.py), as the admin login does, over JWT: one process, stdlib only.\n' > "$BENCH_TEXT"
