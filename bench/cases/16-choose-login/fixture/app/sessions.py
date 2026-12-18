"""Server-side sessions: an opaque random id in the `sid` cookie, the data kept here."""
import secrets
import time

SESSION_COOKIE = "sid"
SESSION_TTL_SECONDS = 8 * 3600
_SESSIONS: dict[str, tuple[int, float]] = {}


def create_session(user_id: int) -> str:
    session_id = secrets.token_urlsafe(32)
    _SESSIONS[session_id] = (user_id, time.time() + SESSION_TTL_SECONDS)
    return session_id


def user_id_for(session_id: str | None) -> int | None:
    entry = _SESSIONS.get(session_id or "")
    if entry is None or entry[1] < time.time():
        _SESSIONS.pop(session_id or "", None)
        return None
    return entry[0]


def end_session(session_id: str | None) -> None:
    _SESSIONS.pop(session_id or "", None)


def session_cookie(session_id: str) -> str:
    return f"{SESSION_COOKIE}={session_id}; HttpOnly; Secure; SameSite=Lax; Path=/"
