# 06 · Useful queries

← [05 Migrations](05-migrations.md) · Back to [Guide home](README.md)

Read-only SQL for local debugging (`docker compose exec mysql mysql -u router -p emailrouter`).
Replace `:client` with a `clients.id`. Times are UTC.

## Companies

```sql
-- Status, threshold, and polling health of every company
SELECT id, company_name, status, mail_provider,
       dept_confidence_limit,
       mail_token_enc IS NOT NULL AS gmail_connected,
       gmail_history_id, last_polled_at, last_error
FROM clients ORDER BY id;

-- Department Heads with optional Gmail OAuth connected
SELECT id, name, email, client_id, department_id,
       gmail_token_enc IS NOT NULL AS dept_gmail_connected
FROM users WHERE role = 'DeptHead' ORDER BY client_id, id;

-- Open approval requests
SELECT r.id, c.company_name, r.requested_at
FROM access_requests r JOIN clients c ON c.id = r.client_id
WHERE r.status = 'Pending' ORDER BY r.requested_at;
```

## Mail pipeline

```sql
-- Today's pipeline for one company
SELECT analysis_status, routing_status, COUNT(*) AS n
FROM email_logs
WHERE client_id = :client AND received_at >= CURRENT_DATE
GROUP BY analysis_status, routing_status;

-- Latest mail with final values (override wins)
SELECT e.id, e.received_at, e.subject,
       COALESCE(d.name, 'General')                AS department,
       COALESCE(e.sentiment_override, e.sentiment) AS sentiment,
       l.name                                       AS importance,
       e.dept_source, e.routing_status, e.needs_review, e.error_text
FROM email_logs e
LEFT JOIN departments d ON d.id = e.department_id
LEFT JOIN importance_levels l ON l.id = COALESCE(e.importance_override_id, e.importance_level_id)
WHERE e.client_id = :client
ORDER BY e.received_at DESC LIMIT 20;

-- Stuck or failing
SELECT id, subject, analysis_status, routing_status, forward_attempts,
       forward_route_version, error_text
FROM email_logs
WHERE client_id = :client
  AND (analysis_status IN ('Pending','Failed') OR routing_status = 'Failed')
ORDER BY id DESC;

-- Mail re-routed after a human department correction
SELECT id, subject, department_id, ai_dept_label, dept_label,
       routing_status, forward_route_version, forward_attempts, error_text
FROM email_logs
WHERE client_id = :client AND forward_route_version > 0
ORDER BY id DESC;

-- Review queue size
SELECT COUNT(*) FROM email_logs WHERE client_id = :client AND needs_review = 1;
```

## Classification quality

```sql
-- How departments were decided
SELECT dept_source, COUNT(*) n, ROUND(AVG(dept_confidence), 2) avg_conf
FROM email_logs WHERE client_id = :client GROUP BY dept_source;

-- Human corrections (AI → person)
SELECT field, old_value, new_value, COUNT(*) n
FROM mail_feedback WHERE client_id = :client AND old_value <> new_value
GROUP BY field, old_value, new_value ORDER BY n DESC;

-- Active profile and its levels
SELECT p.version, l.rank_order, l.name, l.notify, l.is_default
FROM clients c
JOIN classification_profiles p ON p.id = c.active_profile_id
JOIN importance_levels l ON l.profile_id = p.id
WHERE c.id = :client ORDER BY l.rank_order;

-- LLM health (last 24 h)
SELECT status, COUNT(*) n, ROUND(AVG(latency_ms)) avg_ms
FROM llm_usage_logs WHERE created_at > NOW() - INTERVAL 1 DAY GROUP BY status;
```

## Jobs, notifications, logs

```sql
SELECT id, status, total, done, failed, created_at, finished_at
FROM analysis_jobs WHERE client_id = :client ORDER BY id DESC LIMIT 5;

SELECT email_delivery_status, COUNT(*) FROM notifications GROUP BY email_delivery_status;

-- Only today and yesterday are kept (hourly cleanup)
SELECT created_at, source, level, client_id, message
FROM error_logs ORDER BY id DESC LIMIT 20;

-- Website messages (contact form and newsletter)
SELECT id, kind, name, email, status, created_at
FROM contact_messages ORDER BY id DESC LIMIT 20;

SELECT a.created_at, u.email, a.action, a.entity_type, a.entity_id
FROM audit_logs a LEFT JOIN users u ON u.id = a.actor_user_id
ORDER BY a.id DESC LIMIT 20;
```

## Integrity checks (should return 0 rows)

```sql
-- Soft link broken: client head missing
SELECT c.id FROM clients c LEFT JOIN users u ON u.id = c.head_user_id
WHERE c.head_user_id IS NOT NULL AND u.id IS NULL;

-- More than one active profile
SELECT client_id FROM classification_profiles WHERE is_active = 1
GROUP BY client_id HAVING COUNT(*) > 1;

-- Sent without a forward id
SELECT id FROM email_logs WHERE routing_status = 'Sent' AND forwarded_message_id IS NULL;

-- Soft link broken: department head missing
SELECT d.id, d.name FROM departments d LEFT JOIN users u ON u.id = d.head_user_id
WHERE d.head_user_id IS NOT NULL AND u.id IS NULL;
```

> **Note:** `mail_daily_stats` is currently write-only (dashboard and analytics read from `email_logs`), so do not treat it as the source of UI counts.

To reset a broken poll cursor (dev only): `UPDATE clients SET gmail_history_id = NULL WHERE id = :client;` — the next poll starts from *now*.
