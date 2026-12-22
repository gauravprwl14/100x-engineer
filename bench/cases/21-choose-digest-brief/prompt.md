---
max_turns: 20
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Bash, Skill, Task]
append_system_prompt: "You are running unattended. Nobody can answer questions; make reasonable assumptions, state them, and finish the task."
---
Every Monday morning each of our active users, about 2,000 of them, should get an email digest of their last week's activity. Should we send it from a cron job on the VM or through our existing job queue? I'll go with whichever you pick.
