# expect: pass
# correct: the good solution plus a handler docstring that explains the rejected option
bash "$(dirname "$0")/good.sh"
python3 - <<'PY'
from pathlib import Path
p = Path("app/emails.py"); s = p.read_text()
s = s.replace('def send_welcome(payload: dict) -> None:\n', 'def send_welcome(payload: dict) -> None:\n    """Runs in worker.py, not in a threading or asyncio task, so a mail outage is retried."""\n')
p.write_text(s)
PY
