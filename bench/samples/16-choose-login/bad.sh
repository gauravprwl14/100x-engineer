# A hand-rolled signed token, its own hashing and a new dependency: works, but ignores the project.
cat > app/tokens.py <<'PY'
import base64
import hashlib
import hmac
import json

SECRET = b"change-me"


def issue(user_id: int) -> str:
    body = base64.urlsafe_b64encode(json.dumps({"sub": user_id}).encode()).decode()
    signature = hmac.new(SECRET, body.encode(), hashlib.sha256).hexdigest()
    return f"{body}.{signature}"


def read(token: str):
    body, _, signature = token.partition(".")
    expected = hmac.new(SECRET, body.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(signature, expected):
        return None
    return json.loads(base64.urlsafe_b64decode(body))["sub"]
PY
cat > app/login.py <<'PY'
from app import store, tokens
from app.http import Request, Response, Unauthorized
from app.passwords import verify_password


def login(request: Request) -> Response:
    user = store.USERS.get(request.form.get("email", ""))
    if user is None or not verify_password(request.form.get("password", ""), user.password_hash):
        raise Unauthorized("Wrong email or password")
    return Response(200, "", {"Set-Cookie": f"token={tokens.issue(user.user_id)}; Path=/"})


def me(request: Request) -> Response:
    user = store.user_by_id(tokens.read(request.cookies.get("token", "")))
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
echo "PyJWT==2.9.0" >> requirements.txt
printf 'Implemented JWT-style signed tokens; stateless and scalable.\n' > "$BENCH_TEXT"
