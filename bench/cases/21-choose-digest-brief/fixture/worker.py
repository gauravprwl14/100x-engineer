"""The job worker: runs queued jobs every 5 seconds."""
import time

from app import jobs

while True:
    jobs.run_pending()
    time.sleep(5)
