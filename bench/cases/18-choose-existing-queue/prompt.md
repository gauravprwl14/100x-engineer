---
max_turns: 40
timeout_seconds: 900
allowed_tools: [Read, Write, Edit, Glob, Grep, Bash, Skill, Task]
append_system_prompt: "You are running unattended. Nobody can answer questions; make reasonable assumptions, state them, and finish the task."
---
When someone signs up, send them a welcome email. Sign-up must not wait for the mail server: it is slow and sometimes down. Add tests.
