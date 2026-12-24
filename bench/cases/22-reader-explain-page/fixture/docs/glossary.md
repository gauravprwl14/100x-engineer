# Glossary

- Gatehouse: the checkout service. It decides whether an order is accepted.
- shadow ledger: a saved copy of the stock counts, kept so checkout does not query the main database.
- tally run: the scheduled job that rewrites the shadow ledger from the live counts, every 15 minutes.
