# Deployment

- One VM runs two systemd units: the web app (`gunicorn -w 2 portal:app`) and the job
  worker (`python3 worker.py`), which calls `jobs.run_pending()` every 5 seconds.
- Failed jobs are retried by the worker, up to `MAX_ATTEMPTS` in `app/jobs.py`.
- The VM has cron (`/etc/cron.d/`). No cron entry exists today and nobody watches the
  cron log; the worker's output goes to the systemd journal, which is alerted on.
- The only shared store is the SQLite file named by `APP_DB`.
