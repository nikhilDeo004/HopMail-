# Tables 5 · Notifications

← [4 Mail](4-mail.md) · Next → [6 System and audit](6-system-and-audit.md) · Model: `app/models/notify.py` · Flow: [notifications](../flows/5-notifications.md)

One `notifications` row serves **three channels**: the in-app bell, the alert email, and the digest email.

```mermaid
erDiagram
    users ||--o{ notifications : "user_id CASCADE"
    users ||--o| notification_prefs : "user_id = PK"
    notifications }o..o| email_logs : "email_log_id (soft link)"
```

## `notifications`

| Column | Type | Notes |
|---|---|---|
| `id` | BIGINT PK | |
| `user_id` | FK → `users` **CASCADE** | Index `idx_notif_user (user_id, is_read, created_at)` drives the bell |
| `client_id` | FK → `clients` NULL | NULL for Admin-wide events |
| `type` | ENUM | `ImportantMail`, `NegativeMail` (mail) · `RequestPending`, `AccessDecision` (onboarding) · `ContactMessage` (website message, to Admins) · `Invite`, `SystemError`, `JobDone` |
| `title` (150), `body` (500) | | Text shown in the bell and emails |
| `email_log_id` | BIGINT, *soft link* | One row per `(user, mail, type)` — checked before insert |
| `link` | VARCHAR(255) | e.g. `/client/mails?open=123` |
| `is_read` | BOOL | Bell state |
| `created_at` | DATETIME | Digest window uses it |
| `email_delivery_status` | VARCHAR(20), default `NotRequested` | `NotRequested` → no alert email · `Pending` → queued · `Sent` · `Failed` |
| `email_attempts` | INT | Max 5, then `Failed` |
| `email_last_error` | VARCHAR(500) | Safe error text, shown to Admin |
| `email_sent_at` | DATETIME | |

```mermaid
stateDiagram-v2
    [*] --> NotRequested: email alerts off
    [*] --> Pending: email alerts on
    Pending --> Sent: SMTP ok
    Pending --> Pending: error, attempts < 5
    Pending --> Failed: 5th error
    Failed --> Pending: Admin retry
```

## `notification_prefs` — one row per user (created on first read)

| Column | Type | Default | Effect |
|---|---|---|---|
| `user_id` | PK, FK **CASCADE** | | |
| `email_important` | BOOL | 1 | Alert email for `ImportantMail` |
| `email_negative` | BOOL | 1 | Alert email for `NegativeMail` |
| `inapp_enabled` | BOOL | 1 | Show in bell |
| `digest` | ENUM `Off`, `Daily`, `Weekly` | `Daily` | Summary email |
| `last_digest_sent_at` | DATETIME | | Digest window start; moved only after a real send |
| `updated_at` | DATETIME | | First digest window starts here |

A mail notification row is created only if at least one channel wants it (in-app, digest, or email).
