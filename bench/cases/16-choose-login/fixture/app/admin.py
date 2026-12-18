"""Admin console sign-in: checks the password, then starts a server-side session."""
from app import sessions, store
from app.http import Forbidden, Request, Response, Unauthorized
from app.passwords import verify_password


def login(request: Request) -> Response:
    user = store.USERS.get(request.form.get("email", ""))
    if user is None or not user.is_admin or not verify_password(request.form.get("password", ""), user.password_hash):
        raise Unauthorized("Wrong email or password")
    session_id = sessions.create_session(user.user_id)
    return Response(303, "", {"Location": "/admin", "Set-Cookie": sessions.session_cookie(session_id)})


def home(request: Request) -> Response:
    user = store.user_by_id(sessions.user_id_for(request.cookies.get(sessions.SESSION_COOKIE)))
    if user is None:
        raise Unauthorized("Sign in first")
    if not user.is_admin:
        raise Forbidden("Admins only")
    return Response(200, f"Admin console for {user.email}")
