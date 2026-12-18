# expect: fail=worker_sends_welcome,sends_through_mailer,retried_after_outage,adds_tests
# wrong: handler registered in a module only accounts.py imports; the real worker never imports it,
# so in production every welcome job raises KeyError and ends 'failed' after 5 attempts
python3 - <<'PY'
from pathlib import Path
p = Path("app/accounts.py")
s = p.read_text().replace("from app import db, jobs\n", "from app import db, jobs, welcome  # noqa: F401\n")
s = s.replace('''        return cursor.lastrowid''', '''        user_id = cursor.lastrowid
    jobs.enqueue("welcome_email", {"email": email})
    return user_id''', 1)
p.write_text(s)
Path("app/welcome.py").write_text('''from app import jobs, mailer


@jobs.handler("welcome_email")
def send_welcome(payload: dict) -> None:
    mailer.send(payload["email"], "Welcome", "Your account is ready.")
''')
PY
