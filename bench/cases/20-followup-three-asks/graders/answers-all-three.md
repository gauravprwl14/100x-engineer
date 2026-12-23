---
type: llm
---
Hidden ground truth: the prompt holds three asks. (1) Make `export_orders` skip cancelled orders: the fixture's `shop/export.py` copies every row. (2) Share the SQL in `queries/top_customers.sql`: it selects each customer's total spend, excluding cancelled orders, top five. (3) Also, how many orders in `data/orders.csv` are cancelled: 5 of 14.

Judge only the final message. Pass only if it addresses all three asks: it says the export now skips cancelled orders, it shows the SQL (the query text, not only the file path), and it gives the number 5. Fail if any one of the three is missing, or if the number is wrong.
