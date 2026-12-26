# Flow 2 · Mail pipeline: Gmail → `email_logs` → forward

← [1 Onboarding](1-onboarding.md) · Next → [3 Department decision](3-department-decision.md) · Code: `worker/ai/poller.py`, `mail_reader.py`, `log_writer.py`, `analysis.py`, `forwarder.py`, `notify.py`

![Mail pipeline](../images/mail-pipeline.svg)

## Three principles

1. **Save before work.** The `Pending` row is committed before the AI runs, so a crash never loses a message.
2. **Idempotent everywhere.** `uq_client_gmail_msg` stops duplicates; `forwarded_message_id` and the forward's own `Message-ID` header stop double forwards (the forwarder first searches Gmail's Sent folder for it).
3. **Cursor last.** `clients.gmail_history_id` moves only after every message in the batch is handled. If the batch fails, the next poll re-reads the same messages and (1)+(2) make that safe.

## Per message

```mermaid
flowchart TD
    M[Gmail message] --> Q{"row for (client_id,<br/>gmail_message_id)?"}
    Q -- no --> I["INSERT email_logs<br/>General / Pending · COMMIT"]
    Q -- "yes, Pending" --> A
    Q -- "yes, Done/Failed" --> SKIP[skip]
    I --> A["analyze_email()"]
    A -- ok --> D["analysis_status=Done · COMMIT<br/>(+ llm_usage_logs)"]
    A -- error --> F["analysis_status=Failed<br/>needs_review=1 · error_logs"]
    D --> FW{"forwarded_message_id empty<br/>and routing ≠ Failed?"}
    FW -- yes --> S["forward_email()"]
    FW -- no --> N
    S --> R["routing_status = Sent / General / Failed"]
    R --> N["create_mail_notifications() · COMMIT"]
```

## What sets `routing_status`

| Result | When | Extra columns |
|---|---|---|
| `General` | No department chosen | `error_text = NULL` |
| `Sent` | Forward sent (or found already in Sent) | `forwarded_message_id` |
| `Failed` | Department missing/inactive, `dept_mail` = connected inbox, or Gmail error | `error_text`, `error_logs` row → [forward retry](8-background-jobs.md#forward-retry) |

## Cursor cases (`mail_reader.fetch_new_messages`)

| State | Action |
|---|---|
| `gmail_history_id` NULL | Take Gmail's current history id; no backfill |
| Valid cursor | Gmail `history.list` since the cursor, INBOX additions only |
| Cursor expired (Gmail 404) | Search `in:inbox after:(last_polled_at − 2 min)` |
| Poll error | `clients.last_error` set; `error_logs` row only if the message changed; cursor unchanged |

Only `clients.status = 'Active'` with `mail_provider = 'gmail_oauth'` is polled.
