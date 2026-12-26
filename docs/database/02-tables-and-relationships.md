# 02 · Tables and relationships

← [01 Overview](01-overview-and-data-flow.md) · Next → [tables/1 Accounts and auth](tables/1-accounts-and-auth.md)

22 tables in 6 domains. `clients` (the tenant) and `email_logs` (one row per mail) are the two hubs.

![Domain map — solid arrow = FK, pink dashed = soft link](images/er-overview.svg)

## Domains

| Domain | Tables | Written by | Detail |
|---|---|---|---|
| Accounts & auth | `users`, `password_reset_tokens`, `refresh_tokens` | API, cleanup job | [tables/1](tables/1-accounts-and-auth.md) |
| Companies | `clients`, `departments`, `access_requests`, `dept_head_invites` | API, poller (cursor) | [tables/2](tables/2-companies.md) |
| Classification | `classification_profiles`, `importance_levels`, `analysis_jobs` | API, reanalysis job | [tables/3](tables/3-classification.md) |
| Mail | `email_logs`, `email_user_state`, `mail_feedback` | Worker, API | [tables/4](tables/4-mail.md) |
| Notifications | `notifications`, `notification_prefs` | Worker, API | [tables/5](tables/5-notifications.md) |
| System & audit | `llm_usage_logs`, `mail_daily_stats`, `report_exports`, `error_logs`, `audit_logs`, `settings`, `contact_messages` | Both | [tables/6](tables/6-system-and-audit.md) |

## ER diagram (keys only)

```mermaid
erDiagram
    clients ||--o{ users : "client_id"
    clients ||--o{ departments : "client_id"
    clients ||--o{ access_requests : "client_id"
    clients ||--o{ dept_head_invites : "client_id"
    clients ||--o{ classification_profiles : "client_id"
    clients ||--o{ email_logs : "client_id"
    clients ||--o{ notifications : "client_id"
    departments ||--o{ users : "department_id (Dept Head)"
    departments ||--o{ dept_head_invites : "department_id"
    departments |o--o{ email_logs : "department_id (NULL = General)"
    users ||--o{ refresh_tokens : "user_id CASCADE"
    users ||--o{ password_reset_tokens : "user_id CASCADE"
    users ||--o{ notifications : "user_id CASCADE"
    users ||--o| notification_prefs : "user_id PK CASCADE"
    users ||--o{ email_user_state : "user_id CASCADE"
    classification_profiles ||--|{ importance_levels : "profile_id CASCADE"
    classification_profiles ||--o{ analysis_jobs : "profile_id"
    classification_profiles |o--o{ email_logs : "profile_id"
    importance_levels |o--o{ email_logs : "importance_level_id / importance_override_id"
    email_logs ||--o{ email_user_state : "email_log_id CASCADE"
    email_logs ||--o{ mail_feedback : "email_log_id CASCADE"

    clients {
        int id PK
        string main_mail UK "VARCHAR(250)"
        enum status "Pending|Active|Denied|Suspended"
        int head_user_id "soft link"
        int active_profile_id "soft link"
        string gmail_history_id "poll cursor"
    }
    users {
        int id PK
        string email UK "VARCHAR(250)"
        enum role "Admin|ClientHead|DeptHead"
        int client_id FK
        int department_id FK
        text gmail_token_enc "Dept Head Gmail (Fernet)"
        string theme_preference "company|auto|light|dark"
    }
    departments {
        int id PK
        int client_id FK
        string name "UK with client_id"
        string dept_mail "forward target VARCHAR(250)"
    }
    email_logs {
        bigint id PK
        int client_id FK
        string gmail_message_id "UK with client_id"
        int department_id FK
        enum routing_status "Sent|General|Failed"
        enum analysis_status "Pending|Done|Failed|Skipped"
        int forward_route_version "bumped on dept reassignment"
        int importance_level_id FK
        bool needs_review
    }
    classification_profiles {
        int id PK
        int client_id FK
        int version "UK with client_id"
        bool is_active
    }
    importance_levels {
        int id PK
        int profile_id FK
        int rank_order "UK with profile_id"
        bool notify
    }
```

## Unique keys that protect the data

| Table | Unique | Protects against |
|---|---|---|
| `users` | `email` | Two accounts with one email |
| `clients` | `main_mail` | Two companies on one inbox |
| `departments` | `(client_id, name)` | Duplicate department names in a company |
| `email_logs` | `uq_client_gmail_msg (client_id, gmail_message_id)` | Saving the same Gmail message twice (poll retries are safe) |
| `classification_profiles` | `uq_profile_ver (client_id, version)` | Two profiles with one version number |
| `importance_levels` | `(profile_id, name)`, `(profile_id, rank_order)` | Duplicate level names or ranks |
| `email_user_state` | PK `(user_id, email_log_id)` | Two read/star rows for one user and mail |
| `mail_daily_stats` | PK `(stat_date, client_id, department_id)` | Double-counted days |
| `refresh_tokens`, `password_reset_tokens`, `dept_head_invites` | `token_hash` | Token collisions |

## Cascades

Deleting a **user** removes their `refresh_tokens`, `password_reset_tokens`, `notifications`, `notification_prefs`, `email_user_state`.
Deleting an **email_logs** row removes its `email_user_state` and `mail_feedback`.
Deleting a **profile** removes its `importance_levels`. Departments are removed with their client (ORM `delete-orphan`).
Deleting a **company** permanently via `DELETE /admin/clients/{cid}` (`client_service.remove_client()`) explicitly removes `email_user_state`, `mail_feedback`, `analysis_jobs`, `dept_head_invites`, `access_requests`, `notifications`, `llm_usage_logs`, `mail_daily_stats`, `report_exports`, `email_logs`, `password_reset_tokens`, `refresh_tokens`, `notification_prefs`, `importance_levels`, `classification_profiles`, `users`, `departments`, and `clients`, then records `client.remove` in `audit_logs`. It retains `error_logs` and `audit_logs` (soft links, no FK).
In normal day-to-day use the app deactivates users/heads instead of deleting.

> **Note:** `mail_daily_stats` is currently **write-only** (updated/deleted by `services/stats_service.py` and deleted by `client_service.remove_client()`); dashboard and analytics endpoints query `email_logs` directly.

Other user FKs record **who did it** (no cascade): `access_requests.decided_by`, `dept_head_invites.invited_by`,
`classification_profiles.created_by`, `analysis_jobs.created_by`, `email_logs.overridden_by`, `mail_feedback.user_id`.

## Soft links

Ids stored **without** an FK. Always join with `LEFT JOIN` and expect occasional orphans.

| Column | Points to | Why no FK |
|---|---|---|
| `clients.head_user_id` | `users.id` | `users.client_id` already points the other way (circular FK) |
| `clients.active_profile_id` | `classification_profiles.id` | Circular with `classification_profiles.client_id` |
| `departments.head_user_id` | `users.id` | Circular with `users.department_id` |
| `notifications.email_log_id` | `email_logs.id` | Notification history outlives mail rows |
| `llm_usage_logs.email_log_id` | `email_logs.id` | Usage stats outlive mail rows |
| `error_logs.client_id` | `clients.id` | Errors are kept even for removed clients |
| `audit_logs.actor_user_id`, `audit_logs.client_id` | `users.id`, `clients.id` | Audit trail must never be deleted by a cascade |
| `settings.updated_by` | `users.id` | Global table |
| `contact_messages.read_by_user_id` | `users.id` | Website messages are kept even if that Admin is removed |
