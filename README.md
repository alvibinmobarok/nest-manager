# NestManager

Hostel and rental property management for Bangladesh: rooms and beds, bookings and
waitlists, tenancy contracts, monthly bills and online rent, repairs, chat, visitors at
the gate and complaints, in one web app for owners, managers, tenants, maintenance staff
and gatekeepers.

CSE470 Software Engineering, BRAC University, Section 08, Group 01.

| Member | ID | Module | Features |
|---|---|---|---|
| Sahid Hasan Mitul | 23101070 | Rooms & Booking | 1 Room search with map and live availability, 2 Booking request, approval and waitlist, 3 Roommate matching, 4 Property and room management, 5 Room transfer |
| Alvi Bin Mobarok | 23301353 | Tenancy | 6 Virtual room tour, 7 Tenancy contracts and renewal, 8 Check-in, move-out and security deposit, 9 Tenant profiles and documents, 10 Room assets and inventory |
| Aryan Ahmad Sharar | 23201108 | Billing & Payments | 11 Automated rent and utility billing, 12 Online rent payment and late fees, 13 Financial and occupancy dashboard, 14 Meal plans, 15 Property expenses |
| Md Ashfaqul Awal | 22201868 | Operations & Communication | 16 Maintenance work orders, 17 Real-time chat and building group, 18 Real-time notifications, 19 Visitor pre-approval and gate log, 20 Complaints and rule violations |


## Technology (approved by the course faculty)

- **Frontend:** React (Vite), React Router, Tailwind CSS, React Leaflet with OpenStreetMap, Recharts.
- **Backend:** FastAPI with SQLAlchemy, Pydantic, APScheduler and ReportLab.
- **Database and services:** Supabase Cloud (free tier): PostgreSQL, Auth, Realtime, Storage, Row Level Security.
- **Payments:** Stripe in test mode, called from FastAPI, confirmed by webhook.
- **Video tours:** WebRTC in the browser, signalled over Supabase Realtime.

All data changes go through FastAPI. React talks to Supabase directly only for
sign-in, realtime updates and file uploads.

## How the code is organised (MVC)

```
backend/app/
  models/     Model: SQLAlchemy tables, one file per feature area
  schemas/    Pydantic request and response shapes
  services/   business logic (rules, calculations, events, scheduled jobs)
  routers/    Controller: FastAPI endpoints, thin, call a service
  core/       shared plumbing: settings, database, sign-in, events, storage, realtime, scheduler
  seeds/      demo data, one file per feature
backend/tests/  one test file per feature (test_f01_search.py ... test_f20_complaints.py)
frontend/src/
  pages/<module>/   View: the pages of each team member's module
  components/       shared interface pieces (buttons, tables, dialogs, the key board)
  lib/              API client, sign-in, realtime, uploads, formatting, the feature registry
supabase/     SQL for Row Level Security, storage buckets and realtime policies, one file per feature
e2e/          browser tests across all modules
```

Every module plugs itself in; nobody edits a shared list to add a feature:

- The API imports every file in `models/`, `services/` and `routers/` at start-up
  (`app/main.py`), so a new feature's files are picked up automatically.
- Modules talk through events (`app/core/events.py`): when a bed is released the
  waitlist offers it to the next person, a transfer moves the contract, a tenant
  moving in joins the building's chat group, and every announced event becomes a
  notification, all without the modules importing each other. Billing collects
  charges from meal plans and fines through providers (`app/core/registry.py`).
- Each frontend feature ships a manifest, `pages/<module>/fNN-name.routes.jsx`,
  with its routes, menu entries, home-page cards and top-bar icons
  (`src/lib/registry.js` finds them). A feature can also add a panel to another
  feature's page through a named slot: the booking form (feature 2) appears on the
  room page (feature 1), and online payment (feature 12) on the bill page (feature 11).

## Run it on your computer

You need Python 3.12 or newer (checked on 3.12 to 3.15), Node.js 22 or newer (20.19
also works) and Git. Windows and Linux work the same way.

### In VS Code (recommended)

The repository includes a shared VS Code setup (`.vscode/`), so everyone runs and
checks the project the same way.

1. Open the repository folder in VS Code and install the recommended extensions when
   asked (Python, Python Debugger, Tailwind CSS IntelliSense).
2. Ctrl+Shift+P, **Python: Create Environment**, **Venv**, pick your Python, and tick
   `backend/requirements-dev.txt`. This creates `.venv/` and installs the backend packages.
3. Terminal > Run Task > **Install frontend packages**.
4. Terminal > Run Task > **Load demo data** (wipes the local database and refills it).
5. Run and Debug (Ctrl+Shift+D) > **NestManager: API + website** > Start. Open
   http://localhost:5173 and pick a demo account. API docs: http://localhost:8000/docs.
6. Before every push: Terminal > Run Task > **Check before push** (backend tests,
   then the frontend build). The Testing panel runs or debugs single tests.

### In a terminal

```bash
python -m venv .venv
source .venv/bin/activate            # fish: source .venv/bin/activate.fish
                                     # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r backend/requirements-dev.txt
cd backend
python -m app.seeds --reset          # demo data in backend/nestmanager.db
uvicorn app.main:app --reload        # http://localhost:8000/docs

# Website, in a second terminal
cd frontend
npm install
npm run dev                          # http://localhost:5173
```

On Windows, if PowerShell refuses to run `Activate.ps1` or `npm` because "running
scripts is disabled", run this once: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

With no `.env` the API runs in development mode: SQLite, demo sign-in (pick any demo
account on the sign-in page), files stored in `backend/storage_local/`, and a built-in
test checkout instead of Stripe. Demo accounts include the owner `owner@nestdemo.com`,
manager `manager@nestdemo.com`, tenant `tanvir@nestdemo.com`, plumber
`plumber@nestdemo.com` and gatekeeper `gate@nestdemo.com`.

## Tests

```bash
cd backend
pytest                                                  # every feature, SQLite in memory

# bash only:
TEST_DATABASE_URL=postgresql+psycopg://user:pass@localhost/nest_test pytest   # same tests on PostgreSQL
RLS_TEST_ADMIN_URL=postgresql+psycopg://postgres@localhost/postgres pytest tests/test_supabase_sql.py
```

The last line checks the Supabase SQL (who may read chat messages and
notifications, who may upload where, who may join a tour's video channel) on a plain
PostgreSQL that imitates Supabase. Browser tests are described in `e2e/README.md`.

## Put it online

1. **Supabase:** create a free project. In Authentication > Providers keep Email on.
   Copy the project URL, the publishable key and the secret key (Project Settings >
   API Keys) and the session-pooler connection string (Connect).
2. **API on Render:** New > Blueprint > this repository (`render.yaml`). Fill in
   `DATABASE_URL` (add `+psycopg` after `postgresql`), `SUPABASE_URL`,
   `SUPABASE_SECRET_KEY`, `BOOTSTRAP_OWNER_EMAIL`, `FRONTEND_URL`, `CORS_ORIGINS` and
   `PUBLIC_API_URL`. The first start creates the tables and switches on Row Level
   Security for every table.
3. **Supabase SQL:** from `backend/`, with the same `DATABASE_URL`, run
   `python -m app.supabase_setup` (or paste each file of `supabase/` into the SQL
   editor in order). This creates the storage buckets and the realtime policies.
4. **Website on Vercel:** import the repository, set the root directory to
   `frontend`, and add `VITE_API_URL` (the Render URL), `VITE_SUPABASE_URL` and
   `VITE_SUPABASE_PUBLISHABLE_KEY`.
5. **Stripe (test mode):** add `STRIPE_SECRET_KEY` (`sk_test_...`) and a webhook to
   `https://<api>/api/payments/webhook/stripe` for `checkout.session.completed`
   and `checkout.session.expired`, then `STRIPE_WEBHOOK_SECRET`. Live keys are
   refused. Pay with card `4242 4242 4242 4242`. (Stripe does not take Bangladeshi
   businesses, so this stays a test-mode demo; `PAYMENT_GATEWAY=mock` works without
   any account.)
6. **Scheduled jobs:** the free Render plan sleeps when idle, so the jobs that create
   monthly bills, add late fees and send reminders may not run on time. Ask a free
   service such as cron-job.org to call `POST https://<api>/api/jobs/<name>/run`
   with the header `X-Cron-Secret: <CRON_SECRET>`; the owner can also run them from
   Administration > Scheduled jobs. Supabase pauses free projects after a week
   without activity; open the site before a demo.

Secrets never go into the repository: copy `backend/.env.example` to `backend/.env`
and `frontend/.env.example` to `frontend/.env.local`. Only the publishable key goes
into the frontend.
