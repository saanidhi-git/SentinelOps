# Security

Sign in with `POST /auth/login`, then send `Authorization: Bearer <token>`.

| Role | Read incidents | Send alerts | Change status | Approve actions | Audit log | Manage users |
|---|---|---|---|---|---|---|
| viewer | yes | | | | | |
| operator | yes | yes | yes | low and medium risk | | |
| service | | yes | | | | |
| admin | yes | yes | yes | all | yes | yes |

- Passwords are stored as salted scrypt hashes.
- Users are looked up on every request, so disabling an account works immediately.
- Logins, new users, new incidents, status changes and every
  decision about an action are written to the audit log.

## Known limits

- Rate limits are counted per API process and per direct client address. Behind a
  proxy, every user shares the proxy's address.
- Tokens cannot be revoked one by one; disable the user instead.
- There is no long-lived key for alert senders yet. They sign in like everyone else.
