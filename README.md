# All-In-One

Headquarters for Quincy Mashava: projects, tasks, an in-app assistant, and a dashboard. Phase 1 only. Later phases are recorded in [spec/All-In-One-Spec-v2.md](spec/All-In-One-Spec-v2.md) (section 13 overrides the earlier open questions).

It is for Quincy, his staff, and his clients. Public registration is off. An admin invites people. Roles:

- **admin** sees everything in the organisation, invites users, and can delete projects.
- **staff** see projects they are assigned to, plus their own standalone tasks.
- **client** see only projects shared with them, and the tasks on those projects. They can comment. They cannot edit projects, tasks, notes, or AI output.

The data model has `organisation_id` so more than one organisation can be added later. Phase 1 uses one organisation, named Simone unless you change `ORGANISATION_NAME`.

## Decisions already made

- Calendar stays internal (task and milestone dates). `calendar_sources.provider` can later be `google` or `outlook`. There is no calendar page in Phase 1.
- Notifications are in-app now. Email sends only when `SMTP_HOST` is set.
- Money records use USD by default or ZiG, with an optional VAT/tax rate. No fiscal integration.
- The app is a responsive website and an installable PWA. No native mobile app.
- After Phase 1 the order is Business & Freelance, Sales & Marketing, Career, Media Studio, then reports and the GitHub command centre for `quincyomegamashava`.
- Media voiceovers, TikTok's official API, and Google/Outlook sync are later. Client business data may be sent to the AI. Passwords and API keys are never sent.

## Where the Caimex key goes

Put it in the repo-root `.env` as `CAIMEX_API_KEY`. The backend reads that file. The frontend never sees it. Leave `AI_PROVIDER=mock` to run without a key. To use Caimex:

```
AI_PROVIDER=caimex
CAIMEX_API_KEY=sk-or-...
CAIMEX_BASE_URL=https://api.caimex.ai/v1
CAIMEX_MODEL=caimex/auto
```

Restart the backend after changing `.env`. A monthly budget is `AI_MONTHLY_BUDGET_USD` (default 25). Usage is on the Settings page.

## Run with Docker

From the repo root, in Git Bash or any shell with Docker Desktop:

```bash
cp .env.example .env
# Edit .env: set ADMIN_EMAIL, ADMIN_PASSWORD (at least 10 characters), and SECRET_KEY.
docker compose up --build
```

Open http://localhost:3000 and sign in with `ADMIN_EMAIL` / `ADMIN_PASSWORD`. Postgres is on localhost:5432. The API is on http://localhost:8000. The first start creates the owner and the default categories. It does not reset the password on later starts.

Optional demo projects (marked DEMO DATA):

```bash
# in .env
SEED_DEMO=true
```

Remove them later from the backend container or the no-Docker venv:

```bash
python -m app.cli clear-demo
```

## Run on Windows without Docker

Use Git Bash. Install Python 3.12, Node.js 22, and PostgreSQL 16 (the EDB installer). This app does not use Laragon's MySQL.

Postgres, once, in Git Bash (adjust the path if PostgreSQL is not in `Program Files`):

```bash
"/c/Program Files/PostgreSQL/16/bin/psql.exe" -U postgres -c "CREATE USER allinone WITH PASSWORD 'allinone';"
"/c/Program Files/PostgreSQL/16/bin/psql.exe" -U postgres -c "CREATE DATABASE allinone OWNER allinone;"
```

App:

```bash
cd /path/to/all-in-one
cp .env.example .env
# Edit .env. Set ADMIN_EMAIL, ADMIN_PASSWORD, and DATABASE_URL if your Postgres user differs.
# Put the Caimex key in CAIMEX_API_KEY only when you want the live provider. Keep AI_PROVIDER=mock until then.

cd backend
python -m venv .venv
source .venv/Scripts/activate
pip install -r requirements.txt
alembic upgrade head
python -m app.cli seed
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Second Git Bash window:

```bash
cd /path/to/all-in-one/frontend
npm ci
npm run dev
```

Open http://localhost:3000.

Reset a password when email is not configured (venv active, from `backend/`):

```bash
python -m app.cli reset-password --email quincy@example.com --password 'a-new-password'
```

## Tests

Backend, with Postgres running and a database named `allinone_test` owned by `allinone`:

```bash
cd backend
source .venv/Scripts/activate   # Git Bash on Windows
# Linux/macOS: source .venv/bin/activate
pytest
```

Frontend:

```bash
cd frontend
npm test
```

The AI tests use the mock provider. They do not call Caimex.

## Production files (not deployed)

`docker-compose.prod.yml` and `Caddyfile` are ready for a later Ubuntu Lightsail host. Set a real `SECRET_KEY`, `DOMAIN`, and `POSTGRES_PASSWORD` before using them. Nothing in this repository has been deployed.

## Phase 1 boundaries

Included: sign-in, invitations, projects, tasks, comments, categories, milestones, notes, activity, in-app notifications, dashboard counts, the assistant, and project analysis.

Not included: subtasks, dependencies, recurring tasks, Kanban drag-and-drop, a calendar page, file uploads, Plan My Day, AI actions that write data, clients/invoices, career, marketing, media, reports export, and GitHub. The assistant cannot mark a task complete or delete anything.
