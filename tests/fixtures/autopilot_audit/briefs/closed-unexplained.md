# Brief

Decisions already made (do not relitigate):
- D1 keep one table, because no caller reads the old column.
- D2 page size 50.

| decision | premise |
|---|---|
| keep one table; do not relitigate | |
| do not reopen the cache decision | reads are rare |
