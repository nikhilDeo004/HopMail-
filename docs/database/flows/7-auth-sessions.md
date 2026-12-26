# Flow 7 · Login, tokens, password reset

← [6 Team invites](6-team-invites.md) · Next → [8 Background jobs](8-background-jobs.md) · Code: `services/auth_service.py`, `core/security.py`

Principle: **store hashes, never secrets; every token can be revoked.**

## Login and refresh

```mermaid
flowchart TD
    L["POST /auth/login"] --> LK{"locked_until > now?"}
    LK -- yes --> X1[429 try later]
    LK -- no --> PW{password ok?}
    PW -- no --> F["401 · failed_logins +1<br/>5th → locked_until = now + 15 min"]
    PW -- yes --> AC{"verified and active?"}
    AC -- no --> X2[403]
    AC -- yes --> OK["failed_logins=0, locked_until=NULL,<br/>last_login_at=now"]
    OK --> T["JWT access (60 min, not stored)<br/>+ INSERT refresh_tokens (7 d)"]
    T --> R["POST /auth/refresh"]
    R --> RV{"row valid,<br/>not revoked/expired,<br/>user active?"}
    RV -- yes --> ROT["old row revoked_at=now<br/>new row inserted (rotation)"]
    RV -- no --> X3[401 sign in again]
```

`POST /auth/logout` revokes the current refresh row.

## Password reset and change

```mermaid
sequenceDiagram
    actor U as User
    participant API
    participant DB as MySQL
    U->>API: POST /auth/forgot-password
    API->>DB: INSERT password_reset_tokens (hash, expires +30 min)
    U->>API: POST /auth/reset-password (token, new password)
    API->>DB: users.password_hash, failed_logins=0, locked_until=NULL
    API->>DB: this + all open reset links used_at=now
    API->>DB: all refresh_tokens revoked (signs out every device) · audit auth.password_reset
```

`POST /auth/change-password` (signed in): checks the old password, updates the hash, clears lockout, audit `auth.password_change`.

## Small user writes

| Endpoint | Column |
|---|---|
| `POST /auth/tutorial-seen` | `users.tutorial_seen=1` |
| `PUT /auth/theme-preference` | `users.theme_preference` |
| `POST /auth/resend-otp` | new `otp_code_hash`, `otp_expires_at` (+10 min), `otp_attempts=0` |
