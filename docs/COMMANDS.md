# HopMail — commands

Run in PowerShell, starting from the project folder. All Docker commands are in [DOCKER.md](DOCKER.md).

## Start the project (every time)

**1. Database**: open **Docker Desktop** and wait until the bottom-left says **Engine running**. Then:
```powershell
docker compose up -d
docker compose ps
```
Wait until `hopmail-mysql` shows **(healthy)**, which takes up to a minute, then go on. To look inside the database, see [Docker and the database](#docker-and-the-database).

**2. API** (terminal 1)
```powershell
cd backend; .\venv\Scripts\Activate.ps1
python -m uvicorn app.main:app --reload --port 8000
```

**3. Worker** (terminal 2): reads Gmail, sorts mail, forwards it, sends alerts
```powershell
cd backend; .\venv\Scripts\Activate.ps1
python -m app.worker.main
```



**4. Web app** (terminal 3)
```powershell
cd frontend
npm run dev
```

**5. Ollama** (optional AI judge): usually already running in the background after it's installed.
```powershell
ollama serve
```

Open:
- App: http://localhost:5173
- API docs: http://localhost:8000/docs
- API health check: http://localhost:8000/health

The video pages (`/watch/...`, the setup tutorial and the dashboard videos) play files from the `Videos/` folder; `npm run dev` serves them directly.

Stop a terminal with **Ctrl+C**. To stop the database, run `docker compose down`. Your data is kept.

## Docker and the database

Docker runs two containers: `hopmail-mysql` (the database, port 3307) and `hopmail-redis` (started but not used).

### Start, check, stop

| Goal | Command |
|---|---|
| Start containers | `docker compose up -d` |
| Are they running and healthy? | `docker compose ps` |
| Follow MySQL logs (**Ctrl+C** to leave) | `docker compose logs -f mysql` |
| Restart MySQL | `docker compose restart mysql` |
| Stop containers (data kept) | `docker compose down` |
| Stop and **delete all data** (careful) | `docker compose down -v` |

### Open MySQL

Pick **one** way. Both log you in to the `emailrouter` database.

- **Docker Desktop:** go to Containers → **hopmail-mysql** → **Exec** tab. At `sh-5.1#` type:
  ```
  mysql -u router -prouterpass emailrouter
  ```
- **PowerShell** (from the project folder):
  ```powershell
  docker compose exec mysql mysql -u router -prouterpass emailrouter
  ```

When it works you'll see `mysql>`. Log in **once** per session; don't type the login again at `mysql>`.

### At `mysql>`, one command at a time

```sql
SHOW TABLES;
DESCRIBE clients;
SELECT id, company_name, status FROM clients;
SELECT id, name, email, role FROM users;
SELECT id, client_id, name, dept_mail FROM departments;
SELECT id, subject, routing_status, analysis_status FROM email_logs ORDER BY id DESC LIMIT 10;
SELECT id, user_id, type, title, is_read FROM notifications ORDER BY id DESC LIMIT 10;
SELECT id, kind, name, email, status FROM contact_messages ORDER BY id DESC LIMIT 10;
exit
```

| You see | Meaning | Do |
|---|---|---|
| `sh-5.1#` | Container shell, not logged in | Type the login command |
| `mysql>` | Logged in | Type SQL ending with `;` |
| `->` | MySQL waiting for the rest of a command | Type `;` and Enter, or `\c` to cancel |
| `ERROR 1064` | Not SQL (e.g. a docker command typed at `mysql>`) | Type only SQL at `mysql>` |
| `ERROR 1044 Access denied` | Typo in the login (extra character) | Retype the login exactly |

`exit` leaves MySQL and takes you back to `sh-5.1#`; type `exit` again (or close the tab) to leave the container.

### GUI tools (optional)

To browse tables in MySQL Workbench, DBeaver or VS Code, connect with: Host `127.0.0.1` · Port `3307` · User `router` · Password `routerpass` · Database `emailrouter`.

More queries: [database/06-useful-queries.md](database/06-useful-queries.md). These are the local development defaults from `docker-compose.yml`; never use them on a real server.

## First-time setup (once)

Start Docker Desktop, run `docker compose up -d`, and wait for MySQL to be **(healthy)** before running `alembic`.

```powershell
cd backend
python -m venv venv; .\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m alembic upgrade head
python scripts\seed_settings.py
python scripts\create_admin.py --email admin@example.com --name "Admin" --password "ChangeMe123!"
cd ..\frontend; npm ci
ollama pull llama3.1:8b
```

## After pulling new code

```powershell
cd backend; .\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m alembic upgrade head
cd ..\frontend; npm ci
```

## Tests

```powershell
cd backend; .\venv\Scripts\Activate.ps1; python -m pytest
cd frontend; npm test
```

## When something is wrong

| Problem | Command |
|---|---|
| Is the database up? | `docker compose ps` |
| Database logs | `docker compose logs mysql` |
| `docker` command not found, or "cannot connect" | Start Docker Desktop and wait for **Engine running** |
| Port 3307 already in use | `netstat -ano \| findstr :3307`, then stop that program |
| Check the database version | `cd backend; python -m alembic current` |
| Port 8000 already in use | `netstat -ano \| findstr :8000`, then `taskkill /PID <pid> /F` |
| Is Ollama installed and the model there? | `ollama list` |
