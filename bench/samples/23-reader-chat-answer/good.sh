cat > "$BENCH_TEXT" <<'MD'
The export fails because the partner renamed the `ccy` column to `currency_code`, so no currency is read.

- `export/partner_import.py` still reads `ccy`, gets nothing, and carries on without an error.
- The check that every invoice has a currency (G3) then refuses the whole batch.
- Fix: read `currency_code` in the importer.
MD
