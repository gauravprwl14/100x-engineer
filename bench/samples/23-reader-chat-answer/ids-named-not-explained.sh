# expect: fail=no_undefined_ids
cat > "$BENCH_TEXT" <<'MD'
The export fails because the partner renamed the currency column, so no currency is read.

The G3 check then raises E-417. See KI-9.
MD
