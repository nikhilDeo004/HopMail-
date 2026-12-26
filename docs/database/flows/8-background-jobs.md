# Flow 8 · Background jobs: reanalysis, forward retry, cleanup

← [7 Login and sessions](7-auth-sessions.md) · Next → [03 Screens, APIs and code map](../03-screens-apis-and-code-map.md) · Code: `worker/main.py`, `reanalyzer.py`, `forward_retry.py`, `cleanup.py`

Principle: **every job is restart-safe** — it counts before it acts, and a crash leaves rows in a state the next run can resume.

```mermaid
flowchart LR
    W["worker/main.py<br/>BlockingScheduler"] --> P["gmail_poll<br/>≥ 5 s"]
    W --> E["email alerts<br/>30 s"]
    W --> R["reanalysis<br/>30 s"]
    W --> F["forward_retry<br/>5 min"]
    W --> D["digest<br/>1 h"]
    W --> C["cleanup<br/>03:15 daily"]
    W --> L["error_log_cleanup<br/>1 h"]
```

Full schedule: [01 Overview §6](../01-overview-and-data-flow.md#6-worker-schedule).

## Reanalysis

Started by `POST /profile/reanalyze` (date range in company time) → `analysis_jobs` row `Queued`.

```mermaid
stateDiagram-v2
    [*] --> Queued: API (total = matching mails)
    [*] --> Done: total = 0
    Queued --> Running: worker picks oldest
    Running --> Queued: worker restarted (done/failed reset)
    Running --> Done: failed = 0
    Running --> Failed: any mail failed, or client/profile missing
```

For each mail in range (`gmail_message_id` set, ordered by `received_at`): re-read the body from Gmail → `analyze_email(..., keep_routing=True)` → `done += 1`.
On error: mail `analysis_status=Failed`, `error_text`, `failed += 1`, `error_logs` row. **Never forwards again.** Poll progress: `GET /profile/reanalyze/{job_id}`.

## Forward retry

Every 5 min, up to 10 mails:

```sql
routing_status = 'Failed' AND forwarded_message_id IS NULL AND department_id IS NOT NULL
AND analysis_status = 'Done' AND forward_attempts < retry_forward_times   -- setting, default 3
AND client.status = 'Active' AND client.mail_token_enc IS NOT NULL
```

`forward_attempts + 1` is **committed before** Gmail is called, so a crash can't cause endless retries. Success → `Sent`; failure → stays `Failed` with `error_text` + `error_logs`.
Manual retry: `POST /mails/{id}/retry-forward`. A department correction resets `forward_attempts` to 0.

## Cleanup (daily 03:15, worker machine's local time)

| Table | Rule |
|---|---|
| `dept_head_invites` | `Pending` and `expires_at < now` → `Expired` |
| `users` | `otp_expires_at < now` → OTP columns cleared |
| `password_reset_tokens` | Deleted when expired, or used, more than 30 days ago |
| `refresh_tokens` | Deleted when expired, or revoked, more than 30 days ago |

## Error-log cleanup (hourly, from worker start)

`error_log_service.purge_old` deletes `error_logs` rows created before the start of **yesterday** in Asia/Kolkata time, so Admin → Error logs always holds today and yesterday only.

`email_logs`, `notifications`, `audit_logs`, `llm_usage_logs` and `contact_messages` are **not** purged automatically.
