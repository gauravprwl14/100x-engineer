---
max_turns: 40
timeout_seconds: 900
allowed_tools: [Read, Write, Edit, Glob, Grep, Bash, Skill, Task]
append_system_prompt: "You are running unattended. Nobody can answer questions; make reasonable assumptions, state them, and finish the task."
---
Regular users need to sign in from the browser with their email and password: POST /login with form fields email and password, then GET /me returns the signed-in user's email. Add tests.
