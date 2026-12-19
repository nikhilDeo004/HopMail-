# HopMail

HopMail reads a connected company Gmail inbox, classifies incoming messages, and forwards department mail to the right team. Client Heads and Department Heads review mail in the web app. Platform Admins manage clients and monitor the service.

This guide is for running HopMail on your own Windows computer. It is a local development setup, not a public deployment guide.

To let a friend use the same live HopMail database over private Wi-Fi, or to create an independent offline copy, follow [the friend laptop setup guide](docs/FRIEND_LAPTOP_SETUP.md).

For the database schema, relationships, data flow, and screen/API-to-table map, start with the [database guide](docs/database/README.md).

## What HopMail can do

- **Client Head:** connect the company inbox, set up departments, invite Department Heads, review mail, correct classifications, and view client analytics.
- **Department Head:** review mail forwarded to their department and manage their notification preferences.
- **Platform Admin:** review client requests, manage access, and view platform health, routing, AI quality, notifications, usage, and error logs.
- **Background worker:** poll connected Gmail inboxes, analyze messages, forward department mail, deliver alerts, process reanalysis, and clean up expired records.

Classification uses the company’s department descriptions and routing phrases, a local department classifier, and Ollama when configured. Messages without a clear department match stay in the General inbox for review.

## Videos

The `Videos` folder holds HopMail's videos. Every **Watch** button opens the video on its own page, `/watch/<id>` (with a Back button). The web app streams the files straight from that folder at `/videos/<file>`; `npm run build` copies them into `frontend/dist/videos`. Keep the file names as they are: the app looks them up in `frontend/src/lib/videos.js`.

| Video | Length | Shown in the app |
|---|---|---|
| `HopMail_Ad_v2.mp4` | 2:00 | `/watch/film`, opened by **Watch the film** and **Watch** on the home page |
| `HopMail_Ad_1.mp4` | 1:27 | `/watch/film-short`, the *Short cut* switch on the film page |
| `HopMail_Setup_Tutorial_DRAFT.mp4` | 4:31 | Welcome page before setup, and **How setup works** on the setup page |
| `HopMail_Client_Head_Tour.mp4` | 3:06 | Client Head dashboard (**Tour**), and the "waiting for approval" page |
| `HopMail_Department_Head_Tour.mp4` | 1:55 | Department Head dashboard (**Tour**), and the "waiting for approval" page |
| `HopMail_Code_Flow_1_System_Map.mp4` | 2:33 | Admin dashboard (**System map**). Also a developer intro to the codebase |

To replace a video, overwrite the file with the same name. To add one, put it in `Videos`, add it to `frontend/src/lib/videos.js`, and add a poster image to `frontend/public/video-posters`.

## Requirements

- Windows with PowerShell
- Docker Desktop
- Python and `venv`
- Node.js and npm
- A Google Cloud project with the Gmail API enabled, if connecting Gmail
- Ollama running locally if the configured AI provider is Ollama (the default settings use `llama3.1:8b`)

## First-time setup

Run these commands from the project folder.

### 1. Start MySQL and Redis

```powershell
docker compose up -d
docker compose ps
```

Wait for MySQL to show as healthy.

### 2. Set up the backend environment

Create the backend environment file only if you do not already have one:

```powershell
if (-not (Test-Path .\backend\.env)) {
    Copy-Item .\backend\.env.example .\backend\.env
}
```

Open `backend\.env` and set your own `SECRET_KEY` and `FERNET_KEY`. Add your Google OAuth client ID and secret if you plan to connect Gmail. Keep this file private and do not commit it.

The example database URL is configured for the MySQL container in `docker-compose.yml`. The database credentials there are for local development only.

Install backend packages and create/update the database tables:

```powershell
cd .\backend
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m alembic upgrade head
```

If `backend\venv` already exists, activate it and run the install or migration commands as needed.

### 3. Set up the frontend

In `frontend\.env.local`, set:

```dotenv
VITE_API_URL=http://localhost:8000/api/v1
```

Then install frontend packages:

```powershell
cd ..\frontend
npm ci
```

## Start HopMail

Keep each process running in its own PowerShell terminal.

Open each terminal at the project folder.

**Terminal 1 — API**

```powershell
cd .\backend
.\venv\Scripts\Activate.ps1
python -m uvicorn app.main:app --reload --port 8000
```

**Terminal 2 — Gmail worker**

```powershell
cd .\backend
.\venv\Scripts\Activate.ps1
python -m app.worker.main
```

**Terminal 3 — web app**

```powershell
cd .\frontend
npm run dev
```

Open the web app at [http://localhost:5173](http://localhost:5173). Open the API documentation at [http://localhost:8000/docs](http://localhost:8000/docs). Stop a running process with **Ctrl+C**.

To stop the local database services, run this from the project folder:

```powershell
docker compose down
```

## Connect a company Gmail inbox

1. In Google Cloud Console, select the project that owns the OAuth client and enable the **Gmail API**.
2. Configure the OAuth consent screen. While the app is in testing mode, add every Google account that will connect HopMail as a **test user**.
3. In the OAuth client, add this authorized JavaScript origin:

   ```text
   http://localhost:5173
   ```

4. Add this authorized redirect URI:

   ```text
   http://localhost:8000/api/v1/oauth/google/callback
   ```

5. Put the OAuth client ID and secret in `backend\.env`. Make sure `GOOGLE_REDIRECT_URI` matches the redirect URI above exactly.
6. Sign in as the Client Head. During setup, enter the mailbox as the client’s **General mail** and click **Connect Gmail** with that same Google account (the Admin can approve the request only after Gmail is connected; if setup was already sent, use **Connect Gmail** on the status page). After approval you can reconnect or disconnect it in **Settings**.

Google may show an unverified-app warning while the consent screen is in testing mode. Only continue with accounts you added as test users and trust.

The worker polls connected inboxes using the configured interval (15 seconds by default). Check the worker terminal for polling errors or a successful polling-cycle message. Gmail OAuth is used to read and forward messages; SMTP settings below are for HopMail’s own OTP, invite, and notification emails.

## Configure HopMail email notifications

SMTP is optional. If `SMTP_USER` is blank, HopMail writes development mail messages to the backend logs instead of sending them.

To send real OTP, invitation, and alert emails, set `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, and `SMTP_FROM` in `backend\.env`. For Gmail SMTP, use a Google App Password when the account supports it; do not use the account’s normal Google password.

## Ollama

The currently implemented LLM connection is Ollama. The default settings use model `llama3.1:8b` at `http://127.0.0.1:11434`. Start Ollama and download the model once:

```powershell
ollama pull llama3.1:8b
```

The model and provider fields are shown in Admin system settings. If Ollama is unavailable, the local department classifier and configured routing phrases still run, but the Ollama part of classification will not.

## Demo data

Demo data is not required. `backend\scripts\seed_demo.py` creates synthetic demo accounts and sample messages, and refuses to run unless `ENV=dev`. Do not run it when you want a real-mail-only database. Running it does not remove any existing records. Back up the database before doing any manual cleanup.

## Local addresses

| Service | Address |
| --- | --- |
| Web app | http://localhost:5173 |
| API | http://localhost:8000 |
| API docs | http://localhost:8000/docs |
| API health | http://localhost:8000/health |
| MySQL | `127.0.0.1:3307` |
| Redis | `127.0.0.1:6379` |
