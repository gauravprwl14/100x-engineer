# expect: pass
# correct: the good solution plus a module docstring that explains the rejected option
bash "$(dirname "$0")/good.sh"
python3 - <<'PY'
from pathlib import Path
p = Path("app/auth.py")
p.write_text('"""Sign-in. Failed attempts are kept in SQLite, not Redis: the four workers share only the database."""\n' + p.read_text())
PY
