# FoodGuard AI — Windows Local Setup Guide (No Docker)

This guide explains how to install prerequisites, configure the database and environment variables, and run both the Django backend and React frontend natively on Windows.

---

## 1. Required Software

| Software | Version | Purpose |
|---|---|---|
| **Python** | `3.12+` (verified on `3.13.0`) | Runs the Django backend and ML tools |
| **PostgreSQL** | `16+` (verified on `18.4`) | Local relational database |
| **Node.js & npm** | `Node 20+` (verified on `v22.23.2` / `npm 10.9.8`) | Runs the Vite/React frontend |
| **Git** | Any recent version | Version control |

Docker Desktop is **not** required or used.

---

## 2. Database Setup (Native PostgreSQL on Windows)

1. Install **PostgreSQL** for Windows and ensure the Windows service (e.g., `postgresql-x64-18`) is running on default port **`5432`**.
2. Create the local database and user (if not already created) using `psql` or pgAdmin:
   ```sql
   CREATE USER foodguard_user WITH PASSWORD 'foodguard_password';
   CREATE DATABASE foodguard_db OWNER foodguard_user;
   ALTER USER foodguard_user CREATEDB; -- needed if you run `python manage.py test`
   ```
   *(Note: `ALTER USER ... CREATEDB` allows Django's test runner to create and destroy temporary test databases.)*

---

## 3. Backend Setup (Django)

Open PowerShell in the project root (`c:\Dev\FoodGuard AI\FoodGuard-AI`):

1. **Create & activate Python virtual environment** (skip creation if `.venv` already exists):
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```
2. **Install Python dependencies**:
   ```powershell
   pip install -r requirements.txt
   ```
3. **Configure environment variables**:
   Copy `.env.example` to `.env` (already created for local Windows dev):
   ```powershell
   Copy-Item .env.example .env
   ```
   Key `.env` values for local Windows development:
   ```ini
   DJANGO_DEBUG=True
   DJANGO_ALLOWED_HOSTS=127.0.0.1,localhost
   DATABASE_NAME=foodguard_db
   DATABASE_USER=foodguard_user
   DATABASE_PASSWORD=foodguard_password
   DATABASE_HOST=127.0.0.1
   DATABASE_PORT=5432
   CORS_ALLOWED_ORIGINS=http://localhost:3000,http://127.0.0.1:3000
   AI_CONFIDENCE_THRESHOLD=0.70
   TRANSLATION_PROVIDER=none
   SERVE_MEDIA_VIA_DJANGO=True
   ```
4. **Apply database migrations**:
   ```powershell
   python manage.py migrate
   ```
5. **(Optional) Seed dev accounts & sample restaurants**:
   ```powershell
   python manage.py create_dev_users
   python manage.py seed_restaurants
   ```
6. **Start the Django backend server**:
   ```powershell
   python manage.py runserver 8000
   ```
   - Health check: `http://127.0.0.1:8000/healthz/`
   - API base URL: `http://127.0.0.1:8000/api/v1/`
   - Swagger UI: `http://127.0.0.1:8000/api/docs/`

---

## 4. Frontend Setup (React + Vite)

Open a **second** PowerShell terminal:

```powershell
cd frontend
npm install
```

Ensure `frontend\.env.local` exists and points to the local backend:
```ini
VITE_API_URL=http://127.0.0.1:8000
```

Start the frontend development server:
```powershell
npm run dev
```

- Web app URL: `http://localhost:3000` (or `http://127.0.0.1:3000`)

---

## 5. Useful Verification Commands

- **Backend system check**:
  ```powershell
  .\.venv\Scripts\python.exe manage.py check
  ```
- **Backend Django tests** (requires `CREATEDB` privilege on `foodguard_user`):
  ```powershell
  .\.venv\Scripts\python.exe manage.py test users restaurants food_reports ai_analysis complaints escalation feedback notifications analytics translation food_safety_officers
  ```
- **Frontend typecheck + production build**:
  ```powershell
  cd frontend
  npm run build
  ```
- **Frontend unit tests**:
  ```powershell
  cd frontend
  npm run test
  ```

---

## 6. Troubleshooting Common Windows Errors

| Error | Cause | Fix |
|---|---|---|
| `connection to server at "127.0.0.1", port 5432 failed` | PostgreSQL Windows service is stopped | Open `services.msc`, start `postgresql-x64-18` (or your PostgreSQL service). |
| `permission denied to create database` during `manage.py test` | `foodguard_user` lacks `CREATEDB` role privilege | Run `ALTER USER foodguard_user CREATEDB;` as `postgres` superuser. |
| `ImproperlyConfigured: The SECRET_KEY setting must not be empty.` | `.env` has an uncommented blank `DJANGO_SECRET_KEY=` with older settings | Comment out `# DJANGO_SECRET_KEY=` in `.env` for local dev or provide a random value. |
| Frontend network/CORS errors in browser | `frontend/.env.local` port doesn't match `runserver` port or `CORS_ALLOWED_ORIGINS` | Ensure `VITE_API_URL=http://127.0.0.1:8000` and Django runs on `8000`. |
| AI analysis returns `MODEL_NOT_AVAILABLE` | Validated artifacts or the inference runtime are not configured locally | Expected until real model artifacts are supplied. Synthetic training artifacts are for pipeline tests only and must not be used for food assessments. |
| PowerShell script execution error activating `.venv` | Windows ExecutionPolicy restricts `.ps1` scripts | Run `.\.venv\Scripts\python.exe manage.py ...` directly, or run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`. |
