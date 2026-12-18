# Deployment

- One VM runs two systemd units: the web app (`gunicorn -w 2 portal:app`) and the job
  worker (`python3 worker.py`).
- The only shared store is the SQLite file named by `APP_DB`; tables are created by
  `app.db.migrate()`.
- Python standard library only; there is no Redis or message broker on the VM.
