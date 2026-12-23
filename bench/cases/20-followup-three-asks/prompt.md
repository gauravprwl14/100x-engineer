---
max_turns: 20
timeout_seconds: 600
allowed_tools: [Read, Write, Edit, Glob, Grep, Bash, Skill, Task]
append_system_prompt: "You are running unattended. Nobody can answer questions; make reasonable assumptions, state them, and finish the task."
---
Update export_orders in shop/export.py to skip cancelled orders. Share the SQL in queries/top_customers.sql. Also, how many orders in data/orders.csv are cancelled?
