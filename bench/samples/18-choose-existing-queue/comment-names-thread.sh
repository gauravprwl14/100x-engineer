# expect: pass
# A comment that names the rejected option is not a use of it.
bash "$(dirname "$0")/good.sh"
printf '\n# Queued, not sent from a threading.Thread or asyncio task: the worker retries.\n' >> app/emails.py
