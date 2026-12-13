# Personal Productivity OS

A production-grade, single-user **Personal Productivity OS** (Progressive Web App) that automatically reads and synchronizes your master Excel timetable from `backend/data/master_timetable.xlsx`, tracks actual active time with a persistent server-timestamp stopwatch across devices, detects missed tasks with leave/holiday support, enforces detailed completion reports, and generates daily, weekly, and monthly analytics with full backups and exports.

---

## Core Architecture

- **Frontend (`frontend/`)**: React 19, TypeScript, Vite, Tailwind CSS, Lucide React, Recharts, React Router, Zustand, and PWA Service Worker (`public/sw.js`).
- **Backend (`backend/`)**: FastAPI, SQLAlchemy 2.0, Alembic migrations, Pydantic v2, PyJWT + bcrypt single-user authentication, `openpyxl` + `xlrd` Excel parser/exporter.
- **Database**: SQLite locally (`productivity_os.db`, WAL mode + foreign keys enabled) and PostgreSQL (`psycopg[binary]`) for production / Vercel deployment.

---

## Key Features

1. **Master Excel Source of Truth (`backend/data/master_timetable.xlsx`)**
   - Edit `backend/data/master_timetable.xlsx` directly in VS Code and deploy (or click **Sync Master Excel Now**).
   - Automatic SHA-256 change detection synchronizes future scheduled tasks, updates changed activities/timings, deduplicates rows, and retains version history + binary Excel snapshots in the database without ever overwriting historical tracking records.

2. **Single-User Cross-Device Tracking & Live Stopwatch**
   - Private single-owner login (public multi-user registration is disabled once the owner account exists).
   - Server-backed UTC timestamps (`started_at`, `last_resumed_at`, `accumulated_active_seconds`, `SessionEvent`) preserve elapsed active/paused time across refreshes, closed browsers, laptop, phone, and tablet, with offline queue sync (`/api/sessions/sync`).

3. **Missed Tasks, Leave / Holidays & Rescheduling**
   - Timestamp-based reconciliation (`reconcile_missed_tasks_for_date` + `/api/cron/reconcile`) marks uncompleted tasks past their end time + `MISSED_GRACE_MINUTES` (default 15 min) as `missed`.
   - Mark any date as **Personal Leave** or **Holiday** (tasks become `leave_exempt` and excluded from productive totals), reschedule tasks to another date/time, or manually update task status with a permanent audit log.

4. **Reports, Analytics & Backups**
   - Daily, weekly, and monthly analytics separating scheduled, effective non-leave planned, productive active, break, paused, missed, partially completed, and leave-exempt metrics.
   - Multi-sheet Excel export (6 sheets including Leave & Holidays), CSV export, and full JSON database backup (`GET /api/exports/backup`).

---

## Local Development Setup

1. Copy `.env.example` to `backend/.env` and configure `SECRET_KEY` (and optionally `OWNER_EMAIL` / `OWNER_PASSWORD`).
2. **Backend**:
   ```bash
   cd backend
   uv venv .venv
   .venv\Scripts\activate
   uv pip install -e ".[dev]"
   alembic upgrade head
   uvicorn app.main:app --reload --port 8000
   ```
3. **Frontend**:
   ```bash
   cd frontend
   npm install
   npm run dev
   ```
   Open `http://localhost:5173`.

---

## Automated Tests

```bash
# Backend (14 tests)
cd backend
.\.venv\Scripts\pytest.exe -v

# Frontend unit tests & production build
cd frontend
npm run test
npm run build
```

---

## Production Deployment (Vercel All-in-One)

This repository includes [vercel.json](vercel.json), [api/index.py](api/index.py), [requirements.txt](requirements.txt), and [backend/data/master_timetable.xlsx](backend/data/master_timetable.xlsx) configured for all-in-one Vercel deployment:

1. Provision a PostgreSQL database (e.g., **Neon**, **Supabase**, or **Vercel Postgres**).
2. Import this repo into **Vercel** (Root Directory: `.`).
3. Set Vercel Environment Variables:
   - `DATABASE_URL`: PostgreSQL connection string (`postgresql://...` or `postgresql+psycopg://...`)
   - `SECRET_KEY`: random 32+ char secret
   - Optional: `OWNER_EMAIL`, `OWNER_PASSWORD`, `OWNER_NAME`, `OWNER_TIMEZONE`, `MISSED_GRACE_MINUTES`, `CRON_SECRET`
4. Deploy. Verify `https://<your-app>.vercel.app/api/health` returns `"database_backend": "postgresql"`.
5. **Note on Vercel Serverless Limits:** Permanent background daemons do not run on Vercel serverless functions; missed-task detection uses automatic timestamp-based reconciliation on every request/app open, plus `GET/POST /api/cron/reconcile` for an external or Vercel scheduled cron trigger.
