# Tables 3 · Classification

← [2 Companies](2-companies.md) · Next → [4 Mail](4-mail.md) · Models: `app/models/profile.py`, `app/models/mail.py` (`AnalysisJob`) · Flows: [review and corrections](../flows/4-review-and-corrections.md), [background jobs](../flows/8-background-jobs.md)

A **profile** tells the AI what *positive / negative / neutral* and each *importance level* mean for this company.
Profiles are **versioned and never edited in place**: every save inserts a new version and makes it active.

```mermaid
flowchart LR
    S["Save profile<br/>PUT /profile"] --> V["INSERT classification_profiles<br/>version = last + 1"]
    V --> L["INSERT importance_levels<br/>rank 1..n"]
    L --> A["activate: all versions is_active=0,<br/>new one is_active=1,<br/>clients.active_profile_id = new id"]
    R["Restore vN"] -->|copies vN| V
```

Old mail keeps the `profile_id` it was analysed with; only new mail (or a reanalysis) uses the new version.

## `classification_profiles`

| Column | Type | Notes |
|---|---|---|
| `id` | INT PK | |
| `client_id` | FK → `clients`, indexed | |
| `version` | INT | **UNIQUE with `client_id`** (`uq_profile_ver`) |
| `general_context` | TEXT NULL | What the company does |
| `positive_desc`, `negative_desc`, `neutral_desc` | TEXT | Sentiment definitions |
| `is_active` | BOOL | Exactly one active per client (kept in step with `clients.active_profile_id`) |
| `change_note` | VARCHAR(255) | e.g. "Restored from version 2" |
| `created_by` | FK → `users` | |
| `created_at` | DATETIME | |

## `importance_levels`

| Column | Type | Notes |
|---|---|---|
| `id` | INT PK | Referenced by `email_logs.importance_level_id` / `importance_override_id` |
| `profile_id` | FK → profile, **CASCADE** | |
| `name` | VARCHAR(40) | UNIQUE per profile |
| `description` | TEXT | Given to the AI |
| `rank_order` | SMALLINT | 1 = most important; UNIQUE per profile |
| `color` | CHAR(7), default `#9CA3AF` | Badge colour |
| `is_default` | BOOL | Fallback when confidence is low; at most one |
| `notify` | BOOL | Mail at this level creates an `ImportantMail` notification |

Default set: **Important** (rank 1, notify) · **Medium Important** (rank 2) · **Not So Useful** (rank 3, default). Limit: `settings.max_importance_levels` (2–6, default 6).

## `analysis_jobs` — "re-run AI on old mail"

| Column | Type | Notes |
|---|---|---|
| `id` | INT PK | |
| `client_id` | FK → `clients` | Index `idx_job_client (client_id, status)` |
| `profile_id` | FK → profile | Active profile when queued |
| `scope_from`, `scope_to` | DATETIME (UTC) | Range on `email_logs.received_at`, from the company's local dates |
| `status` | ENUM `Queued`, `Running`, `Done`, `Failed`, `Cancelled` | `Done` immediately if 0 mails match |
| `total`, `done`, `failed` | INT | Progress shown in the UI |
| `created_by` | FK → `users` | |
| `created_at`, `finished_at` | DATETIME | |

Queued only for an **Active** client with Gmail connected and an active profile (else 409). Processing: [flows/8](../flows/8-background-jobs.md#reanalysis).
