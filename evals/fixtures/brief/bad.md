# Customer sign-in

Per ADR-0021 we go with Option B and a SID cookie. The JWT route was dropped earlier and nobody needs to revisit it.

## Options

### Option A: Server sessions (Recommended)

Sessions are stored server side.

- Happy: a customer signs in and `/me` shows their email.

### Option B: Signed passes (Recommended)

Passes are signed by the server.

- Negative: a stolen pass works until it expires.

## Recommendation

Runner-up: Option A loses because it is clunkier and more fragile.

## How sign-in works

1. The customer posts an email and a password.
2. The server checks the password against the stored hash.
3. The server creates a session row.
4. The server sets the cookie.

```mermaid
flowchart LR
  Browser --> Server
  Server --> Store
```
