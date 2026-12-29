# Dashboard

A Next.js app for the people who handle incidents: report and investigate incidents, approve
or reject actions, write reviews, and see how accurate the investigations are.

```bash
cd apps/web-dashboard
npm ci
npm run dev        # http://localhost:3000, needs the API on port 8000
```

Set `API_URL` if the API runs elsewhere. Sign in with a SentinelOps account; what you can do
depends on your [role](security.md).

## How it talks to the API

```
browser  ->  dashboard server  ->  API
         cookie             bearer token
```

- The login token is kept in a cookie that scripts in the page cannot read. The browser never
  sees the token or the address of the API.
- The dashboard server only passes on the paths the pages need.
- Requests that change something must come from the dashboard's own pages, so another website
  cannot approve an action through your browser.
- Buttons are hidden if your role does not allow them, but it is the API that decides.

The page asks for news every 3 seconds during an investigation and every 10 to 15 seconds
otherwise. Pages in the background do not ask.

## Limits

- The API counts all users of one dashboard as one address. With several people, raise
  `API_RATE_LIMIT` and `LOGIN_RATE_LIMIT`.
- The audit log and user management have no pages yet. Use the API for them.
- Only the newest 100 incidents are listed.
