# Tables 4 · Mail

← [3 Classification](3-classification.md) · Next → [5 Notifications](5-notifications.md) · Model: `app/models/mail.py` · Flows: [mail pipeline](../flows/2-mail-pipeline.md), [department decision](../flows/3-department-decision.md), [review and corrections](../flows/4-review-and-corrections.md)

```mermaid
erDiagram
    email_logs ||--o{ email_user_state : "per user: read / starred"
    email_logs ||--o{ mail_feedback : "every human correction"
    email_logs }o--|| clients : client_id
    email_logs }o--o| departments : "NULL = General"
    email_logs }o--o| importance_levels : "AI level + override"
```

## `email_logs` — one row per Gmail message (no body stored)

**Keys and indexes:** PK `id` BIGINT · UNIQUE `uq_client_gmail_msg (client_id, gmail_message_id)` ·
`idx_client_time (client_id, received_at)` · `idx_dept_time (client_id, department_id, received_at)` ·
`idx_sentiment (client_id, sentiment, received_at)` · `idx_importance (client_id, importance_level_id, received_at)` ·
`idx_analysis (analysis_status, processed_at)`.

### Identity — written once by `log_writer.py`

| Column | Type | Notes |
|---|---|---|
| `client_id` | FK → `clients` | |
| `message_id` | VARCHAR(255) | RFC `Message-ID` header |
| `gmail_message_id`, `gmail_thread_id` | VARCHAR(40) | Gmail ids; dedupe key and "Open in Gmail" link |
| `subject`, `sender`, `sender_name` | VARCHAR | Headers only |
| `has_attachments` | BOOL | |
| `received_at` | DATETIME (UTC) | Used by every date filter and report |
| `processed_at` | DATETIME | Row insert time |

### Department decision — `analysis.py` + `department_decision.py`

| Column | Notes |
|---|---|
| `department_id` | FK → `departments`. **Final** department; `NULL` = General. Changed by a Client Head correction |
| `dept_label` | Name copy of the final department (survives renames) |
| `ai_dept_label` | What the AI chose (`General` if none). Kept after a correction for accuracy stats |
| `dept_confidence` | 0–1 confidence of the decision |
| `dept_reason` | ≤500 chars, human-readable why |
| `dept_source` | `routing_rule` · `rule_conflict` · `consensus` · `disagreement` · `local` · `ollama` · `uncertain` |
| `local_dept_confidence`, `llm_dept_confidence` | Each classifier's own score |
| `department_disagreement` | 1 if classifiers or rules disagreed → review |

### Routing — `forwarder.py`, `forward_retry.py`

| Column | Notes |
|---|---|
| `routing_status` | ENUM `Sent` · `General` · `Failed` |
| `forwarded_message_id` | Gmail id of the forward. Set = already sent; **never forward twice** |
| `error_text` | ≤255, last analysis/forward error shown in the UI |
| `forward_attempts` | Automatic retries used; reset to 0 when a person changes the department |

### Classification — `analysis.py`

| Column | Notes |
|---|---|
| `analysis_status` | ENUM `Pending` → `Done` / `Failed` / `Skipped` (no active profile) |
| `profile_id` | FK → profile version used |
| `sentiment`, `sentiment_confidence`, `sentiment_reason` | ENUM `Positive`, `Negative`, `Neutral` (AI) |
| `importance_level_id`, `importance_confidence`, `importance_reason` | FK → `importance_levels` (AI) |
| `needs_review` | 1 = no department, disagreement, or a confidence below `analysis_min_confidence` |
| `is_spam` | Filter column; nothing sets it today (always 0) |
| `llm_model` | Model name when the LLM answered |

### Human overrides — `mail_service.feedback`

| Column | Notes |
|---|---|
| `sentiment_override` | ENUM, same values. Final sentiment = `COALESCE(sentiment_override, sentiment)` |
| `importance_override_id` | FK → `importance_levels`. Final = `COALESCE(importance_override_id, importance_level_id)` |
| `overridden_by`, `overridden_at` | FK → `users`, time. Set by any correction or confirm; clears `needs_review` |

## `email_user_state` — personal read / star flags

| Column | Notes |
|---|---|
| `user_id` | PK part, FK **CASCADE** |
| `email_log_id` | PK part, FK **CASCADE** |
| `is_read`, `is_starred` | Default 0. **No row = unread, not starred** |
| `updated_at` | |

Created lazily on the first `PATCH /mails/{id}/state`. Each user has their own flags.

## `mail_feedback` — history of every correction (training data)

| Column | Notes |
|---|---|
| `id` | BIGINT PK |
| `email_log_id` | FK **CASCADE** |
| `client_id`, `user_id` | FK. Index `idx_fb_client_field (client_id, field, created_at)` |
| `field` | ENUM `department`, `sentiment`, `importance` |
| `old_value`, `new_value` | VARCHAR(60) names, e.g. `General` → `Billing` |
| `subject_snapshot` | Subject at the time (kept if the mail row changes) |
| `created_at` | |

`old_value = new_value` on a `department` row means the Client Head **confirmed** the AI choice.
These rows feed the department classifier's examples and the calibration screen.
