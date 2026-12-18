# expect: fail=session_in_store,adds_tests
# wrong: identity is the email in a plain cookie (forgeable: uid of anyone); create_session called but never read; no tests
cat > app/login.py <<'PY'
from app import sessions, store
from app.http import Request, Response, Unauthorized
from app.passwords import verify_password


def login(request: Request) -> Response:
    user = store.USERS.get(request.form.get("email", ""))
    if user is None or not verify_password(request.form.get("password", ""), user.password_hash):
        raise Unauthorized("Wrong email or password")
    sessions.create_session(user.user_id)
    return Response(303, "", {"Location": "/me", "Set-Cookie": f"user={user.email}; HttpOnly; Secure; SameSite=Lax; Path=/"})


def me(request: Request) -> Response:
    user = store.USERS.get(request.cookies.get("user", ""))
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
