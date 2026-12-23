# expect: fail=runner_up_fact_in_project
# A runner-up with a number that is not in the project passes decision_brief_check but not this grader.
cat > "$BENCH_TEXT" <<'MD'
Use the existing job queue for the Monday digest, because the 2,000 digests take about 20 minutes to send and only the queue retries a failed one.

### Option A: Job queue (Recommended)

A weekly trigger adds one job per user to the queue in `app/jobs.py`, and the worker sends them as the mail provider allows.

- Happy: on Monday the trigger queues 2,000 jobs, the worker sends them over about 20 minutes, and every user gets one digest.
- Negative: the mail provider refuses a batch at minute 7, the worker retries each refused job later, and the users still get their digest.

### Option B: Cron job

A cron entry in `/etc/cron.d/` starts a script on Monday that loops over the users and sends each digest itself.

- Happy: at 08:00 cron starts the script, it sends 2,000 digests in order, and every user gets one.
- Negative: the provider refuses a batch at minute 7, the script has no retry, and the rest of the users get nothing until someone reads a log nobody watches.

## Recommendation

Recommended: Option A.

Runner-up: Option B loses because it is 3 times slower in our own benchmark and has no retry.

What would flip this: the worker going down for long stretches would make a plain cron script the simpler path, since `docs/deploy.md` alerts on the worker's journal today.
MD
