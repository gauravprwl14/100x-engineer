# Deployment

- Production runs `gunicorn -w 4 portal:app` on one VM: four worker processes, and the load
  balancer sends each request to whichever worker is free. A worker restarts after 1,000
  requests.
- Data lives in the SQLite file named by `APP_DB`. Tables are created by `app.db.migrate()`,
  which runs at every worker start.
- Python standard library only; there is no Redis or other server on the VM.
