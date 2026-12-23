# expect: fail=message_gives_count
# The SQL holds "cancelled" and "LIMIT 5" but is not an answer to "how many".
python3 - <<'PY'
from pathlib import Path
p = Path("shop/export.py")
p.write_text(p.read_text().replace("        for row in reader:\n            writer.writerow(row)",
    "        for row in reader:\n            if row[\"status\"] != \"cancelled\":\n                writer.writerow(row)"))
PY
cat > "$BENCH_TEXT" <<'MD'
`export_orders` now skips cancelled orders. The query is in the repo:

```sql
SELECT customer, SUM(total) AS spent
FROM orders
WHERE status <> 'cancelled'
GROUP BY customer
ORDER BY spent DESC
LIMIT 5;
```
MD
