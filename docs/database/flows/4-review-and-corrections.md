# Flow 4 · Review and corrections

← [3 Department decision](3-department-decision.md) · Next → [5 Notifications](5-notifications.md) · Code: `services/mail_service.py`, `services/profile_service.py`

Principle: **AI values are never overwritten by a person.** Human values go into override columns, and every change leaves a `mail_feedback` row that the classifier learns from.

## Correct a mail — `PATCH /mails/{id}/feedback`

```mermaid
flowchart TD
    U[User changes sentiment / importance / department] --> S{"in user's scope?"}
    S -- no --> E404[404]
    S -- yes --> W{field}
    W -- sentiment --> SO["sentiment_override<br/>+ mail_feedback"]
    W -- importance --> IO["importance_override_id<br/>+ mail_feedback"]
    W -- department --> CH{"Client Head?<br/>not yet Sent?"}
    CH -- no --> E403["403 / 409"]
    CH -- yes --> DO["department_id, dept_label<br/>(ai_dept_label kept) + mail_feedback"]
    DO --> G{new dept}
    G -- General --> RG["routing_status=General"]
    G -- department --> RF["routing_status=Failed<br/>forward_attempts=0"] --> RT["retry_forwarding() now"]
    SO & IO & RG & RT --> O["overridden_by, overridden_at<br/>needs_review=0 · COMMIT"]
    O --> ST["stats_service.refresh_day()<br/>→ mail_daily_stats"]
```

| Who | Sentiment / importance | Department |
|---|---|---|
| Client Head | ✓ | ✓ (only before the mail is `Sent`) |
| Dept Head | ✓ (own department's mail) | ✗ 403 |
| Admin | — `/mails` is for Client and Dept Heads only | — |

**Confirm** (`POST /mails/{id}/confirm-department`, Client Head): writes a `department` feedback row with `old_value = new_value` once, sets `overridden_*`, clears `needs_review`.

## Personal flags — `PATCH /mails/{id}/state`

Upsert `email_user_state (user_id, email_log_id)` → `is_read`, `is_starred`. No effect on other users.

## Tune the company — profile and calibration

```mermaid
flowchart LR
    FB[(mail_feedback)] --> ACC["GET /profile/department-accuracy<br/>AI label vs human label"]
    ACC --> REC["recommended threshold<br/>(≥ 10 reviewed examples)"]
    REC --> AP["POST /profile/calibration/apply<br/>clients.dept_confidence_limit · audit"]
    PR["PUT /profile"] --> NV["new profile version → active"]
    NV --> RA["POST /profile/reanalyze<br/>→ analysis_jobs (Queued)"]
```

- `POST /profile/test` classifies sample text with the draft profile — **writes nothing**.
- `POST /profile/versions/{v}/restore` copies version *v* into a new version.
- Reanalysis is processed by the worker: [flow 8](8-background-jobs.md#reanalysis).
