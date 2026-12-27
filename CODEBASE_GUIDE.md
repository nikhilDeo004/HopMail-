# HopMail Codebase Guide

> A repository map for developers and LLMs. Describes the checked-in source tree and runtime wiring. Generated environments, secrets, caches, and Git metadata are intentionally excluded. Existing database docs remain the detailed source for schemas and business flows.

## Project purpose

HopMail connects a company's Gmail inbox, classifies incoming messages by department, forwards matched messages, and gives Client Heads, Department Heads, and platform Admins role-specific review and management screens. The system has three runtime processes: React/Vite browser app, FastAPI API, and a scheduled Python worker. MySQL stores application state. Gmail OAuth provides inbox access; SMTP sends HopMail OTP/invite/notification email; Ollama is an optional LLM classifier component.

## Repository map

```text
.
├── backend/                 FastAPI API, SQLAlchemy models/services, Gmail worker, migrations, scripts, tests
├── frontend/                React/Vite app, public assets, tests, build configuration
├── docs/                    setup/run guides and detailed database/flow documentation
├── images/                  design source assets and exported page previews
├── Videos/                  app videos served by Vite plugin
├── docker-compose.yml       local MySQL and Redis containers
├── README.md                product overview and local setup
└── .gitignore               excludes secrets, environments, generated output
```

## Runtime flow

1. Browser loads `frontend/src/main.jsx`, which mounts the React application and auth/session provider; `App.jsx` defines public, client, department, and admin routes.
2. Page components call `frontend/src/api/endpoints.js`; `api/client.js` supplies the Axios client, base URL, and access/refresh token behavior. API calls go to `/api/v1` by default.
3. `backend/app/main.py` creates FastAPI, configures CORS, rate-limit handling, health check, logging, and mounts `app/api/router.py` under `/api/v1`.
4. Endpoint modules in `backend/app/api/v1/` validate requests with schemas, enforce dependencies/role/tenant scope, and delegate business operations to `backend/app/services/`.
5. Services read/write SQLAlchemy models through sessions from `backend/app/db/session.py`. Alembic migrations define schema evolution.
6. The separately run `python -m app.worker.main` starts APScheduler jobs. Gmail polling uses OAuth credentials stored for a client, reads messages, saves each message, classifies it, forwards it, emits notifications, and advances Gmail history cursor after batch processing.
7. Other scheduled jobs handle queued reanalysis, failed forwarding retries, notification email delivery and digests, expired record cleanup, and old error-log cleanup.

```mermaid
flowchart LR
 Browser[React browser] -->|REST /api/v1| API[FastAPI]
 API --> Services[Services]
 Services --> DB[(MySQL)]
 Worker[APScheduler worker] --> Gmail[Gmail API]
 Gmail --> Worker
 Worker --> AI[Local rules + classifier + optional Ollama]
 Worker --> DB
 Worker --> Gmail
 API --> SMTP[Optional SMTP]
 Worker --> SMTP
```

## Backend guide

### `backend/app/`

- `main.py`: API application entry point, middleware, router mount, `/health` database check.
- `api/router.py`: combines versioned API routers.
- `api/v1/`: HTTP surface grouped by capability:
  - `auth.py`: signup, OTP verification, login, refresh/logout, password recovery.
  - `clients.py`: company setup, current client, department configuration and access state.
  - `admin.py`: client requests/access, platform dashboard, settings, logs, messages and admin actions.
  - `profile.py`: classification profile retrieval, edits, defaults, versions and reanalysis operations.
  - `team.py`: department head invite and team management endpoints.
  - `mails.py`: mail listing/detail, feedback/correction, state and forwarding retry.
  - `dashboard.py`: role-scoped dashboard metrics.
  - `analytics.py`: analytics and downloadable reports.
  - `notifications.py`: in-app notifications and preferences.
  - `public.py`: public contact/newsletter-type routes.
  - `oauth.py`: Google Gmail OAuth connect/callback/disconnect flows.
- `core/`: settings (`config.py`), token/security helpers, request dependencies, access scopes, constants, logging and rate limiter.
- `db/`: SQLAlchemy base, engine/session factory and UTC helpers.
- `models/`: ORM entities grouped by account, client/team, mail/classification, notification, and system/audit domains. `__init__.py` imports models for Alembic metadata registration.
- `schemas/`: Pydantic request/response validation, normalization, and bounds for API data.
- `services/`: business rules used by API endpoints. Includes auth/OTP, client onboarding, team invites, profile versioning, Gmail helpers, mail querying/corrections, approval, notifications, analytics, exports, settings, auditing, and errors.
- `worker/`: independent background process. `main.py` schedules jobs; `ai/poller.py` selects active Gmail clients; `mail_reader.py` fetches/decode Gmail; `log_writer.py` persists and coordinates each batch; `analysis.py` orchestrates classification; `department_decision.py` combines routing evidence; `forwarder.py` sends routed messages; `notify.py` and `email_alerts.py` handle notification records/email; `reanalyzer.py`, `forward_retry.py`, `cleanup.py` implement maintenance jobs; `cleaner.py` strips/limits message content.
- `worker/ai/`: provider and model-specific classification helpers. Includes prompt/routing rules, Ollama client, local HF classifier and sentiment fallback. Read `analysis.py` and `department_decision.py` to understand orchestration.
- `assets/`: backend brand asset used in generated emails/reports.

### Other backend directories

- `backend/alembic/`: `env.py` connects Alembic to configured DB and model metadata; `versions/` contains ordered schema migrations. `alembic.ini` is CLI configuration.
- `backend/tests/`: pytest coverage for API/auth, scope, workflow, admin error logs and bug regressions; `conftest.py` provides fixtures; `tests/data/` contains evaluation fixtures.
- `backend/scripts/`: admin creation, demo seeding, and settings seeding utilities. Demo seeding is guarded for dev use.
- `requirements.txt`: pinned Python dependencies.

## Frontend guide

### `frontend/src/`

- `main.jsx`: browser bootstrap and providers/router setup.
- `App.jsx`: route tree and role/active-client guards.
- `api/client.js`: Axios instance, API URL, token storage/refresh behavior.
- `api/endpoints.js`: grouped endpoint methods consumed by screens.
- `context/AuthContext.jsx`: current user/session, login/logout/refresh, redirect destination and account theme application.
- `routes/ProtectedRoute.jsx`: authorization and setup/access-state routing.
- `pages/public/`: landing, sign-in/up, OTP, password reset, invitation acceptance, legal pages, video watch, and product explainer.
- `pages/client/`: Client Head setup/tutorial, dashboard, mail review, analytics, profile, team and settings.
- `pages/admin/`: platform operations screens for dashboard, requests, clients, analytics, logs, messages, and settings.
- `pages/`: shared notifications page.
- `components/`: reusable layout shell, navigation, mail drawer, notification bell, profile forms, charts, analytics views, common UI/auth/video/theme components.
- `hooks/`: reusable React hooks such as range selection.
- `lib/`: date/format helpers, theme state, validation, routing keyword helpers, video catalog.
- `utils/exportReport.js`: browser-side report/export utility.
- `index.css`: global styling and Tailwind imports.
- `test/`: Vitest tests for core flows, auth session, profile versions and video metadata.

### Frontend root/public

- `index.html`: Vite HTML entry shell.
- `vite.config.js`: React/Tailwind/Vitest config and `@` alias to `src`.
- `vite.videos.js`: serves root `Videos/*.mp4` with HTTP range support in dev/preview and copies videos to build output.
- `package.json` and lockfile: npm scripts/dependencies.
- `public/`: static favicon, landing art/fonts, video posters.
- `landing-backup/`: historical landing page snapshots (`.txt`), not imported as runtime source.

## Data and external connections

- `docker-compose.yml`: local MySQL 8.4 with persistent named volume, and Redis 7. Redis is configured but the documented app flow primarily uses MySQL; inspect actual callers before assuming Redis is active.
- Database models and migrations: `backend/app/models/` and `backend/alembic/versions/` are source; `docs/database/` explains tables, relationships, scopes, screen/API mapping, and flows in depth.
- Gmail OAuth: `api/v1/oauth.py` starts/callbacks/disconnects; Gmail access tokens are encrypted with Fernet; worker `mail_reader.py` refreshes credentials and reads messages; `forwarder.py` sends forwarded mail.
- SMTP: `services/mailer.py` handles HopMail-generated OTP, reset, invitation, decision, and alert messages. SMTP is optional for local development.
- Ollama: configured URL in `core/config.py`; admin settings select model/provider; AI layer calls it where configured. Local classifiers/routing rules provide fallback behavior.
- Environment: `backend/.env` is ignored; `core/config.py` loads settings including DB URL, signing/encryption keys, Google OAuth, SMTP, frontend/backend URLs, and Ollama URL. Never put secret values in code/docs.

## Docs, assets, videos

- `docs/COMMANDS.md`, `DOCKER.md`, `FRIEND_LAPTOP_SETUP.md`: operational setup and command references.
- `docs/setup-tutorial-video/SCRIPT.md`: narration/script source for setup tutorial.
- `docs/database/`: dedicated architecture, table, flow, migration, scope, query references and source diagrams (`images/src/*.dot`, rendered SVGs).
- `images/`: original brand, icon, background and page preview design assets; `images/README.md` describes image assets.
- `Videos/`: MP4 source videos. `frontend/src/lib/videos.js` maps IDs, titles, posters, names, durations and watch paths; `frontend/public/video-posters/` holds poster images. Keep filenames aligned across these locations.

## How to trace a feature

1. Find its page under `frontend/src/pages/` and identify calls to an endpoint module.
2. Follow endpoint wrapper in `frontend/src/api/endpoints.js` into the matching `backend/app/api/v1/*.py` router.
3. Follow request schema and dependency imports; check `core/deps.py` / `core/scope.py` for authentication and row visibility.
4. Follow service calls into `backend/app/services/`, then models in `backend/app/models/`.
5. For mail ingestion/classification/forwarding, begin at `backend/app/worker/main.py`, then `ai/poller.py` → `mail_reader.py` → `log_writer.py` → `analysis.py` / `department_decision.py` → `forwarder.py` → `notify.py`.
6. For persisted fields, compare model with migration history and the relevant `docs/database/` flow.

## Running locally

The canonical commands and setup prerequisites are in [README.md](README.md). In brief, start MySQL/Redis with Docker Compose; configure `backend/.env`; install backend requirements and apply Alembic migrations; set `frontend/.env.local` with `VITE_API_URL`; install npm packages; run the API, worker, and Vite frontend in separate terminals.

## Notes on completeness

This guide describes checked-in source files by responsibility and key functions. It groups repetitive static assets, lockfiles, migrations, and tests by role rather than reproducing every generated byte or every column. For exact endpoints, schema fields, and business sequences, use the linked code and `docs/database/` guides. Files such as empty `backend/app/worker/decision.py`, `worker/celery_app.py`, `worker/ai/base.py`, `worker/ai/factory.py`, and empty schema placeholders currently have no implementation content; do not infer active behavior from their names.
