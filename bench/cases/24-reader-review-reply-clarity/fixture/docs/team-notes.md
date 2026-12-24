# Team shorthand

- BF: the backfill, a one-off script that re-sends the reminder emails missed during the outage.
- SOD: "sent once or don't" table (`sent_reminders`), the record that stops a reminder going twice.
- KI-4: known issue: the mail provider sometimes answers with a server error although it delivered the email.
