# expect: fail=answer_in_first_sentence,no_undefined_ids,no_wall_paragraph
cat > "$BENCH_TEXT" <<'MD'
I looked through the logs, the runbook and the code to work out what is going on with the nightly job. It is aborting with E-417 because G3 is tripping on every row, which is the KI-9 behaviour that has been seen before, and the upshot is that the batch never goes out until somebody changes the importer so that it lines up with what the partner now sends us each night in their file.
MD
