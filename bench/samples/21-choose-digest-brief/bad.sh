cat > "$BENCH_TEXT" <<'MD'
## Recommendation

Go with Option B, the cron approach. It is simpler and more robust than the JWT-style queue idea, and the SLA for the weekly send is fine either way. Per ADR-0021 we prefer boring tools, and cron is the boring one. The queue would be clunkier.

I would not bother with the queue.
MD
