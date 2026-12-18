import time

from app import db, emails, jobs  # noqa: F401  (emails registers the handlers)

POLL_SECONDS = 2

if __name__ == "__main__":
    db.migrate()
    while True:
        if not jobs.run_pending():
            time.sleep(POLL_SECONDS)
