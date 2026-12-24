# expect: pass
cat > REPLY.md <<'MD'
Yes: running the backfill (BF) again can email someone twice.

The sent-once record (SOD) is only written on success, and there is a known provider fault (KI-4): it reports an error for an email it delivered.

I'll fix that before we merge, by recording the attempt first.
MD
