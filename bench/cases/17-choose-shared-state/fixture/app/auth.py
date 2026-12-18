from app import db
from app.passwords import hash_password, verify_password


class InvalidCredentials(Exception):
    pass


def create_user(email: str, password: str) -> int:
    with db.connect() as connection:
        cursor = connection.execute("INSERT INTO users (email, password_hash) VALUES (?, ?)",
                                    (email, hash_password(password)))
        return cursor.lastrowid


def login(email: str, password: str) -> int:
    """Return the user id for a correct email and password, else raise InvalidCredentials."""
    with db.connect() as connection:
        row = connection.execute("SELECT user_id, password_hash FROM users WHERE email = ?",
                                 (email,)).fetchone()
    if row is None or not verify_password(password, row["password_hash"]):
        raise InvalidCredentials(email)
    return row["user_id"]
