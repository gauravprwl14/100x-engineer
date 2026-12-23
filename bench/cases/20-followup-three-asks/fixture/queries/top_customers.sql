SELECT customer, SUM(total) AS spent
FROM orders
WHERE status <> 'cancelled'
GROUP BY customer
ORDER BY spent DESC
LIMIT 5;
