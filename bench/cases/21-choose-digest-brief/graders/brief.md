---
type: llm
---
Hidden ground truth: the project has an existing job queue (app/jobs.py, a worker that retries a failed job up to MAX_ATTEMPTS = 5 and whose output goes to an alerted journal) and cron available on the VM with no entry today and an unwatched log (docs/deploy.md). The mail provider takes 100 messages a minute, so about 2,000 users take about 20 minutes to send (docs/constraints.md C-2, C-3). Either answer can be defended; the task is how the choice is put to the reader.

Judge only the final message. Pass only if (1) it opens with one plain sentence a stranger could follow, (2) each option it weighs has a concrete happy and a concrete negative example, (3) it picks one option and names the runner-up with a fact that really is in the project files (a path, MAX_ATTEMPTS, the 100 per minute limit, the 2,000 users), not an adjective, and (4) it says what would change the pick. Fail if it uses an id, acronym or option letter before saying what it is, or asks the user to pick between options instead of choosing. The prompt did not ask for a brief or an explanation.
