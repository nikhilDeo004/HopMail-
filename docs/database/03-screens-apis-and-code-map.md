# 03 · Screens, APIs and code map

← [flows/8 Background jobs](flows/8-background-jobs.md) · Next → [04 Access and scope](04-access-and-scope.md)

Every request follows the same path. Use it to trace any button to the rows it changes.

```mermaid
flowchart LR
    P["Screen<br/>frontend/src/pages/*"] --> E["api/endpoints.js<br/>authApi, mailApi, …"]
    E --> R["Route<br/>backend/app/api/v1/*.py"]
    R --> D["deps: current user,<br/>require_role, get_scope"]
    D --> S["Service<br/>backend/app/services/*"]
    S --> M["Models<br/>backend/app/models/*"]
    M --> DB[(MySQL)]
```

Legend: **R** read · **W** insert/update · **A** also writes `audit_logs`.

## Public and account screens

| Screen (`pages/…`) | Endpoint | Tables |
|---|---|---|
| `public/SignUp` | `POST /auth/signup` | W `clients`, `users` |
| `public/VerifyOtp` | `POST /auth/verify-otp`, `/auth/resend-otp` | W `users` (OTP) |
| `public/SignIn` | `POST /auth/login`, `/refresh`, `/logout`, `GET /auth/me` | R/W `users`; W `refresh_tokens` |
| `public/PasswordPages` | `POST /auth/forgot-password`, `/auth/reset-password` | W `password_reset_tokens`, `users`, `refresh_tokens` · A |
| `public/AcceptInvite` | `GET /auth/invite-info`, `POST /auth/accept-invite` | R/W `dept_head_invites`; W `users`, `departments` · A |
| `public/Landing` → contact form, newsletter | `POST /public/contact` (`kind` = `contact` or `newsletter`, 5 per hour per IP) | W `contact_messages`, `notifications` (`ContactMessage` → every Admin) |
| `public/Watch`, `WhyHopMail`, `Privacy`, `Terms` | none | none (static pages; videos come from the `Videos/` folder via `vite.videos.js`) |
| Theme switch, tour | `PUT /auth/theme-preference`, `POST /auth/tutorial-seen` | W `users` |

## Client Head / Dept Head screens

| Screen (`pages/client/…`) | Endpoint | Tables |
|---|---|---|
| `SetupForm` | `POST /clients/setup`, `GET /clients/me`, `GET /profile/default`, `POST /auth/tutorial-seen` (from `/client/tutorial`) | W `clients`, `departments`, `classification_profiles`, `importance_levels`, `access_requests`, `notifications`, `users.tutorial_seen` · A |
| `AccessStatus`, `SetupForm`, `Settings` → company Gmail | `GET /oauth/google/start`, `/callback`, `POST /oauth/google/disconnect` | W `clients` (token, cursor) · A on disconnect |
| `Settings` → Dept Head Gmail | `GET /oauth/department/google/status`, `GET /oauth/department/google/start`, `POST /oauth/department/google/disconnect` (callback via `/oauth/google/callback`) | R/W `users.gmail_token_enc` |
| `Settings` → company | `PUT /clients/me`, `/clients/me/mail-access` | W `clients` · A |
| `Settings` → password | `POST /auth/change-password` | W `users`, `refresh_tokens` · A |
| `Dashboard`, `Analytics` | `GET /dashboard`, `GET /analytics`, `/analytics/report` | R `email_logs`, `departments`, `importance_levels`; W `report_exports` |
| `Mails` list | `GET /mails` | R `email_logs` + `email_user_state` (scoped) |
| Mail drawer | `GET /mails/{id}`, `/gmail-link` | R `email_logs`, `mail_feedback` |
| Mail drawer → correct | `PATCH /mails/{id}/feedback` | W `email_logs` (clears `forwarded_message_id`, increments `forward_route_version`, resets `forward_attempts` & retries forward on dept change), `mail_feedback`, `mail_daily_stats` |
| Mail drawer → confirm | `POST /mails/{id}/confirm-department` | W `email_logs`, `mail_feedback` |
| Mail drawer → retry | `POST /mails/{id}/retry-forward` | W `email_logs` · A |
| Read / star | `PATCH /mails/{id}/state` | W `email_user_state` |
| `ClassificationProfile` | `GET/PUT /profile`, `/limits`, `/versions`, `/restore`, `POST /profile/test` | W `classification_profiles`, `importance_levels`, `clients.active_profile_id` · A |
| `ClassificationProfile` → accuracy | `GET /profile/department-accuracy`, `POST /profile/calibration/apply` | R `email_logs`, `mail_feedback`; W `clients.dept_confidence_limit` · A |
| `ClassificationProfile` → reanalyze | `POST /profile/reanalyze`, `GET /profile/reanalyze/{id}` | W `analysis_jobs` · A |
| `Team` | `/team/*`, `PUT /clients/me/departments` | W `dept_head_invites`, `departments`, `users`, `refresh_tokens` · A |
| Bell (`NotificationBell`), `pages/Notifications` | `GET /notifications`, `POST /{id}/read`, `/read-all` | R/W `notifications` |
| `Settings` → notifications | `GET/PUT /notifications/preferences` | R/W `notification_prefs` |

## Admin screens

| Screen (`pages/admin/…`) | Endpoint | Tables |
|---|---|---|
| `Dashboard` | `GET /admin/dashboard` | R `clients`, `users`, `email_logs`, `access_requests` |
| `Requests` | `GET /admin/requests`, `POST …/approve`, `…/reject` | W `access_requests`, `clients`, `notifications` · A |
| `Clients` | `GET /admin/clients`, `/{id}`, `PATCH /admin/clients/{id}/access`, `DELETE /admin/clients/{id}` | W `clients.status` or deletes tenant rows (keeps `error_logs`, `audit_logs`) · A |
| `Analytics` | `GET /admin/analytics`, `/admin/report` | R `email_logs`, `llm_usage_logs`, … |
| `ErrorLogs` | `GET /admin/error-logs`, `/admin/error-logs/export` (CSV / Excel, today + yesterday) | R `error_logs` · A on export |
| `Messages` | `GET /admin/messages`, `/admin/messages/unread-count`, `PATCH /admin/messages/{id}` (New / Read / Archived) | R/W `contact_messages` · A |
| `NotificationEmails` | `GET /admin/notification-emails/failed`, `POST …/{id}/retry` | W `notifications` · A |
| `Settings` | `GET/PUT /admin/settings`, `/admin/audit-logs`, `/admin/llm-usage`, `/admin/error-logs`, `/admin/email-delivery-status`, `POST /admin/test-smtp` | W `settings` · A; R logs (basic error-log table alongside `ErrorLogs`) |
| `Settings` → admins | `GET/POST /admin/users`, `DELETE /admin/users/{id}` | W `users`, `refresh_tokens` · A |

## Worker: who owns which columns

| Module | Writes |
|---|---|
| `ai/poller.py` | `clients.last_error`, `error_logs` |
| `mail_reader.py` | reads Gmail; returns the new cursor |
| `log_writer.py` | INSERT `email_logs`; `clients.gmail_history_id`, `last_polled_at`, `last_error` |
| `analysis.py` + `department_decision.py` | `email_logs` decision and classification columns; `llm_usage_logs` |
| `forwarder.py`, `forward_retry.py` | `email_logs.routing_status`, `forwarded_message_id`, `error_text`, `forward_attempts` (reads `forward_route_version` to build distinct RFC Message-ID hashes) |
| `services/department_gmail.py` (API helper) | reads `users.gmail_token_enc` for Dept Head recipient thread lookup / inbox move |
| `notify.py` | INSERT `notifications` |
| `email_alerts.py` | `notifications.email_*` (sets `email_delivery_status='Failed'` on the first failed attempt; retries while `email_attempts < 5`) |
| `reanalyzer.py` | `analysis_jobs`, `email_logs`, `error_logs` |
| `cleanup.py` | `dept_head_invites`, `users` (OTP), token tables |
| `main.py` → `notification_service.send_due_digests` | `notification_prefs.last_digest_sent_at` |
| `main.py` → `error_log_service.purge_old` | DELETE old `error_logs` |

## Trace a button in 4 steps

1. Find the call in `frontend/src/api/endpoints.js` → URL.
2. Find the route in `backend/app/api/v1/<prefix>.py` → service function.
3. In the service, look for `db.add(…)`, assignments to model fields, and `db.commit()`.
4. Check the result: `SELECT … ORDER BY id DESC LIMIT 5` on the table (see [06](06-useful-queries.md)).
