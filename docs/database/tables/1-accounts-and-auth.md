# Tables 1 · Accounts and auth

← [02 Tables](../02-tables-and-relationships.md) · Next → [2 Companies](2-companies.md) · Model: `app/models/user.py` · Flows: [onboarding](../flows/1-onboarding.md), [auth sessions](../flows/7-auth-sessions.md)

```mermaid
erDiagram
    users ||--o{ refresh_tokens : "one per signed-in device"
    users ||--o{ password_reset_tokens : "one per reset request"
    users }o--o| clients : client_id
    users }o--o| departments : "department_id (Dept Head only)"
```

## `users` — every person who can sign in

| Column | Type | Notes |
|---|---|---|
| `id` | INT PK | |
| `name` | VARCHAR(100) | |
| `email` | VARCHAR(150) **UNIQUE** | Stored lower-case; login id |
| `password_hash` | VARCHAR(255) | bcrypt |
| `role` | ENUM `Admin`, `ClientHead`, `DeptHead` | Decides [scope](../04-access-and-scope.md) |
| `client_id` | FK → `clients` | `NULL` for Admin |
| `department_id` | FK → `departments` | Set only for DeptHead |
| `is_verified` | BOOL, default 0 | Email confirmed by OTP |
| `is_active` | BOOL, default 1 | `0` = removed / blocked. Login and notifications skip inactive users |
| `theme_preference` | VARCHAR(12), default `company` | UI theme; `company` follows the company default |
| `otp_code_hash`, `otp_expires_at`, `otp_attempts` | | Sign-up OTP: SHA-256 hash, 10 min life, max 5 tries. Cleared on success and by daily cleanup |
| `failed_logins`, `locked_until` | | 5 wrong passwords → locked 15 min. Reset on success / password reset |
| `tutorial_seen` | BOOL | First-run tour shown |
| `last_login_at`, `created_at`, `updated_at` | DATETIME (UTC) | `updated_at` auto on change |

Role rules: **Admin** — `client_id` NULL. **ClientHead** — `client_id` set, also `clients.head_user_id`. **DeptHead** — `client_id` and `department_id` set, also `departments.head_user_id`.

## `refresh_tokens` — long-lived sessions

| Column | Type | Notes |
|---|---|---|
| `id` | BIGINT PK | |
| `user_id` | FK → `users` **CASCADE**, indexed | |
| `token_hash` | CHAR(64) **UNIQUE** | SHA-256 of the cookie value; raw token never stored |
| `expires_at` | DATETIME | `REFRESH_TOKEN_DAYS` (default 7) |
| `revoked_at` | DATETIME NULL | Set on rotate, logout, password change/reset |
| `user_agent`, `ip_address` (45) | | Device info |
| `created_at` | DATETIME | |

Access tokens (JWT, 60 min) are **not** stored. Each refresh **rotates**: old row revoked, new row inserted.

## `password_reset_tokens` — "forgot password" links

| Column | Type | Notes |
|---|---|---|
| `id` | INT PK | |
| `user_id` | FK → `users` **CASCADE** | |
| `token_hash` | CHAR(64) **UNIQUE** | SHA-256 of the link token |
| `expires_at` | DATETIME | 30 min |
| `used_at` | DATETIME NULL | One use only; all open links of the user are closed on reset |
| `created_at` | DATETIME | |

Both token tables are purged by cleanup 30 days after expiry / use / revoke.
