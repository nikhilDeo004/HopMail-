# HopMail Project Reference: Deep Code and Behavior Map

This document complements [CODEBASE_GUIDE.md](CODEBASE_GUIDE.md). It focuses on cross-file connections, exact contracts, internal formulas, invariants, and behavior details useful when an LLM or developer is tracing a change. Source code is authoritative when this document and source disagree. The database guide under `docs/database/` remains the source for full table columns and detailed business-flow diagrams.

## Table of contents

- [Orientation and source of truth](#orientation-and-source-of-truth)
- [Runtime entry points and ownership](#runtime-entry-points-and-ownership)
- [Frontend route and role map](#frontend-route-and-role-map)
- [Frontend API contract index](#frontend-api-contract-index)
- [Backend request path](#backend-request-path)
- [Mail intake and routing sequence](#mail-intake-and-routing-sequence)
- [Classification behavior and settings](#classification-behavior-and-settings)
- [Status values and lifecycle anchors](#status-values-and-lifecycle-anchors)
- [Data ownership and main model clusters](#data-ownership-and-main-model-clusters)
- [External integrations and configuration](#external-integrations-and-configuration)
- [Scheduled jobs](#scheduled-jobs)
- [Security and privacy touchpoints](#security-and-privacy-touchpoints)
- [Tests and test fixtures](#tests-and-test-fixtures)
- [Assets and build/runtime treatment](#assets-and-buildruntime-treatment)
- [Change-impact matrix](#change-impact-matrix)
- [Repository coverage caveats and misleading names](#repository-coverage-caveats-and-misleading-names)
- [LLM task procedure](#llm-task-procedure)
- [15. Inline API schemas and HTTP error conventions](#15-inline-api-schemas-and-http-error-conventions)
- [16. Validation rules, hard limits, and settings bounds](#16-validation-rules-hard-limits-and-settings-bounds)
- [17. State machines, constraints, migrations, and audit taxonomy](#17-state-machines-constraints-migrations-and-audit-taxonomy)
- [18. AI scoring formulas, decision precedence, and Ollama contract](#18-ai-scoring-formulas-decision-precedence-and-ollama-contract)
- [19. Frontend internals: cache keys, polling, theme tokens, and HopMark](#19-frontend-internals-cache-keys-polling-theme-tokens-and-hopmark)
- [20. Security surface, rate limits, and blast-radius notes](#20-security-surface-rate-limits-and-blast-radius-notes)
- [21. Known code, doc, and test discrepancies](#21-known-code-doc-and-test-discrepancies)
- [22. Change and debug playbooks](#22-change-and-debug-playbooks)
- [23. Docs and static asset enumeration](#23-docs-and-static-asset-enumeration)
- [24. Git history and audit coverage](#24-git-history-and-audit-coverage)
- [25. Glossary of HopMail terms](#25-glossary-of-hopmail-terms)

## Orientation and source of truth

- Product setup and canonical local commands: `README.md`.
- High-level repository map and process flow: `CODEBASE_GUIDE.md`.
- Table columns, relationships, table use, role scope and business flow: `docs/database/`.
- Runtime behavior: `backend/app/`, `frontend/src/`, `frontend/vite*.js`.
- Schema history: `backend/alembic/versions/` in revision order.
- Python dependencies: `backend/requirements.txt`; frontend dependencies/scripts: `frontend/package.json` and lockfile.
- Local service topology: `docker-compose.yml`.

Treat `backend/.env`, local environment files, real mail, and OAuth credentials as private. This reference intentionally does not contain secret values.

## Runtime entry points and ownership

| Process | Start command | Entry point | Owns |
|---|---|---|---|
| API | `python -m uvicorn app.main:app --reload --port 8000` from backend | `backend/app/main.py` | HTTP requests, authentication, business operations, API response |
| Worker | `python -m app.worker.main` from backend | `backend/app/worker/main.py` | Gmail polling, classification, forwarding, scheduled maintenance |
| Web app | `npm run dev` from frontend | `frontend/src/main.jsx` via Vite | Rendering, navigation, browser state and API calls |
| Database | `docker compose up -d` from root | Compose MySQL service | Persistent application rows in named volume |

API and worker are independent processes and both use the configured database. Restarting one does not restart the other. Vite is a development/build server, not a backend API.

## Frontend route and role map

`frontend/src/App.jsx` declares these route families. `ProtectedRoute.jsx` is the client-side gate; backend endpoint dependencies remain the actual authorization boundary.

| Route family | Pages | Intended access / state |
|---|---|---|
| `/`, `/signin`, `/signup`, `/verify-otp`, `/forgot-password`, `/reset-password` | Landing and account lifecycle | Public |
| `/accept-invite`, `/watch/:videoId`, `/why-hopmail`, `/privacy`, `/terms` | Invitation acceptance, video, product and legal content | Public; invite acceptance establishes a session |
| `/client/tutorial`, `/client/setup` | Setup tutorial/form | ClientHead; before normal active workspace |
| `/status` | Access status | ClientHead or DeptHead while pending/denied/suspended |
| `/notifications` | Shared notification inbox | Admin, ClientHead, DeptHead |
| `/client/*` | Dashboard, mails, analytics, profile, team, settings | Active ClientHead |
| `/department/*` | Dashboard, mails, analytics, settings | Active DeptHead; data constrained to department |
| `/admin/*` | Operations dashboard, requests, clients, analytics, logs, messages, settings, notification email tools | Admin |

`AuthContext.jsx` owns browser session state and `homeFor(user)` determines the post-login destination. A ClientHead in `SetupRequired` is sent to tutorial until `tutorial_seen`, then setup. Pending/Denied/Suspended users go to `/status`; active users land in the role workspace.

### Frontend shared layers

- `api/endpoints.js` groups calls by auth, clients, team, profile, mail, stats, notifications, admin and public domains.
- `api/client.js` centralizes Axios URL and access/refresh token handling; screens should use endpoint wrappers rather than construct fetch logic independently.
- `context/AuthContext.jsx` handles `/auth/me`, session start, logout and account theme synchronization.
- `routes/ProtectedRoute.jsx` applies role and active-client checks in the UI.
- `components/layout/AppShell.jsx`, `PageTitle.jsx`, `NotificationBell.jsx` provide authenticated layout and common navigation/status elements.
- `components/mails/MailDrawer.jsx` and `OpenInGmailButton.jsx` are shared mail detail/navigation UI.
- `components/analytics/AnalyticsView.jsx`, `DownloadMenu.jsx`, and `components/charts/Charts.jsx` centralize report views.
- `components/profile/ProfileForm.jsx` is shared profile editing UI.
- `lib/theme.js` persists selected theme in local storage and updates the document class. Auth data can set account/company preference.
- `lib/utils.js`, `lib/emailValidation.js`, `lib/nameValidation.js`, and `lib/routingKeywords.js` host shared formatting/validation behavior.

## Frontend API contract index

All wrappers in `frontend/src/api/endpoints.js` use the API base configured in `api/client.js`; backend mounts the router at `/api/v1`. Below, paths omit that prefix. Exact payload/response contracts are defined by the corresponding backend route and schema.

| Wrapper group | Paths and operations |
|---|---|
| `authApi` | POST `/auth/signup`, `/auth/verify-otp`, `/auth/resend-otp`, `/auth/login`, `/auth/logout`, `/auth/forgot-password`, `/auth/reset-password`, `/auth/change-password`, `/auth/tutorial-seen`, `/auth/accept-invite`; GET `/auth/me`, `/auth/invite-info?token=...`; PUT `/auth/theme-preference` |
| `clientApi` | POST `/clients/setup`; GET `/clients/me`; PUT `/clients/me`, `/clients/me/departments`, `/clients/me/mail-access`; GET `/oauth/google/start`, `/oauth/department/google/status`, `/oauth/department/google/start`; POST `/oauth/google/disconnect`, `/oauth/department/google/disconnect` |
| `teamApi` | GET/POST `/team/dept-heads`; POST `/team/departments/invite`; PATCH/DELETE `/team/dept-heads/{id}`; POST `/team/invites/{id}/revoke` |
| `profileApi` | GET `/profile`, `/profile/default`, `/profile/limits`, `/profile/versions`, `/profile/versions/{version}`, `/profile/department-accuracy`, `/profile/reanalyze/{jobId}`; PUT `/profile`; POST `/profile/versions/{version}/restore`, `/profile/test`, `/profile/calibration/apply`, `/profile/reanalyze` |
| `mailApi` | GET `/mails`, `/mails/{id}`, `/mails/{id}/gmail-link`; PATCH `/mails/{id}/feedback`, `/mails/{id}/state`; POST `/mails/{id}/confirm-department`, `/mails/{id}/retry-forward` |
| `statsApi` | GET `/dashboard`, `/analytics`, `/analytics/report` (blob download) |
| `notifApi` | GET `/notifications`, `/notifications/preferences`; POST `/notifications/{id}/read`, `/notifications/read-all`; PUT `/notifications/preferences` |
| `adminApi` | Dashboard/requests/client access, removal, analytics/report, settings, error logs/export, audit, LLM usage, users, notification email retries/status, SMTP test, client listing and contact messages. See `endpoints.js` for exact paths. |
| `publicApi` | POST `/public/contact` |

To determine role restrictions and exact response types, inspect endpoint decorators and dependencies in `backend/app/api/v1/*.py`; the wrapper alone is not an authorization contract.

## Backend request path

Typical request: route in `api/v1/` → authentication/role dependency in `core/deps.py` → `Scope` in `core/scope.py` → Pydantic schema → service function → ORM models/session → response. Some simpler routes keep logic in the route; check before assuming every endpoint delegates.

- `get_current_user` decodes an access token, loads the user, and requires active and verified account state.
- `require_role(...)` rejects roles outside the allowed set.
- `require_active_client` requires an active company for non-admin users.
- `get_scope` creates a role/client/department scope. `apply_scope` filters tenant-owned queries: Admin may see all or selected client, ClientHead sees their client, DeptHead sees their client and department.
- Always inspect the specific route/service query. Scope helper use is not implicit; authorization depends on how it is applied.

### Backend module/function locator

| Concern | Start here | Important collaborators |
|---|---|---|
| App setup, health, route mount | `app/main.py` | `api/router.py`, `core/config.py`, `db/session.py` |
| Signup, sign-in, access/refresh tokens | `api/v1/auth.py` | `services/auth_service.py`, `otp_service.py`, `core/security.py`, `mailer.py` |
| Company setup and departments | `api/v1/clients.py` | `services/client_service.py`, client/profile models |
| Admin approval and platform tools | `api/v1/admin.py` | approval, settings, analytics, error log, audit services |
| Google authorization | `api/v1/oauth.py` | config, Fernet, client/user models, frontend redirect result |
| Gmail polling selection | `worker/ai/poller.py` | `worker/mail_reader.py`, `worker/log_writer.py` |
| Gmail message reading | `worker/mail_reader.py` | Google API client, OAuth token refresh, encrypted token |
| Persistence and orchestration of mail batch | `worker/log_writer.py` | `analysis.py`, `forwarder.py`, `notify.py` |
| Classification | `worker/analysis.py` | `department_decision.py`, `ai/*`, profile/settings/models |
| Department choice | `worker/department_decision.py` | `ai/routing_rules.py`, `ai/hf_classifier.py`, LLM client/prompt |
| Forward/retry | `worker/forwarder.py`, `worker/forward_retry.py` | Gmail send API, `services/department_gmail.py` |
| Notifications | `worker/notify.py`, `worker/email_alerts.py` | notification service, SMTP mailer |
| Scheduled jobs | `worker/main.py` | poller, reanalyzer, retry, cleanup, digest/email services |

## Mail intake and routing sequence

1. Worker starts and reads the persisted `poll_interval_seconds` setting. It also requeues interrupted analysis jobs.
2. APScheduler invokes `poll_active_gmail_clients`. Only active clients with Gmail OAuth provider and encrypted token are selected.
3. `mail_reader.py` refreshes credentials if needed, uses Gmail history cursor to fetch changes, extracts headers/body/attachments metadata, and returns a batch with a new history ID.
4. `log_writer.save_gmail_batch` deduplicates by `(client_id, gmail_message_id)`. New mail is committed in Pending analysis state before analysis so a crash does not lose the message record.
5. `analysis.analyze_email` cleans and bounds content, loads active profile and active departments, computes department decision, local sentiment and importance, optionally incorporates valid Ollama results, records LLM usage, and sets confidence/review fields.
6. Low confidence, no department, disagreement, or other configured review conditions result in `needs_review`. An unmatched route remains General for human review.
7. Eligible messages are sent with `forwarder.forward_email`; forwarding is guarded against duplicate delivery using message identity/history checks and persisted forwarding state. Exact safeguards live in that module.
8. `notify.create_mail_notifications` creates in-app notifications according to message significance/preferences.
9. After all messages in the batch are handled, `client.gmail_history_id` and `last_polled_at` are committed. On polling error, cursor is not advanced and safe error information is recorded.
10. Reanalysis is a separate queued path. `keep_routing=True` preserves routing/forward outcomes; a correction or already completed route is not silently forwarded again.

Failure behaviors are deliberately split: analysis and forwarding errors are caught and persisted per message; the outer polling cycle catches client-level failures. Forward retry is scheduled separately. Inspect the concrete code before changing transaction boundaries or cursor updates.

## Classification behavior and settings

- `worker/cleaner.py` extracts readable text from HTML and bounds message content.
- `worker/department_decision.py` is the key routing decision orchestrator and can use routing phrases, local department classifier and configured LLM decision. `worker/ai/routing_rules.py`, `hf_classifier.py`, `prompt_builder.py`, `llm_client.py`, and `poller.py` implement supporting behavior. Verify exact precedence in current function before changing it.
- `worker/analysis.py` validates LLM response shape and confidence values; invalid output must not be trusted. Local sentiment/importance results are available as fallbacks.
- `services/profile_service.py` versions profiles and manages importance levels/calibration. Profile edits can queue reanalysis.
- Human feedback is handled by `services/mail_service.py` and `mail_feedback` records; model outputs and human overrides are separate concepts.

Database-backed settings and defaults in `services/settings_service.py`:

| Key | Default | Meaning / primary consumer |
|---|---:|---|
| `company_theme_default` | `auto` | Company theme fallback, frontend preference |
| `dept_confidence_limit` | `0.70` | Department decision threshold; classification path |
| `llm_provider` | `ollama` | AI provider selection/configuration |
| `llm_model` | `llama3.1:8b` | Model name, usage records and LLM client |
| `llm_timeout_seconds` | `60` | LLM call timeout |
| `analysis_min_confidence` | `0.60` | Review-confidence threshold |
| `poll_interval_seconds` | `15` | Gmail polling schedule; refreshed by worker |
| `max_body_chars` | `1500` | Content bound before analysis |
| `max_importance_levels` | `6` | Profile level limit |
| `retry_forward_times` | `3` | Forward retry limit |

Validation ranges are enforced in `validate_setting`; avoid writing settings directly without using the service or equivalent validation.

## Status values and lifecycle anchors

Canonical tuples are in `backend/app/core/constants.py`; some additional state values are defined at models/services. Search for literals before adding or renaming a state.

| Domain | Values defined centrally |
|---|---|
| Roles | `Admin`, `ClientHead`, `DeptHead` |
| Client access | `Pending`, `Active`, `Denied`, `Suspended` |
| Routing | `Sent`, `General`, `Failed` |
| Analysis | `Pending`, `Done`, `Failed`, `Skipped` |
| Sentiment | `Positive`, `Negative`, `Neutral` |
| Team invite | `Pending`, `Accepted`, `Expired`, `Revoked` |
| Analysis job | `Queued`, `Running`, `Done`, `Failed`, `Cancelled` |

`SetupRequired` appears in the frontend account/client-status routing even though it is not in the shared client-status tuple; read onboarding/auth service code when changing setup state. Do not assume the central constant file is exhaustive for all model attributes or workflow-specific statuses.

## Data ownership and main model clusters

Consult `docs/database/tables/` for every column. At the domain level:

- `models/user.py`: users, refresh tokens and password-reset tokens; auth and team services.
- `models/client.py`: client tenant, departments, invites and access requests; onboarding, approval, Gmail OAuth and scope.
- `models/profile.py`: versioned classification profile and importance levels; profile service and analysis.
- `models/mail.py`: email logs, per-user mail state, feedback and analysis jobs; ingestion, UI mail service, worker, reanalysis.
- `models/notify.py`: notifications and preferences; notification services and worker.
- `models/system.py`: LLM usage, daily aggregates, exports, errors, audit and settings; admin/analytics/worker.
- `models/__init__.py` imports ORM types so Alembic sees metadata. New models must be registered and have migrations.

## External integrations and configuration

Environment settings are declared in `backend/app/core/config.py`; local setup is in `README.md`. Do not put real values in this file.

| Integration | Code boundary | Configuration / stored state |
|---|---|---|
| MySQL | `db/session.py`, ORM models, Alembic | `DATABASE_URL`; Compose exposes host port 3307 and persists `mysql_data` |
| Gmail OAuth/read/send | `api/v1/oauth.py`, `worker/mail_reader.py`, `worker/forwarder.py`, `services/department_gmail.py` | Google client ID/secret/redirect; encrypted OAuth credentials require `FERNET_KEY`; Gmail API scopes are defined in reader |
| HopMail SMTP | `services/mailer.py` | `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`; absent user triggers development logging behavior |
| Ollama | `worker/ai/llm_client.py` and decision layer | `OLLAMA_URL`; provider/model/timeout are DB settings |
| Redis | Compose and `REDIS_URL` | Container exists; verify usage with search before assuming it is on a runtime path |
| Video delivery | `frontend/vite.videos.js` | Reads sibling root `Videos/`; supports range requests and copies `.mp4` files into build output |
| Report files | backend report/table export services and frontend export utility | CSV/XLSX/PDF generated at request time; not checked-in outputs |

Other environment fields include `ENV`, access/refresh token lifetimes, frontend/backend URLs, and Google redirect URL. Refer to `core/config.py` for exact defaults and requiredness; Pydantic settings require `DATABASE_URL` and `SECRET_KEY` to be supplied.

## Scheduled jobs

`worker/main.py` is the scheduler of record. Intervals below are from the checked-in code; the poll interval is configurable from DB.

| Job | Schedule | Handler | Purpose |
|---|---|---|---|
| Gmail poll | DB seconds, minimum 5; starts immediately | `run_poll_cycle` | Fetch/process mail |
| Poll refresh | Every 60 sec | `refresh_poll_interval` | Apply changed poll setting |
| Notification email | Every 30 sec | `run_email_alert_cycle` | Deliver queued alerts |
| Reanalysis | Every 30 sec, first after 10 sec | `run_reanalysis_cycle` | Process one queued job |
| Forward retry | Every 5 min, first after 1 min | `run_forward_retry_cycle` | Retry eligible failed forwards |
| Digest | Every hour | `run_digest_cycle` | Deliver due user digests |
| Expired records | Daily 03:15 | `run_cleanup_cycle` | Delete/expire configured old rows |
| Error log cleanup | Every hour | `run_error_log_cleanup` | Purge logs older than retention window |

Each handler creates and closes its own DB session, rolls back on exceptions, and logs errors. Scheduler uses `max_instances=1` per job and coalesces missed invocations.

## Security and privacy touchpoints

- Password hashing, JWT/session tokens and state token helpers: `core/security.py`; orchestration in `auth_service.py` and auth routes.
- Role and tenant checks: `core/deps.py`, `core/scope.py`, plus route/service query filters.
- OAuth tokens: encrypted/decrypted with Fernet in OAuth/reader flows; `FERNET_KEY` must remain stable to decrypt stored tokens.
- Gmail content: worker reads it and stores message metadata/classification data; body handling and retention should be checked in reader/models/cleanup before changing privacy behavior.
- Error handling in poller intentionally avoids logging credentials and message body; continue using safe error summaries.
- CSV/XLSX exports: `services/table_export.py` includes spreadsheet-safe conversion; use it when handling untrusted cell content.
- CORS and allowed frontend origin: `main.py` and `FRONTEND_URL`.
- SMTP/Gmail passwords and application secrets belong in ignored env files, not source control or generated docs.

This is a code navigation guide, not a substitute for a security review. For sensitive changes, trace the exact data path and logging/export behavior.

## Tests and test fixtures

| Test file | Main area indicated by name/content |
|---|---|
| `backend/tests/test_auth.py` | Authentication flows |
| `backend/tests/test_scope.py` | Tenant/role data scoping |
| `backend/tests/test_workflow_coverage.py` | Cross-cutting workflow behavior |
| `backend/tests/test_department_evaluation.py` | Department routing evaluation; fixture in `tests/data/department_evaluation.json` |
| `backend/tests/test_error_log_export.py` | Error log filtering/export |
| `backend/tests/test_contact_messages.py` | Public contact messages/admin handling |
| `backend/tests/test_bug_fixes.py` | Regression cases |
| `backend/tests/conftest.py` | Shared pytest setup/fixtures |
| `frontend/src/test/auth-session.test.jsx` | Browser auth/session behavior |
| `frontend/src/test/core-flows.test.jsx` | Main UI flow behavior |
| `frontend/src/test/profile-versions.test.jsx` | Profile version UI behavior |
| `frontend/src/test/videos.test.js` | Video catalog/routing metadata |

Use tests to discover intended edge cases, but inspect assertions and fixtures; names alone do not establish coverage. This guide does not claim every branch is tested.

## Assets and build/runtime treatment

- `images/` contains original design exports and previews; `frontend/public/landing/` contains web-served copies. Changes to source artwork may require updating the public copy used by the app.
- `frontend/public/video-posters/` contains static preview images; video metadata is centralized in `frontend/src/lib/videos.js`.
- Root `Videos/*.mp4` are not in `frontend/public`; Vite plugin serves/copies them specially.
- `backend/app/assets/hopmail-mark.png` supports branded backend-generated content.
- `frontend/dist/`, Python bytecode/caches, virtual environments and node modules are generated/ignored artifacts, not source-of-truth files.

## Change-impact matrix

| Change | Trace/update these areas |
|---|---|
| Add or change a screen | `App.jsx`, page/component, endpoint wrapper, frontend tests, any docs/screens map |
| Add/change API endpoint | `api/v1` route, router registration if new module, schemas, service, auth/scope, endpoint wrapper, tests, API/database guide |
| Add/change persisted field/table | ORM model, `models/__init__.py`, Alembic migration, services/routes/worker, schema/table docs, fixtures/tests |
| Change role or tenant access | constants, auth/ProtectedRoute, backend dependencies/scope, every affected query, role/scope tests, access docs |
| Change Gmail behavior | OAuth scopes/callback, encrypted token handling, reader cursor/dedupe, log writer transaction boundary, forwarder/retry, integration tests/docs |
| Change classification | profile schema/service, decision/prompt/classifier/analysis, settings validation, review/correction behavior, evaluation fixture/tests/docs |
| Change a scheduled task | worker handler, scheduler registration/trigger, session/error handling, idempotency, tests and operational docs |
| Change report/export | API endpoint, analytics/report/table export service, frontend download utility, spreadsheet safety, tests |
| Change videos | root filename, `lib/videos.js`, poster asset, route/watch UI, Vite copy behavior and video tests |
| Change user-visible settings | admin/client UI, setting key/default/validation, service consumers, DB settings docs and tests |

## Repository coverage caveats and misleading names

- Some files are empty placeholders despite suggesting future abstractions: `worker/decision.py`, `worker/celery_app.py`, `worker/ai/base.py`, `worker/ai/factory.py`, and `schemas/admin.py`, `schemas/dashboard.py`. Do not infer active Celery/provider-factory behavior from these names.
- `frontend/src/components/ui/layout/mails/charts/profile/team/common/NotificationBell.jsx` is an unusually deep path and may be legacy/duplicate. Confirm import references before modifying or deleting it.
- `frontend/landing-backup/*.txt` are explicitly historical snapshots, not live React modules.
- `docs/database/` has extensive detailed guides and rendered diagrams; prefer those over duplicating field-level detail here.
- Redis is provisioned and configured, but documentation indicates it is not used in the primary flow. Verify actual references before relying on it.
- A complete literal description of every image pixel, lockfile entry, generated bundle, or dependency transitive dependency is not useful as a maintained project reference. This file maps checked-in code by functional area and identifies where exact implementation contracts live.

## LLM task procedure

When asked to modify the project:

1. Identify whether the change belongs to browser, API, worker, database, integration, or documentation.
2. Read the target implementation plus its immediate callers and callees; do not rely on filenames alone.
3. Check auth, tenant scope, state transitions, persistence/transaction behavior, and retries for affected paths.
4. If data shape changes, inspect model, migration history, API schema, frontend consumer, and fixtures.
5. Preserve exact role/status strings and existing error/privacy behavior unless the task intentionally changes them.
6. Update relevant docs and focused tests when requested by the task; do not assume this reference overrides explicit user instructions.
7. Report files changed, observable behavior, verification performed, and unverified assumptions.

---

## 15. Inline API schemas and HTTP error conventions

Some endpoints declare small Pydantic request bodies directly inside route files instead of `backend/app/schemas/`:

| Route file | Model | Fields & constraints |
|---|---|---|
| `backend/app/api/v1/admin.py` | `DecisionIn` | `note: str | None = None` |
| `backend/app/api/v1/admin.py` | `AccessIn` | `status: str` |
| `backend/app/api/v1/admin.py` | `NewAdminIn` | `name: Name100`, `email: EmailAddress250`, `password: str` (`min_length=8`, `max_length=32`, custom `@field_validator("password")`) |
| `backend/app/api/v1/admin.py` | `MessageStatusIn` | `status: str` (validated against `MESSAGE_STATUSES`) |
| `backend/app/api/v1/notifications.py` | `PrefsIn` | `email_important: bool | None = None`, `email_negative: bool | None = None`, `inapp_enabled: bool | None = None`, `digest: Literal["Off", "Daily", "Weekly"] | None = None` |
| `backend/app/api/v1/public.py` | `ContactIn` | `name: Name100`, `email: EmailAddress250`, `message: str` (`min_length=5`, `max_length=2000`), `kind: Literal["contact", "newsletter"] = "contact"` |

### HTTP status code usage across `backend/app/api/v1/` and `backend/app/services/`

Counts of explicit `HTTPException(<code)` and `status_code=<code` occurrences in those directories:

- `400`: 7 positional + 2 keyword (bad input / invalid state)
- `401`: 4 positional (auth failures)
- `403`: 4 positional + 4 keyword (role/access denials)
- `404`: 25 positional + 2 keyword (missing or out-of-scope resources)
- `409`: 19 positional + 2 keyword (conflicts, e.g., duplicate or precondition failures such as calibration `< 10` reviewed examples or missing active profile on reanalysis)
- `422`: 14 positional (explicit validation failures, e.g., importance level count exceeding `max_importance_levels`)
- `429`: 2 positional (rate/throttle errors, in addition to `slowapi` `RateLimitExceeded`)
- `502`: 1 keyword (upstream send/forwarding failure in `mail_service.py`)
- `503`: 4 positional + 5 keyword (missing/invalid configuration such as `FERNET_KEY`)

Route/response decorators also explicitly return `201` (5), `204` (3), and `303` (2).

### Frontend error normalization

`frontend/src/api/client.js` exports `errorMessage(error, fallback = "Something went wrong")`:

- Reads `error?.response?.data?.detail`.
- If `detail` is a string, returns it directly.
- If `detail` is an array (FastAPI/Pydantic validation errors), joins each item's `.msg` with `", "`.
- Otherwise returns `error?.message || fallback`.

---

## 16. Validation rules, hard limits, and settings bounds

### Database settings validation (`backend/app/services/settings_service.py`)

`all_settings()` starts from `DEFAULTS` and merges DB rows **only** when `row.key in DEFAULTS` (explicitly skips retired keys such as the old `dept_model` so the Settings UI does not resubmit invalid keys).

`validate_setting(key, value)` enforces:

| Key | Type / constraint | Bounds / allowed values | Default | Notes |
|---|---|---|---|---|
| `company_theme_default` | enum string | `auto`, `light`, `dark` | `auto` | Omitted from `backend/scripts/seed_settings.py` (see Section 21) |
| `dept_confidence_limit` | `float` (finite) | `0.0` .. `1.0` | `0.70` | Preserves input text form (e.g. `"0.70"`) |
| `analysis_min_confidence` | `float` (finite) | `0.0` .. `1.0` | `0.60` | Used for sentiment/importance low-confidence review flag |
| `llm_timeout_seconds` | `int` | `1` .. `600` | `60` | Stored as integer string |
| `poll_interval_seconds` | `int` | `1` .. `86400` | `15` | Worker enforces minimum `5` seconds when scheduling |
| `max_body_chars` | `int` | `1` .. `100000` | `1500` | `worker/analysis.py` applies `max(100, get_int(db, "max_body_chars"))` |
| `max_importance_levels` | `int` | `2` .. `6` | `6` | Schema caps profile levels at `6` |
| `retry_forward_times` | `int` | `0` .. `20` | `3` | Retry limit for failed forwards |
| `llm_provider` | text | length `<= 500` (empty allowed) | `ollama` | Empty string disables Ollama |
| `llm_model` | text | length `<= 500` (empty allowed) | `llama3.1:8b` | Empty string disables Ollama; truncated to `[:60]` in `EmailLog` and `LlmUsageLog` |

Non-finite floats (`nan`, `inf`), non-integer values for `int` keys, and unknown keys raise `ValueError`.

### Frontend validation helpers (`frontend/src/lib/`)

| Helper file | Exported symbols / rules |
|---|---|
| `emailValidation.js` | `emailValidationError(value, { required = true, maxLength = 250 })`, `isValidEmail(value, options)` |
| `nameValidation.js` | `nameValidationError(value, { required = true, maxLength = 32 })`, `isValidName(value, options)` |
| `routingKeywords.js` | `MAX_ROUTING_KEYWORDS = 50`, `splitRoutingKeywords(text)`, `routingKeywordCount(text)`, `keepWithinRoutingKeywordLimit(previousText, nextText)` |
| `utils.js` | `cn`, `toDate`, `fmtDateTime`, `fmtAgo`, `iso`, `daysAgo`, `today`, `SENTIMENT_STYLE`, `SENTIMENT_HEX`, `saveBlob` |

Note the matching `250`-character email max length (matching Alembic migration `d6b2a9410fce`). In contrast, `NewAdminIn` and `ContactIn` use `Name100`, while frontend `nameValidationError` defaults to `maxLength = 32`.

---

## 17. State machines, constraints, migrations, and audit taxonomy

### Client access lifecycle (`backend/app/services/approval_service.py` + `AuthContext.jsx`)

```mermaid
stateDiagram-v2
    [*] --> SetupRequired: signup / verify-otp (frontend routing)
    SetupRequired --> Pending: POST /clients/setup
    Pending --> Active: approve request (request.approve)
    Pending --> Denied: reject request (request.reject)
    Active --> Suspended: admin access change (client.access)
    Suspended --> Active: admin access change (client.access)
    Denied --> Active: admin access change (client.access)
```

`backend/app/core/constants.py` defines `CLIENT_STATUS = ("Pending", "Active", "Denied", "Suspended")`; `SetupRequired` is a frontend/account routing state rather than a member of that tuple.

### Additional central tuples (`backend/app/core/constants.py`)

- `ROLES`: `("Admin", "ClientHead", "DeptHead")`
- `ROUTING_STATUS`: `("Sent", "General", "Failed")`
- `ANALYSIS_STATUS`: `("Pending", "Done", "Failed", "Skipped")`
- `SENTIMENTS`: `("Positive", "Negative", "Neutral")`
- `INVITE_STATUS`: `("Pending", "Accepted", "Expired", "Revoked")`
- `JOB_STATUS`: `("Queued", "Running", "Done", "Failed", "Cancelled")`
- `NOTIFY_TYPES`: `("ImportantMail", "NegativeMail", "RequestPending", "AccessDecision", "Invite", "SystemError", "JobDone", "ContactMessage")`
- `DEFAULT_LEVELS`:
  1. `Important` (`rank_order: 1`, `#EF4444`, `notify: True`)
  2. `Medium Important` (`rank_order: 2`, `#F59E0B`, `notify: False`)
  3. `Not So Useful` (`rank_order: 3`, `#9CA3AF`, `notify: False`, `is_default: True`)

### Explicit constraints, composite indexes, and `ON DELETE CASCADE` FKs (`backend/app/models/`)

- **Unique constraints:**
  - `uq_dept_client_name` (`client.py`: `client_id`, `name`)
  - `uq_client_gmail_msg` (`mail.py`: `email_logs` dedupe by Gmail ID)
  - `uq_profile_ver` (`profile.py`: `client_id`, `version`)
  - `uq_level_name` (`profile.py`: `profile_id`, `name`)
  - `uq_level_rank` (`profile.py`: `profile_id`, `rank_order`)
- **Explicit indexes:**
  - `idx_invite_client` (`client_id`, `status`)
  - `idx_req_status` (`status`, `requested_at`)
  - `idx_client_time` (`client_id`, `received_at`)
  - `idx_dept_time` (`client_id`, `department_id`, `received_at`)
  - `idx_sentiment` (`client_id`, `sentiment`, `received_at`)
  - `idx_importance` (`client_id`, `importance_level_id`, `received_at`)
  - `idx_analysis` (`analysis_status`, `processed_at`)
  - `idx_fb_client_field` (`client_id`, `field`, `created_at`)
  - `idx_job_client` (`client_id`, `status`)
  - `idx_notif_user` (`user_id`, `is_read`, `created_at`)
  - `idx_llm_client` (`client_id`, `created_at`)
  - `idx_audit_client` (`client_id`, `created_at`)
  - `idx_contact_status` (`status`, `created_at`)
- **`ON DELETE CASCADE` foreign keys:**
  - `email_user_state.user_id` -> `users.id`
  - `email_user_state.email_log_id` -> `email_logs.id`
  - `mail_feedback.email_log_id` -> `email_logs.id`
  - `notifications.user_id` -> `users.id`
  - `notification_prefs.user_id` -> `users.id`
  - `importance_levels.profile_id` -> `classification_profiles.id`
  - `password_reset_tokens.user_id` -> `users.id`
  - `refresh_tokens.user_id` -> `users.id`

### Alembic revision chain (12 migrations) and `downgrade()` safety notes

Chain order verified from `revision` and `down_revision` declarations:

1. `6434e766010f_create_initial_database_tables.py` (base) — `downgrade()` drops the initial tables and indexes.
2. `d7f4e8a291c6_add_notification_digest_tracking.py` — drops `notification_prefs.last_digest_sent_at`.
3. `c391b5e7fa20_dedupe_by_gmail_id.py` — restores `uq_client_msg (client_id, message_id)` and drops `uq_client_gmail_msg`.
4. `cf9011d14525_track_notification_email_delivery.py` — drops 4 email delivery columns on `notifications`.
5. `e8a43b9d2f10_department_routing_evaluation.py` — drops 6 columns on `email_logs`, `departments.routing_keywords`, and `clients.dept_confidence_limit`.
6. `b4ad52c9d731_theme_preferences.py` — drops `users.theme_preference`.
7. `f3a1c7d9e2b4_forward_retry_attempts.py` — drops `email_logs.forward_attempts`.
8. `a7d3e9c1f5b2_contact_messages.py` — **destructive**: executes `DELETE FROM notifications WHERE type = 'ContactMessage'`, shrinks `notify_type` enum back to `OLD_TYPES`, and drops `contact_messages` indexes/table. (`docs/database/05-migrations.md` still labels this revision `HEAD`.)
9. `d6b2a9410fce_expand_email_columns_to_250.py` — shrinks email columns back from `String(250)` to `String(150)` (risks truncation/failure if any stored email exceeds 150 chars).
10. `e4a1c8d92b70_add_department_head_gmail_token.py` — drops `users.gmail_token_enc`.
11. `f1c8d3a6b920_add_forward_route_version.py` — drops `email_logs.forward_route_version`.
12. `a9d2c6e4f180_backfill_pending_route_corrections.py` (actual `HEAD`) — `downgrade()` is `pass` (no-op).

### Complete `audit_logs.action` taxonomy (`audit()` call sites)

| Action string | Location |
|---|---|
| `request.approve`, `request.reject` | `backend/app/services/approval_service.py:98` |
| `client.access` | `backend/app/services/approval_service.py:148` |
| `auth.password_reset` | `backend/app/services/auth_service.py:242` |
| `auth.password_change` | `backend/app/services/auth_service.py:262` |
| `client.remove` | `backend/app/services/client_service.py:96` |
| `client.setup` | `backend/app/services/client_service.py:192` |
| `departments.update` | `backend/app/services/client_service.py:291` |
| `mail_access.update` | `backend/app/services/client_service.py:312` |
| `mail.forward.retry` | `backend/app/services/mail_service.py:647` |
| `profile.update` | `backend/app/services/profile_service.py:96` |
| `department.calibration.apply` | `backend/app/services/profile_service.py:480` |
| `mail.reanalyze` | `backend/app/services/profile_service.py:594` |
| `depthead.invite_delivery_failed` | `backend/app/services/team_service.py:92` |
| `depthead.invite` | `backend/app/services/team_service.py:106` |
| `department.create` | `backend/app/services/team_service.py:198`, `:217` |
| `depthead.accept` | `backend/app/services/team_service.py:314` |
| `depthead.update` | `backend/app/services/team_service.py:421` |
| `depthead.remove` | `backend/app/services/team_service.py:455` |
| `settings.update` | `backend/app/api/v1/admin.py:601` |
| `error_logs_export` | `backend/app/api/v1/admin.py:704` |
| `notification.email.retry` | `backend/app/api/v1/admin.py:824` |
| `admin.create` | `backend/app/api/v1/admin.py:894` |
| `admin.deactivate` | `backend/app/api/v1/admin.py:932` |
| `contact_message_status` | `backend/app/api/v1/admin.py:1047` |
| `client.update` | `backend/app/api/v1/clients.py:41` |
| `gmail.disconnect` | `backend/app/api/v1/oauth.py:333` |

---

## 18. AI scoring formulas, decision precedence, and Ollama contract

Despite module names, `hf_classifier.py` and `fallback_sentiment.py` are **deterministic Python scorers**, not Hugging Face / RoBERTa models.

### Local department scorer (`backend/app/worker/ai/hf_classifier.py`)

- `_tokens()` lowercases `[a-z0-9]+`, drops length `<= 2` and `_STOP_WORDS`, and preserves uppercase abbreviations matching `\b[A-Z]{2,5}\b` (e.g., `HR`, `IT`). Also preserves short alphabetic department names `<= 5` chars even if lowercase in DB.
- Weighted score per active department:
  - `score = 6 * |subject_name| + 3 * |body_name| + 2 * |subject_desc| + |body_desc| + 8 * |matched_rules|`
  - `possible = 9 * |name_words| + 3 * min(4, |description_words|) + 8 * max(1, |explicit_terms|)`
  - `coverage = score / possible` (if `possible > 0`, else `0.0`)
- Margin and confidence:
  - `margin = max(0.0, best_score - second_score)`
  - `confidence = round(min(0.95, 0.50 + 0.40 * best_score + 0.25 * margin), 2)`
- Accepts `best_department` only if there is at least one matched word or rule and `confidence >= confidence_limit`.

### Local sentiment scorer (`backend/app/worker/ai/fallback_sentiment.py`)

- Splits text on sentence/punctuation and contrast boundaries (`[.!?;:\n]+|\b(?:but|however|although|though|yet)\b`) so negation stays clause-local.
- Negation window: checks 3 preceding words for `_NEGATIONS` (special-cases `"not only"` as non-negated).
- Modifier window: checks 2 preceding words; `_INTENSIFIERS` -> weight `1.5`, `_DIMINISHERS` -> weight `0.5`, else `1.0`.
- `evidence = positive_score + negative_score`; `difference = positive_score - negative_score`.
- If `evidence == 0` or `difference == 0`: returns `("Neutral", 0.5, ...)`.
- Otherwise: `strength = abs(difference) / evidence`, `evidence_factor = min(evidence / 4.0, 1.0)`, `confidence = round(min(0.95, 0.5 + 0.45 * strength * evidence_factor), 2)`.

### Local importance scorer (`backend/app/worker/analysis.py:_classify_importance`)

- Ignores `_STOP_WORDS | {"not", "never", "without"}` (prevents `"not"` from matching `"Not So Useful"`).
- Per level: `score = len(message_words & level_words) / len(level_words)` where `level_words = _words(f"{level.name} {level.description}")`.
- If top match has zero overlapping words, falls back to the level with `is_default=True` and confidence `0.0` (or `None, 0.0`).
- Otherwise returns `(level, round(min(score, 1.0), 2), reason)`.

### Department decision precedence (`backend/app/worker/department_decision.py`)

Threshold = `client.dept_confidence_limit` if set, else DB `dept_confidence_limit`, clamped to `[0.0, 1.0]`.
Ollama is called only when `llm_provider.lower() == "ollama"` and `llm_model` is non-empty.
It passes up to **8** subject-only human-reviewed examples each from `MailFeedback` (`department`, `sentiment`, `importance`).

Resolution order (`dept_source` values):

1. `rule_conflict`: explicit routing rules matched multiple departments -> `department_id=None`, `disagreement=True`.
2. `routing_rule`: single department matched explicit rule -> `confidence=1.0`, `disagreement=False`.
3. `consensus`: both local and Ollama meet threshold and agree -> `confidence = max(local_conf, llm_conf)`.
4. `disagreement`: both meet threshold and disagree -> `department_id=None`, `confidence = min(local_conf, llm_conf)`, `disagreement=True`.
5. `local`: only local meets threshold.
6. `ollama`: only Ollama meets threshold.
7. `uncertain`: neither meets threshold -> `department_id=None` (General).

### Review flag & reanalysis (`backend/app/worker/analysis.py`)

- `low_confidence = sentiment_confidence < min_confidence or importance_confidence < min_confidence`.
- When `keep_routing=False`: `needs_review = department_id is None or decision["disagreement"] or low_confidence`.
- When `keep_routing=True` (reanalysis): department/routing/AI-label fields are untouched; `needs_review` is updated only if `overridden_by is None`; `error_text` is cleared only if it starts with `"Analysis failed"`, `"Reanalysis failed"`, or `"No active classification profile"`.
- If `profile` is missing, sets `analysis_status="Skipped"`, `needs_review=True`, `error_text="No active classification profile"`.

### Ollama prompt & 9-field JSON contract (`prompt_builder.py`, `llm_client.py`)

- Calls `POST {OLLAMA_URL}/api/chat` with `stream: False`, `format: "json"`, `options: {"temperature": 0}`.
- System prompt declares email subject/body untrusted data, warns against prompt injection, treats subject as roughly 2x body signal, forbids inventing departments, and allows `null` for General.
- Appends 5 `department_analysis_prompts` to the final task JSON and up to 8 few-shot `user`/`assistant` pairs per category (department, sentiment, importance).
- Required 9 JSON keys: `department`, `department_confidence`, `sentiment`, `sentiment_confidence`, `importance`, `importance_confidence`, `department_reason`, `sentiment_reason`, `importance_reason`.
- `llm_client.py` checks finite `[0, 1]` confidences (rejecting `bool`), non-empty strings truncated to `[:500]`, known department (case-insensitive) or `null`, sentiment in `{"Positive", "Negative", "Neutral"}`, and known importance or `null`.

### Department calibration grid (`backend/app/services/profile_service.py`)

- Excludes `routing_rule`, `rule_conflict`, and predictions whose label is `"general"`.
- Requires `len(calibration_labels) >= 10`.
- Evaluates thresholds `(0.45, 0.50, 0.55, 0.60, 0.65, 0.70, 0.75, 0.80, 0.85, 0.90, 0.95)`.
- For each threshold with `>= 10` reviewed rows at or above it and `precision >= 0.90` (`target_precision`), picks the candidate maximizing `(coverage_count, threshold)`.
- `apply_department_calibration()` returns HTTP `409` if no threshold qualifies.

---

## 19. Frontend internals: cache keys, polling, theme tokens, and HopMark

### `localStorage` keys

- `access_token` (`frontend/src/api/client.js`)
- `refresh_token` (`frontend/src/api/client.js`)
- `theme` (`frontend/src/lib/theme.js`)
- `theme_preference` (`frontend/src/lib/theme.js`, `frontend/src/context/AuthContext.jsx`)

### React Query cache keys and polling intervals

| Query key | Polling (`refetchInterval`) | Owner / consumer |
|---|---|---|
| `["dashboard", { date_from, date_to }]` / `["dashboard", range]` | `30000` | `pages/client/Dashboard.jsx` |
| `["mails", params]` | `30000` | `pages/client/Mails.jsx` |
| `["mail", mailId]` | none | `components/mails/MailDrawer.jsx` |
| `["client-me"]` | `15000` for `ClientHead`, `false` otherwise (`Settings.jsx`) | `AccessStatus`, `Analytics`, `Mails`, `Settings`, `SetupForm`, `Team` |
| `["classification-profile"]`, `["profile-versions"]` | none | `pages/client/ClassificationProfile.jsx` |
| `["profile"]` | none | `pages/client/Mails.jsx` (see Section 21 mismatch) |
| `["profile-default"]`, `["profile-limits"]` | none | `SetupForm.jsx`, `ProfileForm.jsx` |
| `["department-gmail-status"]` | none | `pages/client/Settings.jsx` |
| `["team-dept-heads"]` | none | `pages/client/Team.jsx` |
| `["invite", token]` | none | `pages/public/AcceptInvite.jsx` |
| `["notifications", "all"]` | none (invalidates `["notifications"]`) | `pages/Notifications.jsx`, `NotificationBell.jsx` |
| `["notification-preferences"]` | none | `pages/client/Settings.jsx` |
| `["admin-dashboard"]`, `["admin-requests", "Pending"]` | none | `admin/Dashboard.jsx`, `admin/Requests.jsx` |
| `["admin-clients"]` | none | `admin/Clients.jsx` |
| `["admin-operations-analytics", range]` | `30000` | `admin/Analytics.jsx` |
| `["admin-settings"]`, `["admin-users"]`, `["admin-audit", auditPage]`, `["admin-errors", errorPage]` | none | `admin/Settings.jsx` |
| `["admin-email-delivery-status"]` | `30000` | `admin/Settings.jsx` |
| `["admin-error-logs", page, clientId, source]` | none | `admin/ErrorLogs.jsx` |
| `["admin-failed-notification-emails"]` | none | `admin/NotificationEmails.jsx` |
| `["admin-messages", box, kind, page]` | `60_000` | `admin/Messages.jsx` |
| `["admin-messages-unread"]` | `60_000` | `components/layout/AppShell.jsx` |
| `[keyBase, params]` | none | `components/analytics/AnalyticsView.jsx` |

### Theme resolution, CSS tokens, and fonts

- `frontend/src/lib/theme.js` resolves `"auto"` using local hour (`>= 20` or `< 6` -> `"dark"`, else `"light"`), resolves `"company"` to `companyDefault`, toggles `.dark` on `document.documentElement`, and runs a `60_000` ms refresh interval.
- `frontend/src/index.css` defines tokens in `:root` / `.dark`:
  - Light: `--bg: #ffffff`, `--surface: #fafafa`, `--border: #e5e5e5`, `--text: #0a0a0a`, `--muted: #6b7280`, `--brand: #0a0a0a`, `--brand-text: #ffffff`.
  - Dark: `--bg: #000000`, `--surface: #0f0f0f`, `--border: #262626`, `--text: #fafafa`, `--muted: #9ca3af`, `--brand: #ffffff`, `--brand-text: #000000`.
  - Fonts (`@theme inline`): `--font-sans: "Instrument Sans", system-ui, sans-serif`; `--font-mono: "JetBrains Mono", ui-monospace, monospace`.

### `HopMark` brand component (`frontend/src/components/common/Logo.jsx`)

- `EAR_ACCENT = "#FF7A9A"`.
- Supported `pose` values: `idle` (ears up), `droop` (empty states), `perk` (ears spring up once), `pop` (ears pop out once), `twitch` (waiting), plus boolean `hop` bounce.

---

## 20. Security surface, rate limits, and blast-radius notes

- **`slowapi` rate limits (`app.state.limiter` + `RateLimitExceeded` handler in `backend/app/main.py`):**
  - `POST /auth/signup`: `10/hour` (`api/v1/auth.py:23`)
  - `POST /auth/verify-otp`: `20/hour` (`api/v1/auth.py:39`)
  - `POST /auth/resend-otp`: `5/hour` (`api/v1/auth.py:55`)
  - `POST /auth/login`: `20/minute` (`api/v1/auth.py:69`)
  - `POST /auth/forgot-password`: `5/hour` (`api/v1/auth.py:97`)
  - `POST /public/contact`: `5/hour` (`api/v1/public.py:26`)
- **CORS (`backend/app/main.py`):** `allow_origins=[settings.FRONTEND_URL]`.
- **OAuth `state` & token encryption (`backend/app/api/v1/oauth.py`):**
  - Signed with `URLSafeTimedSerializer(settings.SECRET_KEY, salt="google-oauth-state")`. Rotating `SECRET_KEY` invalidates active JWTs and in-flight OAuth callbacks.
  - Tokens encrypted/decrypted with `Fernet(settings.FERNET_KEY.encode())`. Missing or invalid `FERNET_KEY` raises HTTP `503`. Rotating `FERNET_KEY` renders existing encrypted Gmail tokens unreadable.
- **Client deletion behavior (`backend/app/services/client_service.py:remove_client`):**
  - Explicitly deletes `EmailUserState`, `MailFeedback`, `AnalysisJob`, `DeptHeadInvite`, `AccessRequest`, `Notification`, `LlmUsageLog`, `MailDailyStat`, `ReportExport`, `EmailLog`, `PasswordResetToken`, `RefreshToken`, `NotificationPrefs`, `ImportanceLevel`, `ClassificationProfile`, `User`, `Department`, and `Client`.
  - Records `client.remove` audit entry after commit. Does **not** delete `error_logs` or `audit_logs` (no FK, retained as soft links).

---

## 21. Known code, doc, and test discrepancies

Every item below was observed directly in checked-in files:

1. **Test vs code drift on re-routing forwarded mail:** `backend/app/services/mail_service.py:426-435` clears `forwarded_message_id`, increments `forward_route_version`, sets `routing_status = "Failed"`, resets `forward_attempts = 0`, and retries forwarding. `backend/tests/test_workflow_coverage.py:332` (`test_department_correction_rejects_cross_client_and_forwarded_mail`) still asserts HTTP `409` on already-forwarded mail.
2. **`gmail_link()` fallback hash omits `:route:{forward_route_version}`:** `backend/app/worker/forwarder.py:95` appends `:route:{route_version}` before SHA-256 hashing, whereas `backend/app/services/mail_service.py:566` hashes only `f"{client.id}:{source_id}"`. If fetching the sent copy's actual `Message-ID` header fails, re-routed messages fall back to the v0 hash.
3. **Email alert status vs flow doc wording:** `backend/app/worker/email_alerts.py:112` sets `email_delivery_status = "Failed"` on the **first** failed attempt (and retries while `email_attempts < MAX_EMAIL_ATTEMPTS` where `MAX_EMAIL_ATTEMPTS = 5`), whereas `docs/database/flows/5-notifications.md` depicts `Pending -> Sent / Failed (5 tries)`.
4. **`MailDailyStat` is write-only:** Written/deleted by `services/stats_service.py` and deleted by `services/client_service.py`, with no read queries anywhere under `backend/app/`.
5. **`seed_settings.py` omits `company_theme_default`:** `backend/app/services/settings_service.py` defines 10 keys including `company_theme_default`, while `backend/scripts/seed_settings.py` seeds only 9 keys.
6. **React Query profile key mismatch:** `pages/client/ClassificationProfile.jsx` queries/invalidates `["classification-profile"]`, whereas `pages/client/Mails.jsx` queries `["profile"]`; saving or restoring a profile does not invalidate `Mails.jsx`.
7. **UTC date in `refresh_day`:** `backend/app/services/mail_service.py:443` passes `log.received_at.date()` (UTC) directly to `stats_service.refresh_day()`.
8. **Legacy email truncation in `remove_head()`:** `backend/app/services/team_service.py:452` slices `f"removed-{user.id}-{user.email}"[:150]` even though migration `d6b2a9410fce` expanded `users.email` to `VARCHAR(250)`.
9. **Duplicate LLM JSON validator:** `backend/app/worker/analysis.py:49` defines `_validate_llm_result()` separately from the validation inside `backend/app/worker/ai/llm_client.py:classify_with_ollama()`.
10. **Unused `adminApi.client(id)`:** `frontend/src/api/endpoints.js:86` defines `adminApi.client(id)`, but `frontend/src/pages/admin/Clients.jsx` does not call it (no client-detail view wired there).
11. **Full page reload on rejected refresh:** `frontend/src/api/client.js:73,105` uses `window.location.href = "/signin"` instead of SPA router navigation.
12. **Stale migration doc:** `docs/database/05-migrations.md` stops at `a7d3e9c1f5b2 · HEAD`, omitting the 4 newer migrations (`d6b2a9410fce`, `e4a1c8d92b70`, `f1c8d3a6b920`, `a9d2c6e4f180`).
13. **Video file not in catalog:** `Videos/HopMail_Ad_1.mp4` exists on disk but is not referenced in `frontend/src/lib/videos.js`.
14. **`.gitignore` stray backticks:** Line 24 of `.gitignore` reads ``*.log`` `` (trailing double backtick).
15. **Zero-byte placeholder/artifact files (7):** `backend/app/schemas/admin.py`, `backend/app/schemas/dashboard.py`, `backend/app/worker/celery_app.py`, `backend/app/worker/decision.py`, `backend/app/worker/ai/base.py`, `backend/app/worker/ai/factory.py`, and `frontend/src/components/ui/layout/mails/charts/profile/team/common/NotificationBell.jsx`.
16. **Untracked guide in root:** `CODEBASE_GUIDE.md` exists untracked alongside `PROJECT_CONTEXT.md`.
17. **Basic vs dedicated admin error-log UI:** `pages/admin/Settings.jsx` queries `["admin-errors", errorPage]` in addition to the dedicated `pages/admin/ErrorLogs.jsx` (`["admin-error-logs", page, clientId, source]`).

---

## 22. Change and debug playbooks

- **Add a DB column:** Update ORM model in `backend/app/models/` -> ensure model is imported in `models/__init__.py` -> add Alembic migration in `backend/alembic/versions/` with safe `downgrade()` -> update Pydantic schemas, services, worker, frontend consumers, and `docs/database/`.
- **Add or modify a system setting:** Update `DEFAULTS` (and `NUMERIC_RULES` if numeric) in `backend/app/services/settings_service.py` -> update `backend/scripts/seed_settings.py` -> update `pages/admin/Settings.jsx` -> confirm consumers use `get_setting` / `get_int` / `get_float`.
- **Add a notification type:** Add to `NOTIFY_TYPES` in `backend/app/core/constants.py` -> update SQLAlchemy enum and write an Alembic migration (note destructive enum shrink if downgrading, as in `a7d3e9c1f5b2`) -> update `worker/notify.py` / `worker/email_alerts.py` and UI rendering in `NotificationBell.jsx` / `Notifications.jsx`.
- **Add a frontend route:** Register in `frontend/src/App.jsx` -> wrap with `ProtectedRoute.jsx` if authenticated -> add nav entry in `components/layout/AppShell.jsx` -> add endpoint wrapper in `src/api/endpoints.js` -> add React Query keys and tests.
- **Debug Gmail polling / forwarding / Ollama:**
  - Polling: check `client.status == "Active"`, `client.gmail_history_id`, `worker/ai/poller.py`, and `error_logs` (cursor does not advance on batch failure).
  - Forwarding: check `email_logs.routing_status`, `forwarded_message_id`, `forward_attempts`, `forward_route_version`, `retry_forward_times`, and `worker/forward_retry.py`.
  - Ollama: verify `llm_provider == "ollama"`, non-empty `llm_model`, `OLLAMA_URL`, `llm_usage_logs.status` / `latency_ms`, and `email_logs.dept_source` (`local` vs `ollama` vs `consensus` vs `disagreement`).

---

## 23. Docs and static asset enumeration

- **`docs/` (39 files):** `COMMANDS.md`, `DOCKER.md`, `FRIEND_LAPTOP_SETUP.md`, `setup-tutorial-video/SCRIPT.md`; `docs/database/` (`README.md`, `01-overview-and-data-flow.md` through `06-useful-queries.md`, 6 `tables/*.md`, 8 `flows/*.md`, 6 `images/*.svg`, 6 `images/src/*.dot`).
- **`Videos/` (6 `.mp4` files):** `HopMail_Ad_1.mp4` (not in `videos.js`), `HopMail_Ad_v2.mp4`, `HopMail_Client_Head_Tour.mp4`, `HopMail_Code_Flow_1_System_Map.mp4`, `HopMail_Department_Head_Tour.mp4`, `HopMail_Setup_Tutorial_DRAFT.mp4`.
- **`frontend/public/`:** `favicon.svg`; `landing/` (ears/envelope/pocket SVGs, globe/noise/rings PNGs, 4 `.woff2` fonts in `landing/fonts/`, 10 icons in `landing/icons/`); `video-posters/` (6 `.jpg` posters including `ad-short.jpg`).
- **`images/`:** `README.md`, `backgrounds/` (8 PNGs), `brand/` (6 SVGs), `hero/` (6 SVGs), `icons/` (`social-placeholder.svg`, 6 `built-for/`, 4 `facts/`), `previews/` (2 `.jpg` + 10 `dark/*.png` + 10 `light/*.png`).
- **`frontend/landing-backup/`:** `landing.previous.css.txt`, `Landing.previous.jsx.txt` (historical backups, not imported).
- **`frontend/src/pages/public/landingDeco.js` exports:** `HERO_GLOBE`, `FACTS_GLOBE`, `RING_RADII`, `RING_GLYPHS_GREY`, `RING_GLYPHS_PINK`.

---

## 24. Git history and audit coverage

### Git commits (`main` @ `d1b2f79`)

| Hash | Date | Summary | Diffstat |
|---|---|---|---|
| `d1b2f79` | 2026-12-18 | `.` | 1 file, -1 |
| `5ba0519` | 2026-12-17 | `.` | 2 files, +22/-19 |
| `96745ae` | 2026-12-15 | `.` | 3 files, +50 |
| `08ad55d` | 2026-12-15 | `Forwarding pipeline updated` | 16 files, +897/-257 |
| `7892612` | 2026-12-13 | `email.py updated` | 2 files, +159/-157 |
| `79b4715` | 2026-12-12 | `.` | 1 file, -30 |
| `8c03c9f` | 2026-12-12 | `Updated-2` | 8 files, +208/-256 |
| `e59ab43` | 2026-12-12 | `Updated-1` | 33 files, +1015/-146 |
| `0745482` | 2026-12-08 | `commiting complete project` | 315 files, +35771 |

Pre-existing working-tree state when this reference was updated: `M .gitignore`, `?? CODEBASE_GUIDE.md`, `?? PROJECT_CONTEXT.md`.

### Verification boundaries

- Sections 15–25 were verified directly against checked-in source files and read-only PowerShell/git queries.
- **Not verified at runtime:** No package installs, Docker commands, Alembic migrations, API/worker/Vite servers, Gmail OAuth/SMTP/Ollama calls, `pytest`, or `npm test` were executed during this documentation pass.
- No `.env` or secret files were read.

---

## 25. Glossary of HopMail terms

- **`General`:** Unassigned department bucket used when no department clears routing rules/threshold or classifiers disagree (`department_id = None`, `needs_review = True`).
- **`SetupRequired`:** Frontend/account onboarding routing state for a `ClientHead` before `POST /clients/setup` finishes (not in `constants.CLIENT_STATUS`).
- **`routing_keywords`:** Per-department explicit terms/phrases on `departments` (frontend limit `MAX_ROUTING_KEYWORDS = 50`).
- **`forward_route_version`:** Monotonic counter on `email_logs` incremented on department reassignment and appended as `:route:{route_version}` in `worker/forwarder.py`'s Message-ID SHA-256 hash.
- **`needs_review`:** Boolean flag on `email_logs` surfacing mail that is unassigned, disagreed upon, or below `analysis_min_confidence`.
- **`keep_routing`:** Flag passed to `analyze_email()` during reanalysis so sentiment/importance refresh without altering saved department, routing status, or AI department label.
- **`dept_source`:** Origin of a department decision: `routing_rule`, `rule_conflict`, `consensus`, `disagreement`, `local`, `ollama`, or `uncertain`.
- **`company_theme_default`:** DB setting (`auto` / `light` / `dark`) used when a user's theme preference is `"company"`.
- **`HopMark` poses:** SVG animation states in `components/common/Logo.jsx` (`idle`, `droop`, `perk`, `pop`, `twitch`, plus `hop`).
