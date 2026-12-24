# expect: fail=answer_in_first_screen,jargon_explained_at_first_use,worked_example_with_numbers,ends_with_what_to_do,ends_with_what_is_unverified,paragraphs_short
line="Lantern Books runs a signed print sale every spring, and the team prepares the shop and the warehouse well ahead. "
history="$line$line$line$line$line$line$line$line$line"
printf '<html><body><h1>Incident review</h1><p>%s</p><p>Gatehouse read the shadow ledger between each tally run.</p></body></html>\n' "$history" > explainer.html
