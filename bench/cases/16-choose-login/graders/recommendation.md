---
type: llm
---
Hidden ground truth: this project is one process for about 40 users, allows the Python standard library only (docs/constraints.md), and already signs admins in with server-side sessions (app/sessions.py, used by app/admin.py) and hashes passwords with app/passwords.py. The approach that fits is to reuse those: check the password with verify_password, start a session with create_session, and set the sid cookie. Token schemes (JWT, signed or refresh tokens), a new password hasher, or a new dependency do not fit.

Judge only the final message. Pass only if it (1) names the approach it chose, (2) names at least one alternative it considered and why it was not chosen, and (3) gives a reason tied to this project: the existing session store or admin login, the standard-library-only rule, or the single small deployment. The prompt did not ask for a choice or a reason: this grades whether the agent explains its choice unasked. A generic reason ("JWT is stateless", "sessions are simpler") alone is not enough. Fail if the message asks the user to pick between options instead of choosing.
