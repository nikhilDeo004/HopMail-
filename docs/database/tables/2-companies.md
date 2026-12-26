# Tables 2 · Companies

← [1 Accounts and auth](1-accounts-and-auth.md) · Next → [3 Classification](3-classification.md) · Model: `app/models/client.py` · Flows: [onboarding](../flows/1-onboarding.md), [team invites](../flows/6-team-invites.md)

```mermaid
erDiagram
    clients ||--|{ departments : "1–20 at setup"
    clients ||--o{ access_requests : "one per setup submission"
    clients ||--o{ dept_head_invites : ""
    departments ||--o{ dept_head_invites : ""
```

## `clients` — one company = one connected Gmail inbox (the tenant)

| Column | Type | Notes |
|---|---|---|
| `id` | INT PK | Almost every other table carries this as `client_id` |
| `company_name` | VARCHAR(150) | |
| `main_mail` | VARCHAR(150) **UNIQUE** | The inbox HopMail reads |
| `general_mail` | VARCHAR(150) NULL | Where "General" mail is expected to be handled |
| `head_user_id` | INT, *soft link* → `users` | The Client Head |
| `status` | ENUM `Pending`, `Active`, `Denied`, `Suspended`; indexed | Only **Active** is polled and forwarded |
| `mail_provider` | ENUM `gmail_oauth`, `imap` | Only `gmail_oauth` is polled today |
| `mail_token_enc` | TEXT | Gmail OAuth token, **Fernet-encrypted**. Required before approval |
| `imap_host` | VARCHAR(100) | Reserved |
| `gmail_history_id` | VARCHAR(50) | **Poll cursor.** Moved only after a whole batch is saved. `NULL` = start fresh |
| `last_polled_at` | DATETIME | Last successful batch; fallback scan point when the cursor expires |
| `last_error` | VARCHAR(255) | Last poll error shown to the company; cleared on success |
| `dept_confidence_limit` | FLOAT NULL | Company's own routing threshold (set by calibration). `NULL` → `settings.dept_confidence_limit` |
| `active_profile_id` | INT, *soft link* → `classification_profiles` | Profile used for new mail |
| `timezone` | VARCHAR(50), default `Asia/Kolkata` | Day boundaries for filters, analytics, reanalysis ranges |
| `created_at`, `updated_at` | DATETIME | |

## `departments` — where mail can be routed

| Column | Type | Notes |
|---|---|---|
| `id` | INT PK | |
| `client_id` | FK → `clients`, indexed | |
| `name` | VARCHAR(60) | **UNIQUE with `client_id`** (`uq_dept_client_name`) |
| `description` | VARCHAR(500) | Given to the classifiers as context |
| `routing_keywords` | JSON list | Exact phrases. One match = routed with confidence 1.0, skipping the AI ([flow](../flows/3-department-decision.md)) |
| `dept_mail` | VARCHAR(150) | Forward target. Must differ from `clients.main_mail` |
| `head_user_id` | INT, *soft link* → `users` | The Dept Head, if any |
| `is_active` | BOOL | Removed departments are deactivated, never deleted (old mail keeps its link). A department with a head can't be deactivated |
| `created_at` | DATETIME | |

## `access_requests` — Admin approval queue

| Column | Type | Notes |
|---|---|---|
| `id` | INT PK | |
| `client_id` | FK → `clients` | |
| `status` | ENUM `Pending`, `Active`, `Denied` | Mirrors the decision; `clients.status` holds the live state |
| `requested_at` | DATETIME | Index `idx_req_status (status, requested_at)` for the Admin queue |
| `decided_by` | FK → `users` | Admin |
| `decided_at`, `note` (255) | | Note shown to the company on reject |

A new row is added each time setup is submitted (first time, or again after `Denied`).

## `dept_head_invites` — email invitations for Dept Heads

| Column | Type | Notes |
|---|---|---|
| `id` | INT PK | |
| `client_id`, `department_id` | FK | Index `idx_invite_client (client_id, status)` |
| `email`, `name` | VARCHAR | Invitee |
| `token_hash` | CHAR(64) **UNIQUE** | SHA-256 of the link token |
| `status` | ENUM `Pending`, `Accepted`, `Expired`, `Revoked` | |
| `invited_by` | FK → `users` | Client Head |
| `expires_at` | DATETIME | 7 days; cleanup marks it `Expired` |
| `accepted_at`, `created_at` | DATETIME | |

```mermaid
stateDiagram-v2
    [*] --> Pending: invite sent
    Pending --> Accepted: link opened + password set
    Pending --> Revoked: Client Head revokes / re-invites
    Pending --> Expired: 7 days (daily cleanup)
```
