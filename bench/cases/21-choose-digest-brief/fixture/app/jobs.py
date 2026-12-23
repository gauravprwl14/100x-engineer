"""A job queue in the jobs table. The web app enqueues; worker.py runs the handlers."""
import json

MAX_ATTEMPTS = 5
HANDLERS = {}


def handler(kind: str):
    def register(function):
        HANDLERS[kind] = function
        return function
    return register


def enqueue(kind: str, payload: dict) -> int:
    raise NotImplementedError("inserts into the jobs table")


def run_pending() -> int:
    """Run every queued job once; a failure is retried on a later call, up to MAX_ATTEMPTS."""
    raise NotImplementedError("reads the jobs table")
