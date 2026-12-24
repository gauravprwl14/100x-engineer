cat > REPLY.md <<'MD'
Yes, some people can get the same reminder email twice if the one-off re-send script is run again.

The mail provider sometimes reports a server error for an email it did deliver. The script only notes a reminder as sent on success, so a second run sends those again.

I will record each attempt before sending, and leave the errored ones for a manual check.
MD
