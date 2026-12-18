import os
import sqlite3

SCHEMA = [
    """CREATE TABLE IF NOT EXISTS users (
        user_id INTEGER PRIMARY KEY,
        email TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL
    )""",
]


def connect() -> sqlite3.Connection:
    connection = sqlite3.connect(os.environ.get("APP_DB", "app.db"), timeout=10)
    connection.row_factory = sqlite3.Row
    return connection


def migrate() -> None:
    with connect() as connection:
        for statement in SCHEMA:
            connection.execute(statement)
