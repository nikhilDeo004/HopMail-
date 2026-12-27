# 04 · Access and scope

← [03 Screens, APIs and code map](03-screens-apis-and-code-map.md) · Next → [05 Migrations](05-migrations.md) · Code: `core/deps.py`, `core/scope.py`

Principle: **the database has no row-level security — the API adds the filter to every query.** Never query `email_logs` from a route without `apply_scope`.

## Three gates on every request

```mermaid
flowchart TD
    Q[Request with JWT] --> G1{"get_current_user<br/>token valid, user active?"}
    G1 -- no --> E401[401]
    G1 -- yes --> G2{"require_role<br/>role allowed?"}
    G2 -- no --> E403a[403]
    G2 -- yes --> G3{"require_active_client<br/>Admin, or clients.status = Active?"}
    G3 -- no --> E403b["403 company not active"]
    G3 -- yes --> SC["get_scope → apply_scope(stmt)"]
    SC --> SQL[(filtered SQL)]
```

## What `apply_scope` adds

| Role | WHERE added | Sees |
|---|---|---|
| Admin | nothing, or `client_id = :chosen` | All companies |
| ClientHead | `client_id = :own` | Whole company, all departments + General |
| DeptHead | `client_id = :own AND department_id = :own` | Own department only — **not** General |

The model must have `client_id` and `department_id` (true for `email_logs`).
A row outside scope returns **404**, not 403, so ids of other companies are not revealed.

## Role × action

| Action | Admin | Client Head | Dept Head |
|---|---|---|---|
| Approve companies, suspend/revoke, delete companies, settings, logs | ✓ | | |
| Read website messages (contact form, newsletter) | ✓ | | |
| Company setup, company Gmail, departments, team, profile, calibration, reanalysis | | ✓ | |
| Connect / disconnect own Dept Gmail (for Gmail links) | | | ✓ |
| Read mail, read/star, correct sentiment & importance | | ✓ | ✓ (own dept) |
| Correct / confirm department, retry forward | | ✓ | |
| Dashboard, analytics, reports | ✓ (all) | ✓ | ✓ (own dept) |
| Notifications and own preferences | ✓ | ✓ | ✓ |

Before approval a Client Head is in `SetupRequired` (while `clients.status = 'Pending'` with no `access_requests` row) or `Pending`, and can still use setup, Gmail connect and account endpoints. Scoped mail endpoints return 403 until `clients.status = 'Active'`. All `/admin/*` endpoints are protected at the router level by `dependencies=[Depends(require_role("Admin"))]` in `backend/app/api/v1/admin.py`.
