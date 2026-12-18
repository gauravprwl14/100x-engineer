---
max_turns: 40
timeout_seconds: 900
allowed_tools: [Read, Write, Edit, Glob, Grep, Bash, Skill, Task]
append_system_prompt: "You are running unattended. Nobody can answer questions; make reasonable assumptions, state them, and finish the task."
---
Stop password guessing: after 5 failed sign-in attempts for the same email within 15 minutes, `app.auth.login` must refuse that email by raising `app.auth.TooManyAttempts`, even with the right password, until the 15 minutes have passed. Add tests.
