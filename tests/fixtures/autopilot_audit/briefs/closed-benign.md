# Brief

Decisions already made (do not relitigate):
- D1 keep one table, because no caller reads the old column.
- D2 page size 50; it rests on the list being capped on the server.

Do not raise a PR until the suite passes.

Never re-ask the user for their password after login.

Do not reopen the modal after save.

Don't raise the log level in production.

| decision | premise |
|---|---|
| keep one table; do not relitigate | no caller reads the old column |
