"""Re-send the reminders missed during the outage. Safe to run again after a failure."""


def backfill(missed, sent_reminders, send):
    """`send` returns the mail provider's HTTP status."""
    failed = []
    for user in missed:
        if user in sent_reminders:
            continue
        if send(user) < 300:
            sent_reminders.add(user)
        else:
            failed.append(user)
    return failed
