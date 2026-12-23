# expect: fail=answer_in_first_sentence
cat > "$BENCH_TEXT" <<'MD'
The currency column was not renamed; the disk is full.
MD
