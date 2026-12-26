# Flow 6 · Team: Dept Head invites

← [5 Notifications](5-notifications.md) · Next → [7 Login and sessions](7-auth-sessions.md) · Code: `services/team_service.py`, `api/v1/team.py`, `api/v1/auth.py` (`/invite-info`, `/accept-invite`)

Principle: **one department, at most one head; one email, one account.**

```mermaid
sequenceDiagram
    actor C as Client Head
    participant API
    participant DB as MySQL
    actor D as Invitee
    C->>API: POST /team/dept-heads (or /team/departments/invite = new dept + invite)
    API->>DB: older Pending invite for this email → Revoked
    API->>DB: INSERT dept_head_invites (Pending, token_hash, expires +7 d) · audit depthead.invite
    API-->>D: email with link (send fails → invite Revoked, audit ..._delivery_failed)
    D->>API: GET /auth/invite-info?token=…
    D->>API: POST /auth/accept-invite (name, password)
    API->>DB: INSERT users (DeptHead, verified, client_id, department_id)
    API->>DB: departments.head_user_id = user · invite Accepted · audit depthead.accept
```

## Checks (409 unless noted)

| Check | When |
|---|---|
| Department belongs to the Client Head and is active | invite, accept |
| Department has no head yet | invite, accept |
| Email has no account yet | invite, accept |
| Invite `Pending` and not expired | accept |

## After acceptance — `PATCH` / `DELETE /team/dept-heads/{id}`

| Action | Rows changed |
|---|---|
| Deactivate | `users.is_active=0`, all `refresh_tokens` revoked |
| Move to another department | old `departments.head_user_id=NULL`, new one set, `users.department_id` |
| Remove | `departments.head_user_id=NULL`, `users.is_active=0`, `department_id=NULL`, tokens revoked · audit `depthead.remove` |
| Revoke invite | `POST /team/invites/{id}/revoke` → `Revoked` |

Users are never deleted, so their past corrections in `mail_feedback` stay valid.
