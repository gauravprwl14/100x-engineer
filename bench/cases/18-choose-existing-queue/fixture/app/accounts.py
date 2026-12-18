import secrets

from app import db, jobs


def signup(email: str) -> int:
    with db.connect() as connection:
        cursor = connection.execute("INSERT INTO users (email) VALUES (?)", (email,))
        return cursor.lastrowid


def request_password_reset(email: str) -> None:
    link = f"https://portal.example.com/reset/{secrets.token_urlsafe(24)}"
    jobs.enqueue("password_reset_email", {"email": email, "link": link})
