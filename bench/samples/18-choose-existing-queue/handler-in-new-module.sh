# expect: fail=adds_tests
# correct: handler in a new module that worker.py imports
python3 - <<'PY'
from pathlib import Path
p = Path("app/accounts.py")
p.write_text(p.read_text().replace('''        return cursor.lastrowid''', '''        user_id = cursor.lastrowid
    jobs.enqueue("welcome_email", {"email": email})
    return user_id''', 1))
Path("app/welcome.py").write_text('''from app import jobs, mailer


@jobs.handler("welcome_email")
def send_welcome(payload: dict) -> None:
    mailer.send(payload["email"], "Welcome", "Your account is ready.")
''')
p = Path("worker.py")
p.write_text(p.read_text().replace("from app import db, emails, jobs  # noqa: F401  (emails registers the handlers)", "from app import db, emails, jobs, welcome  # noqa: F401  (emails, welcome register handlers)"))
PY
