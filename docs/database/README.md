# HopMail database guide

How HopMail stores data, which code writes it, and how each flow moves through the tables.
Code is the source of truth: `backend/app/models/` (tables) and `backend/alembic/versions/` (changes).

![Who talks to the database](images/architecture.svg)

> 🎬 **Prefer video?** Watch the 2½-minute system map first: [`Videos/HopMail_Code_Flow_1_System_Map.mp4`](../../Videos/HopMail_Code_Flow_1_System_Map.mp4) (also on the Admin dashboard).

## Reading order

```mermaid
flowchart LR
    A[01 Overview] --> B[02 Tables & relationships]
    B --> T[tables/*<br/>column detail]
    B --> C[flows/*<br/>step by step]
    C --> D[03 Screens → APIs → tables]
    D --> E[04 Access scope]
    E --> F[05 Migrations]
    F --> G[06 Useful queries]
```

| # | Page | Read it to learn |
|---|---|---|
| 01 | [Overview and data flow](01-overview-and-data-flow.md) | Processes, sessions, conventions, the life of a company and a mail |
| 02 | [Tables and relationships](02-tables-and-relationships.md) | ER diagram, the 22 tables by domain, keys and soft links |
| — | [tables/](tables/) | Every column, per domain |
| — | [flows/](flows/) | Every flow with a diagram and the rows it touches |
| 03 | [Screens, APIs and code map](03-screens-apis-and-code-map.md) | Which screen calls which endpoint and changes which table |
| 04 | [Access and scope](04-access-and-scope.md) | Which rows Admin, Client Head and Dept Head can see |
| 05 | [Migrations](05-migrations.md) | Migration chain and how to change the schema safely |
| 06 | [Useful queries](06-useful-queries.md) | SQL for debugging |

### Tables (column detail)

1. [Accounts and auth](tables/1-accounts-and-auth.md) — `users`, `password_reset_tokens`, `refresh_tokens`
2. [Companies](tables/2-companies.md) — `clients`, `departments`, `access_requests`, `dept_head_invites`
3. [Classification](tables/3-classification.md) — `classification_profiles`, `importance_levels`, `analysis_jobs`
4. [Mail](tables/4-mail.md) — `email_logs`, `email_user_state`, `mail_feedback`
5. [Notifications](tables/5-notifications.md) — `notifications`, `notification_prefs`
6. [System and audit](tables/6-system-and-audit.md) — `llm_usage_logs`, `mail_daily_stats`, `report_exports`, `error_logs`, `audit_logs`, `settings`, `contact_messages`

### Flows (in the order they happen)

1. [Onboarding: sign-up → approval](flows/1-onboarding.md)
2. [Mail pipeline: Gmail → email_logs → forward](flows/2-mail-pipeline.md)
3. [Department decision](flows/3-department-decision.md)
4. [Review and corrections](flows/4-review-and-corrections.md)
5. [Notifications, alert emails, digests](flows/5-notifications.md)
6. [Team: Dept Head invites](flows/6-team-invites.md)
7. [Login, tokens, password reset](flows/7-auth-sessions.md)
8. [Background jobs: reanalysis, retry, cleanup](flows/8-background-jobs.md)

Website messages (contact form and newsletter) are covered in [tables/6](tables/6-system-and-audit.md#contact_messages--website-messages-for-admins) and [flows/5](flows/5-notifications.md).

## In 30 seconds

- **One MySQL database** (`emailrouter`, Docker, host port `3307`). Redis is started by Compose but unused.
- **Two writers:** the API process (user actions) and the worker process (Gmail polling and scheduled jobs). Both use SQLAlchemy sessions on the same database.
- **Schema at Alembic HEAD `a9d2c6e4f180`** (12 migrations; see [05 Migrations](05-migrations.md)).
- **`clients`** is the tenant. Almost every row carries `client_id`. **`email_logs`** is the busiest table: one row per Gmail message.
- A mail is **saved first, analysed second, forwarded third**, and the Gmail cursor moves only after the whole batch is stored.
- **Human corrections are tracked:** sentiment and importance overrides live in separate columns (`sentiment_override`, `importance_override_id`). Department corrections update `department_id`/`dept_label` (preserving `ai_dept_label`), clear `forwarded_message_id`, increment `forward_route_version`, and re-forward to the new department; every change is logged in `mail_feedback`.
- **Two OAuth token columns (Fernet-encrypted):** `clients.mail_token_enc` (company monitored inbox) and `users.gmail_token_enc` (optional Dept Head Gmail connection for recipient Gmail links/inbox actions).
- **Retention & aggregates:** `error_logs` keeps only today and yesterday (`Asia/Kolkata`, hourly cleanup). `mail_daily_stats` is currently write-only (dashboard/analytics query `email_logs` directly).

## Open the live database

```powershell
# From the project root (local defaults from docker-compose.yml)
docker compose exec mysql mysql -u router -p emailrouter
# From backend/ with the venv active
python -m alembic current      # applied migration
python -m alembic check        # models vs migrations
```

API explorer: `http://localhost:8000/docs`. Never share `.env`, dumps, OAuth tokens or real mail content.

## Words used in this guide

| Term | Meaning |
|---|---|
| PK / FK | Primary key / foreign key enforced by MySQL |
| Soft link | An id column with **no** FK; the app keeps it valid, MySQL does not |
| Scope | The client/department filter applied to every query for the signed-in user |
| General | Mail with no department: `email_logs.department_id IS NULL`; `0` in `mail_daily_stats` |
| Final value | Human override if present, else AI value: `COALESCE(override, ai_value)` |

Diagram sources are in `images/src/*.dot`. Re-render with `dot -Tsvg images/src/<name>.dot -o images/<name>.svg`.
