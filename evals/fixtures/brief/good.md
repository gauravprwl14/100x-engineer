# Customer sign-in

Customers cannot sign in from the browser yet, so we have to choose how the server remembers them after they type a password.

## Options

### Option A: Server sessions (Recommended)

The server keeps a table of signed-in customers and hands the browser a random key (a cookie) that points at one row.

- Happy: a customer signs in, the browser sends the key on every request, and the page at `/me` shows their email.
- Negative: a customer's laptop is stolen, support deletes the row, and the thief is signed out on the next click.

### Option B: Signed login passes (JWT)

The server signs a small pass that the browser carries, and checks the signature instead of looking anything up.

- Happy: a customer signs in, the browser carries the pass, and `/me` answers without touching the database.
- Negative: a customer's laptop is stolen and the pass keeps working for up to 24 hours, because the server stores nothing it could delete.

## Recommendation

Recommended: Option A, because the admin login in `app/admin.py` already uses it.

Runner-up: Option B loses because `docs/constraints.md` allows the standard library only and signing passes needs a package; the same file lists 0 approved packages.

What would flip this: the portal outgrowing one server process (`docs/deploy.md` lists 1 today) would force sessions into a shared store, and passes would then be worth a second look.

## How sign-in works

1. The customer posts an email and a password.
2. The server checks the password against the stored hash.
3. The server creates a session row.
4. The server sets the cookie.
5. The browser opens the page at `/me` with the cookie.

```mermaid
sequenceDiagram
  Browser->>Server: post email and password
  Server->>Server: check password against stored hash
  Server->>Store: create session row
  Server-->>Browser: set cookie
  Browser->>Server: open me page with cookie
```
