# 05 · Migrations

← [04 Access and scope](04-access-and-scope.md) · Next → [06 Useful queries](06-useful-queries.md) · Folder: `backend/alembic/versions/` · URL from `DATABASE_URL` (`alembic/env.py`)

Principle: **models describe the target, migrations are the only way to get there.** Never change a live table by hand.

## Chain (oldest → head)

```mermaid
flowchart TD
    A["6434e766010f<br/>initial tables (21)"] --> B["d7f4e8a291c6<br/>notification_prefs.last_digest_sent_at"]
    B --> C["c391b5e7fa20<br/>dedupe by Gmail id:<br/>+ uq_client_gmail_msg, − uq_client_msg"]
    C --> D["cf9011d14525<br/>notifications.email_delivery_status,<br/>email_attempts, email_last_error, email_sent_at"]
    D --> E["e8a43b9d2f10<br/>clients.dept_confidence_limit,<br/>departments.routing_keywords,<br/>email_logs ai_dept_label, dept_reason, dept_source,<br/>local/llm_dept_confidence, department_disagreement"]
    E --> F["b4ad52c9d731<br/>users.theme_preference"]
    F --> G["f3a1c7d9e2b4<br/>email_logs.forward_attempts"]
    G --> H["a7d3e9c1f5b2<br/>+ contact_messages table,<br/>notifications.type + ContactMessage"]
    H --> I["d6b2a9410fce<br/>expand 6 email columns<br/>VARCHAR(150) → VARCHAR(250)"]
    I --> J["e4a1c8d92b70<br/>+ users.gmail_token_enc"]
    J --> K["f1c8d3a6b920<br/>+ email_logs.forward_route_version"]
    K --> L["a9d2c6e4f180 · HEAD<br/>backfill forward_route_version = 1<br/>for pending corrected routes"]
```

### Downgrade safety notes

- `a7d3e9c1f5b2` (**destructive**): deletes rows from `notifications` where `type = 'ContactMessage'` before shrinking the `notify_type` enum.
- `d6b2a9410fce` (**lossy**): shrinks 6 email columns back from `VARCHAR(250)` to `VARCHAR(150)` (`clients.main_mail`, `clients.general_mail`, `departments.dept_mail`, `users.email`, `dept_head_invites.email`, `email_logs.sender`).
- `a9d2c6e4f180`: `downgrade()` is a no-op (`pass`).

## Everyday commands (from `backend/`, venv active)

| Goal | Command |
|---|---|
| Create / update all tables | `python -m alembic upgrade head` |
| Which revision is applied | `python -m alembic current` |
| Models and DB in sync? | `python -m alembic check` |
| History | `python -m alembic history` |
| Undo the last step (dev only) | `python -m alembic downgrade -1` |

Fresh setup order: `docker compose up -d` → `alembic upgrade head` → `python scripts/seed_settings.py` → `python scripts/create_admin.py`.

## Changing the schema

```mermaid
flowchart LR
    M["1. Edit model<br/>app/models/*.py"] --> G["2. alembic revision<br/>--autogenerate -m '…'"]
    G --> R["3. Read the file:<br/>types, defaults, indexes,<br/>data backfill"]
    R --> U["4. upgrade head<br/>on a copy / dev DB"]
    U --> T["5. pytest<br/>(SQLite)"]
    T --> D["6. Update these docs"]
```

Checklist:

- New NOT NULL column on a filled table → give a `server_default` (as `forward_attempts` uses `"0"`).
- Keep `down_revision` pointing at the current head; one head only.
- Use `BigIntPK` for high-volume ids and `utcnow` for times so SQLite tests still pass.
- Adding a setting? Add it to `settings_service.DEFAULTS` (+ `NUMERIC_RULES`) — no migration needed. (Note: `backend/scripts/seed_settings.py` currently seeds 9 of the 10 keys and omits `company_theme_default`, which still falls back to `"auto"` via `DEFAULTS`.)
- Enum values change → the migration must `ALTER` the MySQL `ENUM`; autogenerate often misses it.
