# Tables 6 · System and audit

← [5 Notifications](5-notifications.md) · Next → [flows/1 Onboarding](../flows/1-onboarding.md) · Model: `app/models/system.py`

Logs, global settings and website messages. None of these hold mail content.

| Table | Written by | Read by |
|---|---|---|
| `llm_usage_logs` | `analysis.py` (each Ollama call) | Admin → LLM usage, analytics latency |
| `mail_daily_stats` | `stats_service.refresh_day` after a correction | Nothing today (analytics query `email_logs` live) |
| `report_exports` | `GET /analytics/report` | History only |
| `error_logs` | Worker, poller, mailer, OAuth, API | Admin → Error logs (and CSV / Excel export) |
| `audit_logs` | `audit_service.audit()` in services | Admin → Audit logs |
| `settings` | `PUT /admin/settings`, `scripts/seed_settings.py` | Worker and services via `settings_service` |
| `contact_messages` | `POST /public/contact` | Admin → Messages |

## `llm_usage_logs`

`id` BIGINT PK · `client_id` FK · `email_log_id` *soft link* · `provider` (20, `ollama`) · `model` (60) · `prompt_tokens`, `completion_tokens`, `latency_ms` · `status` ENUM `ok`, `invalid_json`, `timeout`, `error` · `created_at` (indexed). Index `idx_llm_client (client_id, created_at)`.
No row when the LLM was skipped.

## `mail_daily_stats`

PK `(stat_date, client_id, department_id)`; `department_id = 0` means General.
Counters: `received`, `routed`, `general`, `failed`, `positive`, `negative`, `neutral`, `by_importance` (JSON name → count).
`refresh_day` deletes and recounts one client-day from `email_logs` using **final** values. Safe to re-run.

## `report_exports`

`id` BIGINT PK · `user_id` FK (indexed) · `client_id` FK NULL · `format` ENUM `csv`, `xlsx`, `pdf`, `png`, `gsheet` · `params` JSON (date range, filters) · `created_at`.

## `error_logs`

`id` BIGINT PK · `client_id` *soft link*, indexed · `source` ENUM `api`, `worker`, `llm`, `mailer`, `oauth` · `level` ENUM `warning`, `error`, `critical` · `message` (500) · `trace` TEXT · `created_at` (indexed).
**Rule:** message holds ids and error type only — never mail text. The poller writes a row only when `clients.last_error` changes (no spam per poll).
**Retention:** only today and yesterday (Asia/Kolkata) are kept; the worker's hourly `error_log_cleanup` job deletes older rows.

## `audit_logs` — who changed what

`id` BIGINT PK · `actor_user_id` *soft link*, indexed · `client_id` *soft link* · `action` (60) · `entity_type`, `entity_id` · `old_value`, `new_value` JSON · `ip_address` · `created_at`. Index `idx_audit_client (client_id, created_at)`.

| Area | `action` values |
|---|---|
| Onboarding | `client.setup`, `client.update`, `request.approve`, `request.reject`, `client.access`, `mail_access.update`, `gmail.disconnect` |
| Structure | `departments.update`, `department.create`, `profile.update`, `mail.reanalyze`, `department.calibration.apply` |
| Mail | `mail.forward.retry` |
| Team | `depthead.invite`, `depthead.invite_delivery_failed`, `depthead.accept`, `depthead.update`, `depthead.remove` |
| Accounts | `auth.password_change`, `auth.password_reset`, `admin.create`, `admin.deactivate` |
| System | `settings.update`, `notification.email.retry`, `error_logs_export`, `contact_message_status` |

## `contact_messages` — website messages for Admins

Added by migration `a7d3e9c1f5b2`. One row per message sent from the public website's contact form or newsletter box (`POST /public/contact`, limited to 5 per hour per IP). Every active Admin also gets a `ContactMessage` notification with an e-mail copy.

| Column | Type | Notes |
|---|---|---|
| `id` | BIGINT PK | |
| `kind` | VARCHAR(20), default `contact` | `contact` or `newsletter` |
| `name` | VARCHAR(100) | |
| `email` | VARCHAR(255), indexed | Sender's address |
| `message` | TEXT | 5–2000 characters |
| `status` | VARCHAR(20), default `New` | `New` · `Read` · `Archived`. Index `idx_contact_status (status, created_at)` |
| `created_at` | DATETIME, indexed | |
| `read_at`, `read_by_user_id` | DATETIME, INT *soft link* | Set the first time an Admin marks it read; cleared when set back to `New` |

Admin → Messages shows the Inbox (New + Read), New and Archived boxes; the sidebar shows the unread count. Status changes write `contact_message_status` to `audit_logs`.

## `settings` — global key/value (`settings_service.py`)

`key` VARCHAR(60) PK · `value` VARCHAR(500) · `updated_by` *soft link* · `updated_at`. Missing key → code default.

| Key | Default | Allowed | Used for |
|---|---|---|---|
| `company_theme_default` | `auto` | | UI default theme |
| `dept_confidence_limit` | `0.70` | 0–1 | Routing threshold unless the client has its own |
| `analysis_min_confidence` | `0.60` | 0–1 | Below → `needs_review` |
| `llm_provider` / `llm_model` | `ollama` / `llama3.1:8b` | | Classifier |
| `llm_timeout_seconds` | `60` | 1–600 | |
| `poll_interval_seconds` | `15` | 1–86400 (worker uses ≥ 5) | Gmail poll; re-read every 60 s |
| `max_body_chars` | `1500` | 1–100000 | Body text sent to the AI |
| `max_importance_levels` | `6` | 2–6 | Profile editor limit |
| `retry_forward_times` | `3` | 0–20 | Automatic forward retries |
