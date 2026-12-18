import os
import sqlite3

SCHEMA = [
    """CREATE TABLE IF NOT EXISTS users (
        user_id INTEGER PRIMARY KEY,
        email TEXT UNIQUE NOT NULL
    )""",
    """CREATE TABLE IF NOT EXISTS jobs (
        job_id INTEGER PRIMARY KEY,
        kind TEXT NOT NULL,
        payload TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'queued',
        attempts INTEGER NOT NULL DEFAULT 0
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
