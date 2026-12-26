# Flow 1 · Onboarding: sign-up → approval

← [Tables 6](../tables/6-system-and-audit.md) · Next → [2 Mail pipeline](2-mail-pipeline.md) · Code: `auth_service`, `otp_service`, `client_service.setup`, `api/v1/oauth.py`, `approval_service`

![Onboarding](../images/onboarding.svg)

## Sequence

```mermaid
sequenceDiagram
    actor H as Client Head
    participant API
    participant DB as MySQL
    actor A as Admin
    H->>API: POST /auth/signup
    API->>DB: INSERT clients (Pending), users (ClientHead, unverified, OTP hash)
    H->>API: POST /auth/verify-otp
    API->>DB: users.is_verified=1, clear OTP
    H->>API: POST /clients/setup
    API->>DB: departments, profile v1 + levels, access_requests (Pending)
    API->>DB: notifications RequestPending → each Admin · audit client.setup
    H->>API: Connect Gmail (/oauth/google/start → callback)
    API->>DB: clients.mail_token_enc, mail_provider=gmail_oauth, gmail_history_id=NULL
    A->>API: POST /admin/requests/{id}/approve
    alt Gmail connected
        API->>DB: access_requests=Active, clients.status=Active
        API->>DB: notifications AccessDecision · audit request.approve
    else no token
        API-->>A: 409 connect Gmail first
    end
```

## Rows per step

| Step | Endpoint | Inserts | Updates |
|---|---|---|---|
| Sign up | `POST /auth/signup` | `clients`, `users` | `clients.head_user_id` |
| Verify | `POST /auth/verify-otp` (`/resend-otp`) | — | `users.is_verified`, `otp_*` |
| Setup | `POST /clients/setup` | `departments` (1–20), `classification_profiles` v1, `importance_levels` (3 default), `access_requests`, `notifications`, `audit_logs` | `clients.general_mail`, `mail_provider`, `active_profile_id`, `status=Pending` |
| Connect Gmail | `GET /oauth/google/callback` | — | `clients.mail_token_enc`, `mail_provider`, `gmail_history_id=NULL`, `last_error=NULL` |
| Approve / reject | `POST /admin/requests/{id}/approve\|reject` | `notifications`, `audit_logs` | `access_requests.status/decided_*`, `clients.status` |
| Suspend / restore / revoke | `PATCH /admin/clients/{id}/access` | `audit_logs` (`client.access`) | `clients.status` |

## Rules

- Setup returns **409** when the client is `Active`/`Suspended`, or already `Pending` with a request. After `Denied` it may be sent again (new `access_requests` row).
- Gmail can be connected while `Pending` or `Denied` — approval needs it, so there is no deadlock.
- Disconnect (`POST /oauth/google/disconnect`) clears `mail_token_enc` and the cursor; polling stops.
- `gmail_history_id = NULL` means the first poll **starts from now**: mail already in the inbox is not imported.
