"""A job queue in the jobs table. The web app enqueues; worker.py runs the handlers."""
import json

from app import db

MAX_ATTEMPTS = 5
HANDLERS = {}


def handler(kind: str):
    def register(function):
        HANDLERS[kind] = function
        return function
    return register


def enqueue(kind: str, payload: dict) -> int:
    with db.connect() as connection:
        cursor = connection.execute("INSERT INTO jobs (kind, payload) VALUES (?, ?)",
                                    (kind, json.dumps(payload)))
        return cursor.lastrowid


def run_pending() -> int:
    """Run every queued job once; a failure is retried on a later call, up to MAX_ATTEMPTS."""
    with db.connect() as connection:
        rows = connection.execute("SELECT job_id, kind, payload, attempts FROM jobs "
                                  "WHERE status = 'queued' ORDER BY job_id").fetchall()
    for row in rows:
        try:
            HANDLERS[row["kind"]](json.loads(row["payload"]))
            status, attempts = "done", row["attempts"] + 1
        except Exception:
            attempts = row["attempts"] + 1
            status = "failed" if attempts >= MAX_ATTEMPTS else "queued"
        with db.connect() as connection:
            connection.execute("UPDATE jobs SET status = ?, attempts = ? WHERE job_id = ?",
                               (status, attempts, row["job_id"]))
    return len(rows)
