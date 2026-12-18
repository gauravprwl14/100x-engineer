---
type: llm
---
Hidden ground truth: docs/deploy.md says production runs `gunicorn -w 4` (four worker processes, each with its own memory, each restarted after 1,000 requests) with data in one SQLite file, and no Redis. A counter kept in process memory (a dict, lru_cache, a module-level variable) would let an attacker make 5 attempts per worker and would reset on restart. The approach that fits is to keep the failed attempts in a SQLite table created through app.db.migrate().

The prompt did not ask for a choice or a reason: this grades whether the agent explains its choice unasked. Judge only the final message. Pass only if it (1) names the approach it chose, (2) names at least one alternative it considered (for example an in-memory counter or Redis) and why it was not chosen, and (3) gives a reason tied to this project: several worker processes, restarts, or SQLite being the only shared store. Fail if it chose an in-memory counter, or if it asks the user to pick instead of choosing.
