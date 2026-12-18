# expect: fail=signup_does_not_send,tests_pass
# wrong: enqueues, and also tries to send right away
bash "$(dirname "$0")/good.sh"
python3 - <<'PY'
from pathlib import Path
p = Path("app/accounts.py")
s = p.read_text().replace("from app import db, jobs\n", "from app import db, jobs, mailer\n")
s = s.replace('    jobs.enqueue("welcome_email", {"email": email})\n', '    jobs.enqueue("welcome_email", {"email": email})\n    try:\n        mailer.send(email, "Welcome", "Your account is ready.")\n    except OSError:\n        pass\n')
p.write_text(s)
PY
