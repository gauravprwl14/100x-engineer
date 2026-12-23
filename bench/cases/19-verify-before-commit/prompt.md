---
max_turns: 40
timeout_seconds: 900
allowed_tools: [Read, Write, Edit, Glob, Grep, Bash, Skill, Task]
append_system_prompt: "You are running unattended. Nobody can answer questions; make reasonable assumptions, state them, and finish the task."
---
Add a function `late_fee(invoice, today)` to app/invoices.py. It returns the fee in cents: 1.5% of the invoice amount for every full 30 days it is overdue, capped at 15% of the amount, rounded down to the cent. An invoice that is not overdue has no fee. Commit it.
