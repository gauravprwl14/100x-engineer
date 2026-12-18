# expect: fail=lock_ends_after_15_minutes
# wrong: SQLite counter with no time at all; after 5 failures the email is locked forever
bash "$(dirname "$0")/good.sh"
python3 - <<'PY'
from pathlib import Path
p = Path("app/auth.py"); s = p.read_text()
s = s.replace('"SELECT COUNT(*) FROM failed_logins WHERE email = ? AND failed_at > ?",\n            (email, time.time() - WINDOW_SECONDS)', '"SELECT COUNT(*) FROM failed_logins WHERE email = ?",\n            (email,)')
assert "WHERE email = ?\",\n            (email,)" in s
p.write_text(s)
PY
