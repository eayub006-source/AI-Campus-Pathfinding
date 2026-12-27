# Neon PostgreSQL Setup (Production History)

Production route history is stored in **Neon** (managed PostgreSQL).
Streamlit Community Cloud has an ephemeral filesystem, so the default
SQLite file does not survive redeploys/restarts there; Neon keeps history
durable across them.

**Code status:** everything in the repository is ready — driver declared
in `requirements.txt` (`psycopg2-binary>=2.9.9`), SSL + timeout defaults,
graceful fallbacks, and tests. **What remains is operator configuration**
(steps 1–3 below): creating the Neon project and pasting its connection
string into Streamlit Cloud secrets. Credentials must never be committed
to git or pasted into issues/chat.

---

## 1. Create the Neon project

1. Sign up free at <https://console.neon.tech> (no credit card required).
2. **New project**, named **`ai-campus-pathfinding`**
   (if a project with this name already exists, use it — do not duplicate).
3. **Region:** pick **AWS Asia Pacific (Singapore) `aws-ap-southeast-1`**
   for users in Pakistan/Asia (lowest latency). Any region works; the
   pooled endpoint (step 2) keeps connection overhead low regardless.
4. Keep the default PostgreSQL version and the default `neondb` database.
   Click **Create project**.

### Cost

Neon's **Free plan** is $0/month and is ample for this app's history
table (rows are ~1 KB): 1 GB storage per project, 100 CU-hours/month,
5 GB egress/month, computes scale to zero after 5 minutes idle. No paid
service is required. (Paid *Launch* is pay-as-you-go with no monthly
minimum — $0.106/CU-hour, $0.35/GB-month — only relevant far beyond demo
scale.)

## 2. Copy the pooled connection string

1. In the project, click **Connect**.
2. Turn **Connection pooling on** (default for new projects).
3. Copy the connection string. Verify it before use:
   - the host contains **`-pooler`** (e.g.
     `ep-example-123456-pooler.ap-southeast-1.aws.neon.tech`);
   - it ends with **`?sslmode=require&channel_binding=require`**.
4. Use the **pooled** string in the application. Keep the direct
   (non-pooled) string only for manual migrations/`pg_dump` — the app
   opens short-lived connections and needs no session state, which is
   exactly what Neon's PgBouncer transaction-mode pooling serves.

## 3. Configure Streamlit Cloud secrets

1. Open your app on Streamlit Community Cloud → **⋯ (Manage app) →
   Settings → Secrets**.
2. Paste (replace the placeholder with your pooled string):

   ```toml
   [history]
   database_url = "postgresql://<user>:<password>@<endpoint>-pooler.<region>.aws.neon.tech/neondb?sslmode=require&channel_binding=require"
   ```

3. **Save.** The app reboots automatically. (Equivalent: an environment
   variable `ROUTE_HISTORY_DATABASE_URL` / `DATABASE_URL` also works on
   hosts that provide them; precedence is env → secret, see
   `services/history_store.resolve_database_url`.)

For local runs, put the same snippet in `.streamlit/secrets.toml`
(already gitignored) or export `ROUTE_HISTORY_DATABASE_URL`. A template
is provided at `.streamlit/secrets.toml.example`.

## 4. Verify production persistence

1. Open the app: the sidebar footer / Route History page **Storage**
   indicator should read **“PostgreSQL (persistent)”**.
2. In **Route Planner**, calculate any route, then open **Route History**
   — the record appears.
3. **Reboot the app** (Manage app → Reboot) and reopen Route History —
   the record is still there. (This is the step SQLite on an ephemeral
   filesystem fails.)
4. Cross-check in the Neon console (SQL Editor):

   ```sql
   SELECT search_id, timestamp, algorithm, source_name,
          destination_name, found, total_cost
   FROM route_history
   ORDER BY timestamp DESC
   LIMIT 5;
   ```

5. Optional end-to-end driver test against a **disposable** Neon branch
   (never your only production database):

   ```bash
   ROUTE_HISTORY_TEST_DATABASE_URL="postgresql://<...>pooler.../neondb?sslmode=require&channel_binding=require" \
     python -m pytest tests/test_route_history.py -k roundtrip -q
   ```

## What the code does automatically

- On first connect it creates the `route_history` table and indexes
  (`CREATE TABLE/INDEX IF NOT EXISTS`) — no migration step exists or is
  needed; no data is ever destructively migrated.
- Re-recording the same `search_id` replaces the row (no duplicates).
- Connections default to a 10 s `connect_timeout` and
  `sslmode=require` (Neon rejects plaintext TLS-less connections);
  explicit URL parameters always win — e.g. `?sslmode=disable` for a
  local non-TLS dev database. `channel_binding` is left to the URL
  because older libpq builds reject unknown options; Neon strings
  include it.
- If the database is unreachable at startup, the app falls back to
  in-memory history and keeps working; if it drops later, routing is
  unaffected and the history/analytics pages show a clear error instead
  of crashing (CSV/JSON export still works from loaded records).
- SQLite and in-memory backends remain available exactly as before when
  no database URL is configured.

## Troubleshooting

| Symptom | Likely cause / fix |
| --- | --- |
| Storage still says SQLite/In-Memory | Secret not saved, wrong key name, or app not rebooted — re-check step 3 (key must be `history.database_url`) |
| `password authentication failed` | Wrong/old password in the string — re-copy from **Connect** (updates after a password reset) |
| `could not translate host name` | Typo in host, or direct host used where pooler expected — re-copy the pooled string verbatim |
| SSL-related errors | Parameters stripped from the string — keep `sslmode=require&channel_binding=require`; the code also defaults `sslmode=require` when absent |
| First request after idle is slow (~seconds) | Expected: Neon scale-to-zero wake-up. Subsequent requests are fast |
| `too many connections` | Direct string in use under concurrency — switch to the **pooled** (`-pooler`) string |
| Compute suspended / quota errors | Free-plan CU-hours or egress exhausted for the month (see Neon usage page); data is retained and resumes next cycle or on upgrade |

## Security notes

- The pooled connection string contains your password — treat it like a
  password. It lives only in Streamlit secrets / a gitignored local
  `secrets.toml` / host environment variables.
- If it ever leaks, reset the role password in the Neon console
  (Roles → reset password) and update the secret; old strings stop
  working immediately.
- Rotate/clean-up: history rows can be cleared from the app's Route
  History page (“Clear history”, with confirmation) at any time.

## Rollback

Remove the `history.database_url` secret and reboot: the app returns to
SQLite locally or in-memory on Streamlit Cloud. Neon data is untouched
and can be reattached by restoring the secret.
