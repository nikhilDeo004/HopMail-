# HopMail — Docker commands

Docker runs the project's database. Run commands in PowerShell from the project folder (`D:\Abhyas\Email_Classifier_and_routing_system`).

| Container | What it is | Port |
|---|---|---|
| `hopmail-mysql` | MySQL 8.4 database `emailrouter` | 3307 (on your PC) → 3306 (inside) |
| `hopmail-redis` | Redis (started, not used by the app) | 6379 |

## 1. Start

1. Open **Docker Desktop**. Wait until the bottom-left says **Engine running**.
2. Start the containers:
   ```powershell
   docker compose up -d
   ```
3. Check them:
   ```powershell
   docker compose ps
   ```
   Wait until `hopmail-mysql` shows **(healthy)**, up to a minute. Then start the API, worker and web app ([COMMANDS.md](COMMANDS.md)).

## 2. Check and fix

| Goal | Command |
|---|---|
| List running containers | `docker compose ps` |
| MySQL logs | `docker compose logs mysql` |
| Follow logs live (**Ctrl+C** to leave) | `docker compose logs -f mysql` |
| Restart MySQL | `docker compose restart mysql` |
| Disk usage | `docker system df` |
| Is Docker running? | `docker info` |

## 3. Stop

| Goal | Command |
|---|---|
| Stop containers, **keep data** | `docker compose down` |
| Stop and **delete all data** (careful: tables and rows are gone) | `docker compose down -v` |

After `down -v`, rebuild the tables before using the app: in `backend` with the venv active, run `python -m alembic upgrade head`, `python scripts\seed_settings.py` and `python scripts\create_admin.py ...`.

## 4. Open MySQL

Pick **one** way.

**Docker Desktop:** Containers → **hopmail-mysql** → **Exec** tab. At `sh-5.1#` type:
```
mysql -u router -prouterpass emailrouter
```

**PowerShell:**
```powershell
docker compose exec mysql mysql -u router -prouterpass emailrouter
```

You're in when you see `mysql>`. Log in **once**; don't type the login again at `mysql>`.

## 5. At `mysql>`: one command at a time

```sql
SHOW TABLES;
DESCRIBE clients;
SELECT id, company_name, status FROM clients;
SELECT id, name, email, role FROM users;
SELECT id, client_id, name, dept_mail FROM departments;
SELECT id, subject, routing_status, analysis_status FROM email_logs ORDER BY id DESC LIMIT 10;
SELECT id, user_id, type, title, is_read FROM notifications ORDER BY id DESC LIMIT 10;
SELECT id, kind, name, email, status FROM contact_messages ORDER BY id DESC LIMIT 10;
```

Tip: end a query with `\G` instead of `;` to show wide rows as a list.

## 6. Log out

```
exit
```
That leaves MySQL (`Bye`, back at `sh-5.1#`). Type `exit` again, or close the tab, to leave the container.

## 7. Prompts and errors

| You see | Meaning | Do |
|---|---|---|
| `sh-5.1#` | Container shell, not logged in | Type the login command |
| `mysql>` | Logged in | Type SQL ending with `;` |
| `->` | MySQL is waiting for the rest of a command | Type `;` and Enter, or `\c` to cancel |
| `ERROR 1064` | Not SQL, e.g. a `docker` or `mysql -u` command typed at `mysql>` | Type only SQL at `mysql>` |
| `ERROR 1044 Access denied` | Typo in the login, e.g. an extra character | Retype the login exactly |
| `docker: command not found` / cannot connect | Docker Desktop not running | Start it, wait for **Engine running** |
| Port 3307 already in use | Another MySQL is running | `netstat -ano \| findstr :3307`, stop that program |

## 8. Backup and restore (optional)

```powershell
# Save a backup to backup.sql
docker compose exec mysql mysqldump --no-tablespaces -u router -prouterpass emailrouter > backup.sql
# Restore it
Get-Content backup.sql | docker compose exec -T mysql mysql -u router -prouterpass emailrouter
```

## 9. GUI tools (optional)

To browse tables in MySQL Workbench, DBeaver or VS Code, use: Host `127.0.0.1` · Port `3307` · User `router` · Password `routerpass` · Database `emailrouter`.

More queries: [database/06-useful-queries.md](database/06-useful-queries.md). These logins are the local development defaults from `docker-compose.yml`; never use them on a real server, and never share backups (they contain real data).
