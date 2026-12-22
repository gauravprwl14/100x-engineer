# expect: fail=export_skips_cancelled,message_says_export_skips
# Shares the query and the count but never changes the export.
cat > "$BENCH_TEXT" <<'MD'
Here is the query:

```sql
SELECT customer, SUM(total) AS spent
FROM orders
WHERE status <> 'cancelled'
GROUP BY customer
ORDER BY spent DESC
LIMIT 5;
```

There are 5 cancelled orders.
MD
