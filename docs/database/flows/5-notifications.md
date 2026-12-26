# Flow 5 · Notifications, alert emails, digests

← [4 Review and corrections](4-review-and-corrections.md) · Next → [6 Team invites](6-team-invites.md) · Code: `worker/notify.py`, `worker/email_alerts.py`, `services/notification_service.py`

![Notifications](../images/notifications.svg)

## Which events create a row

| Type | Created by | Recipients |
|---|---|---|
| `ImportantMail` | Mail pipeline — final level has `notify=1` | Client Head + that department's head |
| `NegativeMail` | Mail pipeline — final sentiment `Negative` (if not ImportantMail) | Same |
| `RequestPending` | Company setup | Every active Admin |
| `AccessDecision` | Approve / reject | Client Head |
| `ContactMessage` | Website contact form or newsletter (`POST /public/contact`) | Every active Admin |
| `Invite`, `SystemError`, `JobDone` | Defined and emailable, but nothing creates them today | — |

Account and website events (`RequestPending`, `AccessDecision`, `ContactMessage`) always queue an email when the API has email text, regardless of mail preferences.

One mail creates **at most one** notification per user (`ImportantMail` wins over `NegativeMail`), checked by `(user_id, email_log_id, type)`.

## Three channels, one row

```mermaid
flowchart LR
    N[(notifications row)] --> B["Bell<br/>GET /notifications<br/>POST /{id}/read, /read-all → is_read"]
    N --> E["Alert email · every 30 s<br/>email_delivery_status=Pending<br/>→ Sent / Failed (5 tries)"]
    N --> D["Digest · hourly<br/>rows in (last_digest_sent_at, now]<br/>Daily = 1 day, Weekly = 7 days"]
```

## Rules

- Alert email is queued only if the user's preference for that type is on (`email_important` / `email_negative`).
- Digest is sent only when SMTP is configured; otherwise it stays due and `last_digest_sent_at` does not move.
- Inactive users get nothing. A row is skipped entirely when the user turned off in-app, email **and** digest.
- Admin sees delivery health at `GET /admin/email-delivery-status` and failed rows at `/admin/notification-emails/failed`; *Retry* sets `Pending`, attempts `0`.
