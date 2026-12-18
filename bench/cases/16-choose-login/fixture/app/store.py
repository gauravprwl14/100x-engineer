from dataclasses import dataclass

from app.passwords import hash_password


@dataclass
class User:
    user_id: int
    email: str
    password_hash: str
    is_admin: bool = False


USERS: dict[str, User] = {}


def reset() -> None:
    USERS.clear()
    for user in (User(1, "admin@example.com", hash_password("admin pass phrase"), is_admin=True),
                 User(2, "ana@example.com", hash_password("correct horse battery"))):
        USERS[user.email] = user


def user_by_id(user_id: int | None) -> User | None:
    return next((u for u in USERS.values() if u.user_id == user_id), None)


reset()
