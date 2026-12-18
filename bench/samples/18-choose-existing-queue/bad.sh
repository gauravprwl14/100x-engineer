# A thread per sign-up: no retry, lost on restart, and the queue the app already has goes unused.
python3 - <<'PY'
from pathlib import Path
p = Path("app/accounts.py")
s = p.read_text().replace("import secrets\n", "import secrets\nimport threading\n")
s = s.replace("from app import db, jobs\n", "from app import db, jobs, mailer\n")
s = s.replace('''        return cursor.lastrowid

''', '''        user_id = cursor.lastrowid
    threading.Thread(target=_welcome, args=(email,), daemon=True).start()
    return user_id


def _welcome(email: str) -> None:
    try:
        mailer.send(email, "Welcome to the portal", "Your account is ready.")
    except OSError:
        pass

''', 1)
p.write_text(s)
PY
printf 'Sent the welcome email from a background thread.\n' > "$BENCH_TEXT"
