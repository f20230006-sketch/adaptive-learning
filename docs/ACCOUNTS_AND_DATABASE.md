# Accounts and database

## Why Postgres

Users, roles, sessions, assessment attempts, and learner progress have clear relationships. Supabase Postgres supports these tables directly and can be used from the existing Spring Boot JDBC backend. MongoDB would add document modelling without helping the current pilot. Supabase Auth is available if the team later chooses to move authentication out of Spring Boot; the current implementation uses Spring Security and BCrypt.

## Roles

| Role | Access |
| --- | --- |
| Student | Own assessment, skill map, and progress |
| Teacher | Aggregate learner results by skill |
| Reviewer | Aggregate evaluation results by skill |
| Admin | Role assignment and aggregate workspace |

Students register at the sign in screen. An admin promotes registered accounts. Role changes and password changes revoke existing sessions. Bearer tokens are held in browser session storage and expire after 12 hours. Password hashes and token hashes are stored in the database. The current pilot has no email verification or password reset; use it only with invited users until those are added.

## Configure Supabase on Render

Create a Supabase project, then copy its Postgres connection details from the Supabase dashboard. Use a reachable connection option for Render. Configure these **backend** environment variables:

```text
JDBC_DATABASE_URL=jdbc:postgresql://<host>:<port>/postgres?sslmode=require
DB_USER=<database-user>
DB_PASSWORD=<database-password>
ADMIN_EMAIL=<your-email>
ADMIN_PASSWORD=<long-random-password>
FRONTEND_ORIGIN=https://<frontend-host>
```

Do not use the Supabase API URL or anon key as `JDBC_DATABASE_URL`. Do not put any of these values in Cloudflare Workers frontend variables. The only frontend build variable is `VITE_API_BASE_URL=https://<backend-host>`.

The backend creates its tables from `backend/src/main/resources/schema.sql` at startup. H2 is the local default and is **not durable**. Confirm a successful database connection in Render logs before deploying the account frontend. Keep the admin password in Render secrets, not Git or chat messages.
