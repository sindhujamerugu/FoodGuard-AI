# 🛡️ FoodGuard AI

**AI-powered food safety reporting and complaint management platform.**

Customers photograph food quality issues at restaurants, receive a preliminary AI visual assessment, and escalate concerns through a structured complaint and review workflow — with a React + TypeScript frontend supporting 7 languages and a Django REST Framework + PostgreSQL backend.

> ⚠️ **AI Disclaimer:** All AI results are a *preliminary visual assessment only*. They do **not** constitute scientific food-safety certification, proof of contamination, evidence of any regulatory violation, or medical/health advice.

---

## Table of Contents

1. [Completed Features Summary](#completed-features-summary)
2. [Tech Stack](#tech-stack)
3. [Architecture](#architecture)
4. [Django Backend Apps](#django-backend-apps)
5. [API Reference](#api-reference)
6. [Frontend Application](#frontend-application)
7. [AI / ML & Data Pipeline](#ai--ml--data-pipeline)
8. [Multilingual Support](#multilingual-support)
9. [Getting Started (Local Dev)](#getting-started-local-dev)
10. [Environment Variables](#environment-variables)
11. [Testing](#testing)
12. [Deployment](#deployment)
13. [Project Structure](#project-structure)
14. [Known Limitations & Uncommitted Work](#known-limitations--uncommitted-work)

---

## Completed Features Summary

### 1. Authentication & Role-Based Access (`users`)
- Custom email-based `User` model (`USERNAME_FIELD = "email"`, no username field) with 4 roles: `CUSTOMER`, `RESTAURANT_USER`, `REVIEWER`, `ADMIN`
- JWT authentication via SimpleJWT (30-minute access token, 7-day refresh token with rotation and blacklisting)
- Anonymous auth rate limiting (`10/min` on login/register via `ScopedRateThrottle`)
- Profile read/update endpoint (`GET` / `PATCH /api/v1/auth/profile/`) including `preferred_language` sync
- Management commands: `bootstrap_admin` (env-driven admin provisioning) and `create_dev_users`

### 2. Restaurant Management & Ownership Claims (`restaurants`)
- Restaurant directory with search (`?search=` across name, city, state) and duplicate detection on `(name, city)`
- Role-protected CRUD (`is_verified` restricted to `REVIEWER` / `ADMIN`)
- **Ownership claim workflow**: `UNCLAIMED → PENDING → CLAIMED`
  - Restaurant users submit claims (`POST /api/v1/restaurants/<id>/claim/`)
  - Reviewers/Admins approve or reject claims (`approve-claim/`, `reject-claim/`) with automatic customer/owner notifications
- Public/authenticated restaurant rating summary (`GET /api/v1/restaurants/<restaurant_id>/rating/`)
- Sample seeding via `seed_restaurants` management command

### 3. Food Safety Reports & Image Validation (`food_reports`)
- Customer report lifecycle: `DRAFT → SUBMITTED → UNDER_REVIEW → RESOLVED / CLOSED`
- Priorities: `LOW`, `MEDIUM`, `HIGH`, `CRITICAL`
- Image upload (JPEG/JPG/PNG, ≤5 MB app limit / 6 MB Django limit) validated by extension, content type, and Pillow readability verification
- Randomized UUID filenames (`food_reports/<uuid>.<ext>`) to prevent sequential URL guessing
- Editable/deletable only in `DRAFT` state; image required before `POST /submit/`

### 4. Preliminary AI Visual Assessment (`ai_analysis`)
- `OneToOneField` `AIAnalysis` record per `FoodReport` (idempotent update-or-create on re-analysis)
- MobileNetV3-Small 3-class visual classifier (`normal`, `spoilage_indicator`, `mold_like_growth`)
- Thread-safe singleton model loader with lazy PyTorch import (backend starts cleanly even without `torch` installed)
- Confidence threshold (`AI_CONFIDENCE_THRESHOLD`, default `0.70`): predictions below threshold are forced to `HUMAN_REVIEW`
- Automatic deterministic mock fallback when `model.pt` / `label_map.json` are absent
- Risk mapping: `normal → LOW`, `spoilage_indicator → HIGH`, `mold_like_growth → HIGH`
- Strict permission boundary: `RESTAURANT_USER` is explicitly denied AI analysis access

### 5. Formal Complaints & Restaurant Owner Responses (`complaints`)
- **Customer complaint filing**: one complaint per `FoodReport` (DB `UniqueConstraint`), only allowed against `SUBMITTED` reports
- `customer`, `restaurant`, and `original_language` derived server-side from `request.user` and the linked report
- Categories: `FOOD_QUALITY`, `SPOILAGE`, `FOREIGN_OBJECT`, `HYGIENE`, `TASTE_OR_ODOR`, `OTHER`
- Lifecycle: `SUBMITTED → UNDER_REVIEW → RESOLVED → CLOSED` (with `UNDER_REVIEW → SUBMITTED` revert support)
- **Restaurant Owner Complaint Portal** (`/api/v1/restaurant-complaints/`):
  - Scoped strictly to `restaurant.owner == request.user`
  - Excludes reviewer-only `resolution_notes` and customer PII (email/phone)
  - `ComplaintResponse` model allowing verified owners to submit and update a response per complaint (`POST` / `PATCH /respond/`) without altering complaint status or priority

### 6. Internal Escalation & Prototype Officer Routing (`escalation` & `food_safety_officers`)
- **Standard internal escalation (`escalation`)**: 3-tier platform review (`LEVEL_1`, `LEVEL_2`, `LEVEL_3`), lifecycle `PENDING → IN_REVIEW → RESOLVED → CLOSED`, restricted to `REVIEWER` / `ADMIN`
- **Prototype 5-level officer escalation workflow (`food_safety_officers`)**:
  - Configurable `EscalationLevel`, designation-based `PrototypeOfficer`, `RestaurantOfficerMapping`, `OfficerComplaintAssignment` (`ASSIGNED`, `UNDER_INVESTIGATION`, `ACTION_TAKEN`, `ESCALATED`, `RESOLVED`, `ON_HOLD`), and append-only `EscalationEvent` audit log
  - Hold/resume workflow that pauses deadlines and extends `effective_deadline` by `hold_duration_days`
  - Management command `check_escalation_deadlines` (`--dry-run` supported) to escalate overdue assignments
  - > ⚠️ **Prototype Disclaimer:** Internal workflow only — not connected to any real government authority or FSSAI official accounts.

### 7. Customer Satisfaction Feedback & Moderation (`feedback`)
- 1–5 star rating + verbatim comments for `RESOLVED` or `CLOSED` complaints (one feedback per complaint via DB `UniqueConstraint`)
- Moderation workflow (`PENDING`, `APPROVED`, `REJECTED`) with admin/reviewer `PATCH /api/v1/feedback/<id>/moderate/`
- Internal `moderation_note` never exposed to customers; customer notified on approval or rejection

### 8. In-App Notifications (`notifications`)
- Synchronous DB-backed notification rows (`GET /api/v1/notifications/`, `PATCH /api/v1/notifications/<id>/` to toggle `is_read`)
- 14 event types covering reports, AI analyses, complaints, internal escalations, prototype officer assignments/escalations, feedback submissions/moderation, and restaurant claim decisions
- Reviewer/Admin fan-out helper (`notify_reviewers_and_admins`)

### 9. Platform Analytics (`analytics`)
- `GET /api/v1/analytics/summary/` for `REVIEWER` / `ADMIN`
- Direct PostgreSQL `Count` aggregations (reports by status/priority, complaints by status/priority, AI analyses by status/risk, restaurant totals and pending-verification count)

### 10. Multilingual Architecture (`translation` + `frontend/src/i18n`)
- 7 languages defined across User preferences and UI dictionaries: `en`, `te`, `hi`, `ta`, `kn`, `mr`, `ml`
- `TranslationService` facade with `NullTranslationProvider` (`TRANSLATION_PROVIDER="none"`) returning `status="unavailable"` cleanly without fabricating translations
- Static backend catalog (`translation/strings.py`) for fixed AI/notification system messages in `en`, `te`, `hi`
- Frontend i18n with `467` translation keys in `en.ts`, `localStorage` persistence, and profile preference sync

### 11. Frontend React SPA (`frontend`)
- Role-guarded routing across Customer, Restaurant User, Reviewer, and Admin portals
- **Customer pages**: Dashboard (welcome hero, stats, recent reports/complaints, notifications widget, quick actions, AI banner), Reports CRUD + Submit + AI Analysis view, 5-step Guided `ComplaintWizard` (with geolocation capture & image upload) + `ComplaintCreate`, Complaints list & detail timeline, Notifications page, Feedback form & `MyFeedback` history, Language Settings page
- **Restaurant User pages**: Restaurant Dashboard (owned restaurants, pending/unclaimed claim modal), Create/Edit Restaurant, Restaurant Notifications (`RestaurantComplaintsList.tsx` component also implemented)
- **Reviewer / Admin pages**: Reviewer Dashboard (unified priority queue, filters, recent activity), Reviewer Reports/Complaints/Restaurants management, dedicated `AdminDashboard` backed by `/api/v1/analytics/summary/`

### 12. ML Training & Dataset Tooling (`src/ml`, `src/data`)
- Full PyTorch training CLI (`src/ml/train.py`) & evaluator (`src/ml/evaluate.py`) using MobileNetV3-Small
- Grouped stratified splitting by `item_id` (`src/ml/splitting.py`) and item-leakage checks (`src/data/dataset_tools/check_leakage.py`)
- Synthetic geometric dataset generator (`src/data/synthetic/generate_dataset.py`) and dataset ingestion/manifest validation scripts (`src/data/dataset_tools/`)

---

## Tech Stack

### Backend
| Layer | Technology |
|---|---|
| Framework | Django 5.2.17 + Django REST Framework 3.17.1 |
| Auth | `djangorestframework-simplejwt` 5.5.1 |
| Database | PostgreSQL 16 (`psycopg2-binary` 2.9.10, `dj-database-url` 3.0.1) |
| Static files | `whitenoise` 6.11.0 |
| WSGI server | `gunicorn` 23.0.0 |
| API Docs | `drf-spectacular` 0.28.0 (OpenAPI 3, Swagger UI, ReDoc) |
| Image processing | `Pillow` 11.3.0 |
| CORS | `django-cors-headers` 4.9.0 |

### AI / ML
| Layer | Technology |
|---|---|
| Model architecture | MobileNetV3-Small (`torchvision.models.mobilenet_v3_small`) |
| Framework | PyTorch (optional at runtime; `requirements-render.txt` for production CPU inference) |
| Classes | `normal`, `spoilage_indicator`, `mold_like_growth` |
| Confidence threshold | `0.70` (`AI_CONFIDENCE_THRESHOLD`) |
| Fallback | Deterministic `HUMAN_REVIEW` mock when model artifacts are absent |

### Frontend
| Layer | Technology |
|---|---|
| Framework | React 19.2.8 + TypeScript ~6.0.2 |
| Build | Vite 8.3.0 |
| Styling | Tailwind CSS 4.3.3 |
| Server State | TanStack React Query 5.103.2 |
| Forms & Validation | React Hook Form 7.88.0 + Zod 4.6.5 |
| Routing | React Router DOM 7.18.4 |
| HTTP Client | Axios 1.20.0 |
| Testing | Vitest 5.0.2 + React Testing Library 16.3.3 |

---

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                   Frontend (React 19 SPA)                   │
│  Vite · TypeScript · Tailwind · React Query · 7 Languages   │
└──────────────────────────────┬──────────────────────────────┘
                               │ REST API (JWT Bearer)
┌──────────────────────────────▼──────────────────────────────┐
│               Django 5.2 + DRF Backend (11 Apps)            │
│  OpenAPI Docs · Rate Limiting · WhiteNoise · Role Guards    │
└───────┬──────────────────────────────────────┬──────────────┘
        │                                      │
┌───────▼───────┐                    ┌─────────▼──────────┐
│ PostgreSQL 16 │                    │ AI Inference Engine│
│ (Port 5434    │                    │ MobileNetV3-Small  │
│  local dev)   │                    │ (or mock fallback) │
└───────────────┘                    └────────────────────┘
```

---

## Django Backend Apps

| App | Responsibility |
|---|---|
| `users` | Custom `User` model, JWT auth (`register`, `login`, `token/refresh`, `profile`, `logout`) |
| `restaurants` | Restaurant CRUD, search, ownership claim/approve/reject workflow, rating route |
| `food_reports` | Report creation, 4-stage image validation, `DRAFT → SUBMITTED` workflow |
| `ai_analysis` | `AIAnalysis` model, singleton MobileNetV3 inference + mock fallback |
| `complaints` | Customer complaints + `ComplaintResponse` owner portal (`/api/v1/restaurant-complaints/`) |
| `escalation` | Internal 3-tier escalation (`LEVEL_1/2/3`) for reviewers/admins |
| `food_safety_officers` | Prototype 5-level officer escalation workflow, hold/resume, deadline command |
| `feedback` | Customer satisfaction ratings (`1–5`), moderation (`PENDING`/`APPROVED`/`REJECTED`) |
| `notifications` | DB-backed notifications across 14 event types |
| `analytics` | Read-only PostgreSQL aggregations for `REVIEWER` / `ADMIN` |
| `translation` | `TranslationService` facade (`NullTranslationProvider`) + static `strings.py` catalog |
| `config` | Settings, root URLs, `/healthz/`, media serving |

---

## API Reference

All API routes are prefixed with `/api/v1/` unless noted.

### Interactive Docs & Utility
| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/healthz/` | Public | Container/DB health check |
| `GET` | `/api/schema/` | Public | OpenAPI 3 schema |
| `GET` | `/api/docs/` | Public | Swagger UI |
| `GET` | `/api/redoc/` | Public | ReDoc UI |

### Auth (`/api/v1/auth/`)
| Method | Path | Auth | Description |
|---|---|---|---|
| `POST` | `/api/v1/auth/register/` | Public | Register `CUSTOMER` account |
| `POST` | `/api/v1/auth/login/` | Public | Obtain JWT access + refresh tokens |
| `POST` | `/api/v1/auth/token/refresh/` | Public | Rotate refresh token |
| `GET` / `PATCH` | `/api/v1/auth/profile/` | JWT | View or update profile / language |
| `POST` | `/api/v1/auth/logout/` | JWT | Blacklist refresh token |

### Restaurants (`/api/v1/restaurants/`)
| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/api/v1/restaurants/` | JWT | List active restaurants (`?search=`) |
| `POST` | `/api/v1/restaurants/` | Authenticated | Create or reuse matching restaurant |
| `GET` | `/api/v1/restaurants/<id>/` | JWT | Restaurant detail |
| `PATCH` / `DELETE` | `/api/v1/restaurants/<id>/` | Owner / REVIEWER / ADMIN | Update or delete restaurant |
| `POST` | `/api/v1/restaurants/<id>/claim/` | RESTAURANT_USER | Submit ownership claim |
| `POST` | `/api/v1/restaurants/<id>/approve-claim/` | REVIEWER / ADMIN | Approve pending ownership claim |
| `POST` | `/api/v1/restaurants/<id>/reject-claim/` | REVIEWER / ADMIN | Reject pending ownership claim |
| `GET` | `/api/v1/restaurants/<restaurant_id>/rating/` | JWT | Restaurant feedback rating summary |

### Food Reports & AI Analysis (`/api/v1/reports/`)
| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/api/v1/reports/` | JWT | List reports (customer: own; reviewer/admin: all) |
| `POST` | `/api/v1/reports/` | CUSTOMER | Create `DRAFT` report |
| `GET` | `/api/v1/reports/<id>/` | Owner / REVIEWER / ADMIN | Report detail |
| `PATCH` / `DELETE` | `/api/v1/reports/<id>/` | Owner (`DRAFT` only) | Edit or delete draft |
| `POST` | `/api/v1/reports/<id>/submit/` | Owner (`DRAFT` only) | Submit report (`DRAFT → SUBMITTED`) |
| `POST` | `/api/v1/reports/<id>/analyze/` | Owner / REVIEWER / ADMIN | Run AI visual assessment |
| `GET` | `/api/v1/reports/<id>/analysis/` | Owner / REVIEWER / ADMIN | Get AI assessment result |

### Complaints (`/api/v1/complaints/` & `/api/v1/restaurant-complaints/`)
| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/api/v1/complaints/` | JWT | List complaints (scoped by role) |
| `POST` | `/api/v1/complaints/` | CUSTOMER | File complaint on a `SUBMITTED` report |
| `GET` | `/api/v1/complaints/<id>/` | Owner / REVIEWER / ADMIN | Complaint detail |
| `PATCH` | `/api/v1/complaints/<id>/` | REVIEWER / ADMIN | Update status, priority, resolution notes |
| `GET` | `/api/v1/restaurant-complaints/` | RESTAURANT_USER | List complaints for owned restaurants |
| `GET` | `/api/v1/restaurant-complaints/<id>/` | Owning RESTAURANT_USER | View complaint (no customer PII/reviewer notes) |
| `GET` / `POST` / `PATCH` | `/api/v1/restaurant-complaints/<id>/respond/` | Owning RESTAURANT_USER | Read, submit, or update owner response |

### Escalations & Prototype Food Safety Officers
| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` / `POST` | `/api/v1/escalations/` | REVIEWER / ADMIN | List or create internal escalation |
| `GET` / `PATCH` | `/api/v1/escalations/<id>/` | REVIEWER / ADMIN | Detail or update internal escalation |
| `GET` | `/api/v1/officer-assignments/<complaint_id>/` | Customer / Staff | View active prototype officer assignment |
| `GET` | `/api/v1/escalation-events/<complaint_id>/` | Customer / Staff | View complaint escalation audit trail |
| `GET` / `POST` | `/api/v1/officer-levels/` | ADMIN | Manage prototype escalation levels |
| `GET` / `PATCH` / `DELETE` | `/api/v1/officer-levels/<id>/` | ADMIN | Detail/update/delete level |
| `GET` / `POST` | `/api/v1/prototype-officers/` | ADMIN | Manage prototype officers |
| `GET` / `PATCH` / `DELETE` | `/api/v1/prototype-officers/<id>/` | ADMIN | Detail/update/delete officer |
| `GET` / `POST` | `/api/v1/restaurant-mappings/` | ADMIN | Map restaurants to Level-1 prototype officers |
| `GET` / `PATCH` / `DELETE` | `/api/v1/restaurant-mappings/<id>/` | ADMIN | Detail/update/delete mapping |
| `GET` | `/api/v1/officer-assignments/admin/` | REVIEWER / ADMIN | List all prototype assignments |
| `GET` / `PATCH` | `/api/v1/officer-assignments/admin/<id>/` | REVIEWER / ADMIN | View or update assignment |
| `POST` | `/api/v1/officer-assignments/admin/<id>/hold/` | REVIEWER / ADMIN | Place assignment on administrative hold |
| `POST` | `/api/v1/officer-assignments/admin/<id>/resume/` | REVIEWER / ADMIN | Resume held assignment & extend deadline |
| `POST` | `/api/v1/officer-assignments/admin/<id>/escalate/` | REVIEWER / ADMIN | Manually escalate assignment to next level |
| `GET` | `/api/v1/escalation-events/admin/` | REVIEWER / ADMIN | Admin escalation event log |

### Feedback, Notifications & Analytics
| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` / `POST` | `/api/v1/feedback/` | JWT / CUSTOMER | List feedback or submit rating (1–5) |
| `GET` | `/api/v1/feedback/<id>/` | Owner / REVIEWER / ADMIN | Feedback detail |
| `PATCH` | `/api/v1/feedback/<id>/moderate/` | REVIEWER / ADMIN | Approve or reject feedback |
| `GET` | `/api/v1/notifications/` | JWT | List authenticated user's notifications |
| `PATCH` | `/api/v1/notifications/<id>/` | Owner | Toggle `is_read` |
| `GET` | `/api/v1/analytics/summary/` | REVIEWER / ADMIN | Aggregated platform summary |

---

## Frontend Application

### Implemented Routes (`frontend/src/App.tsx`)

| Role | Routes |
|---|---|
| **Public / Guest** | `/` (`Landing`), `/login`, `/register` |
| **Shared (Auth)** | `/profile` |
| **Customer** | `/dashboard`, `/reports`, `/reports/new`, `/reports/:id`, `/reports/:id/edit`, `/reports/:id/ai-analysis`, `/complaints`, `/complaints/new` (`ComplaintWizard`), `/complaints/new/simple` (`ComplaintCreate`), `/complaints/:id`, `/notifications`, `/language-settings`, `/feedback/new`, `/my-feedback` |
| **Restaurant User** | `/restaurant`, `/restaurant/new`, `/restaurant/:id/edit`, `/restaurant/notifications` *(Note: `RestaurantComplaintsList.tsx` exists in `pages/restaurant/`)* |
| **Reviewer / Admin** | `/reviewer`, `/reviewer/reports`, `/reviewer/reports/:id`, `/reviewer/complaints`, `/reviewer/complaints/:id`, `/reviewer/restaurants` |
| **Admin only** | `/admin` (`AdminDashboard`) |

---

## AI / ML & Data Pipeline

### Inference (`ai_analysis/inference.py`)
- Reads `model.pt`, `label_map.json`, and `train_config.json` from `FOOD_QUALITY_MODEL_DIR` (`models/food_quality/` by default)
- Confidence threshold enforced via `AI_CONFIDENCE_THRESHOLD` (`0.70` default) → forces `risk = "HUMAN_REVIEW"` on low confidence or inference errors

### Training & Data Tooling (`src/ml/`, `src/data/`)
- **Default hyperparameters** (`src/ml/config.py`): `img_size=224`, `epochs=20`, `batch_size=32`, `learning_rate=3e-4`, `weight_decay=1e-4`, `optimizer="adamw"`, `split=70/15/15`, `freeze_backbone_epochs=3`, `early_stopping_patience=5`, `seed=42`
- **Synthetic dataset generator** (`src/data/synthetic/generate_dataset.py`) verifies end-to-end training & artifact compatibility without real food images

```bash
python -m src.data.synthetic.generate_dataset
python -m src.ml.train \
  --manifest data/synthetic/food_quality/manifest.jsonl \
  --data-root data \
  --output-dir models/food_quality \
  --img-size 128 \
  --epochs 12 \
  --batch-size 16 \
  --seed 20260927 \
  --device cpu
```

> ⚠️ The synthetic model tests pipeline execution only and does **not** represent real-world food-safety accuracy.

---

## Multilingual Support

| Code | Language | Frontend UI Dictionary | Backend `User.Language` |
|---|---|---|---|
| `en` | English | ✅ (`en.ts`, 467 keys) | ✅ |
| `te` | Telugu | ✅ (`te.ts`) | ✅ |
| `hi` | Hindi | ✅ (`hi.ts`) | ✅ |
| `ta` | Tamil | ✅ (`ta.ts`) | ✅ |
| `kn` | Kannada | ✅ (`kn.ts`) | ✅ |
| `mr` | Marathi | ✅ (`mr.ts`) | ✅ |
| `ml` | Malayalam | ✅ (`ml.ts`) | ✅ |

- User-entered text (report titles, descriptions, complaint descriptions, restaurant names) is always stored verbatim and never overwritten.
- `complaints/models.py` and `escalation/models.py` store `original_language` using the 6-language enum (`en`, `te`, `hi`, `ta`, `kn`, `mr`), while `users/models.py` and `feedback/models.py` include `ml`.

---

## Getting Started (Local Dev)

### Prerequisites
- Python 3.12+
- Node.js 20+ (with npm)
- Docker (for PostgreSQL 16)

### 1. Start PostgreSQL
```bash
docker compose up -d foodguard_db_new
```
Starts PostgreSQL 16 on port **5434** (`foodguard_db` / `foodguard_user` / `foodguard_password`).

### 2. Backend Setup
```bash
python -m venv .venv
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # macOS/Linux

pip install -r requirements.txt
copy .env.example .env        # or cp .env.example .env
python manage.py migrate
python manage.py bootstrap_admin
python manage.py create_dev_users      # optional dev accounts
python manage.py seed_restaurants      # optional sample restaurants
python manage.py runserver 8001
```
API docs at `http://127.0.0.1:8001/api/docs/`.

### 3. Frontend Setup
```bash
cd frontend
npm install
npm run dev
```
Frontend runs via Vite (`vite.config.ts`).

---

## Environment Variables

| Variable | Default (dev) | Description |
|---|---|---|
| `DJANGO_SECRET_KEY` | insecure dev key | Required real secret when `DJANGO_DEBUG=False` |
| `DJANGO_DEBUG` | `True` | Set `False` in production |
| `DJANGO_ALLOWED_HOSTS` | `127.0.0.1,localhost,testserver` | Comma-separated hostnames |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | *(empty)* | Comma-separated trusted HTTPS origins |
| `DATABASE_URL` | *(empty)* | Overrides individual DB settings when set |
| `DATABASE_NAME` | `foodguard_db` | PostgreSQL DB name |
| `DATABASE_USER` | `foodguard_user` | PostgreSQL user |
| `DATABASE_PASSWORD` | `foodguard_password` | PostgreSQL password |
| `DATABASE_HOST` | `127.0.0.1` | PostgreSQL host |
| `DATABASE_PORT` | `5434` | PostgreSQL port |
| `CORS_ALLOWED_ORIGINS` | localhost:3000–3003 | Allowed frontend origins |
| `FOOD_QUALITY_MODEL_DIR` | `models/food_quality/` | Model artifact folder |
| `AI_CONFIDENCE_THRESHOLD` | `0.70` | Low-confidence `HUMAN_REVIEW` cutoff |
| `TRANSLATION_PROVIDER` | `none` | Translation provider (`none` returns unavailable) |
| `SMS_PROVIDER` | `none` | SMS gateway (`none`, `msg91` for India DLT, or `twilio`) |
| `SMS_DEFAULT_COUNTRY_CODE` | `+91` | Country code prepended to 10-digit local mobile numbers |
| `SMS_REQUEST_TIMEOUT_SECONDS` | `5` | Outbound HTTP request timeout for SMS providers |
| `MSG91_AUTH_KEY` | *(empty)* | MSG91 Authkey when `SMS_PROVIDER=msg91` |
| `MSG91_TEMPLATE_ID` | *(empty)* | Approved India DLT template ID when `SMS_PROVIDER=msg91` |
| `MSG91_SENDER_ID` | *(empty)* | 6-character registered sender header (optional for Flow) |
| `MSG91_FLOW_URL` | MSG91 v5 URL | MSG91 Flow endpoint (`https://control.msg91.com/api/v5/flow`) |
| `TWILIO_ACCOUNT_SID` | *(empty)* | Twilio Account SID when `SMS_PROVIDER=twilio` |
| `TWILIO_AUTH_TOKEN` | *(empty)* | Twilio Auth Token when `SMS_PROVIDER=twilio` |
| `TWILIO_FROM_NUMBER` | *(empty)* | Twilio sender phone/number in E.164 when `SMS_PROVIDER=twilio` |
| `SERVE_MEDIA_VIA_DJANGO` | `True` | Serve `/media/` via Django (`False` behind CDN/nginx) |

### SMS Notification Setup (Complaint Resolution)
When a complaint transitions into `RESOLVED`, `ComplaintService.update()` queues an idempotent post-commit (`transaction.on_commit`) SMS via `NotificationService.send_complaint_resolved_sms()`.
- **India setup (MSG91 / TRAI DLT):** Register your Entity ID, Sender ID, and DLT template matching:
  `Your FoodGuard AI complaint ##complaint_id## has been marked as resolved. Log in to view the resolution details.`
  Set `SMS_PROVIDER=msg91`, `MSG91_AUTH_KEY`, `MSG91_TEMPLATE_ID`, and `MSG91_SENDER_ID` in environment variables.
- **Alternative (Twilio):** Set `SMS_PROVIDER=twilio`, `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, and `TWILIO_FROM_NUMBER`.
- **Unconfigured / Missing Phone:** Defaults to `SMS_PROVIDER=none`, recording `SMSDeliveryLog` as `SKIPPED_UNCONFIGURED`, `SKIPPED_NO_PHONE`, or `SKIPPED_INVALID_PHONE` without claiming delivery or blocking complaint resolution.

---

## Testing

### Backend & ML (requires PostgreSQL running on port 5434 for Django DB tests)
```bash
python manage.py test --verbosity 1

# DB-free suites:
python -m ai_analysis.test_inference
python -m unittest translation.test_strings ai_analysis.test_translation notifications.test_translation
python -m unittest discover -s src/data/dataset_tools/tests
python -m unittest discover -s src/ml/tests
```

### Frontend
```bash
cd frontend
npx tsc --noEmit      # TypeScript check
npm run lint          # oxlint
npm run test          # vitest run
npm run build         # tsc -b && vite build
```

---

## Deployment

- **Backend (Render)**: `render.yaml` Blueprint configures a Python web service (`requirements-render.txt`, gunicorn, WhiteNoise, `migrate`, `bootstrap_admin`, synthetic model generation during build, `/healthz/` check) and a managed PostgreSQL database. Full guide in `docs/deployment/DEPLOYMENT.md`.
- **Frontend (Vercel)**: `frontend/vercel.json` provides SPA routing rewrites.
- **Container alternative**: `Dockerfile` + `docker-compose.yml` (local Postgres + backend service).

---

## Project Structure

```
FoodGuard-AI/
├── config/                   # Django settings, root URLs, healthz, WSGI/ASGI
├── users/                    # Custom User, JWT auth, bootstrap/dev user commands
├── restaurants/              # Restaurant CRUD, claim/approve/reject, seeding
├── food_reports/             # Reports, Pillow image checks, submission workflow
├── ai_analysis/              # MobileNetV3 inference + mock fallback
├── complaints/               # Customer complaints + owner response portal
├── escalation/               # Internal 3-tier escalation workflow
├── food_safety_officers/     # Prototype 5-level escalation + deadline command
├── feedback/                 # Customer ratings + moderation workflow
├── notifications/            # 14-event DB notification system
├── analytics/                # DB Count summary aggregations
├── translation/              # TranslationService facade + static catalog
├── src/
│   ├── ml/                   # MobileNetV3 training, splitting, evaluation, tests
│   └── data/                 # Synthetic dataset generator + manifest/leakage tools
├── frontend/                 # React 19 + TS + Tailwind + Vitest SPA
├── docs/                     # Deployment, ML pipeline, dataset acquisition docs
├── docker-compose.yml
├── Dockerfile
├── render.yaml
├── requirements.txt
├── requirements-render.txt
└── manage.py
```

---

## Known Limitations & Uncommitted Work

- **No real food-trained ML model yet**: `models/food_quality/` uses synthetic training data for pipeline verification; real food dataset acquisition is planned in `docs/datasets/`.
- **Live translation provider not wired**: `TRANSLATION_PROVIDER` defaults to `"none"`; user-entered content is preserved verbatim without machine translation.
- **Ephemeral media on Render**: `/media/` uses local filesystem storage unless persistent disk or object storage (S3/R2/GCS) is attached.
- **Polling notifications**: No WebSocket/SSE infrastructure; clients poll `/api/v1/notifications/`.
- **Tests / workspace hygiene**:
  - `LanguageContext.test.tsx` still asserts the older 6-language / 288-key structure while the codebase now has 7 languages (`ml` added) and `467` keys in `en.ts`.
  - `Dashboard.test.tsx` needs syncing with the updated `Dashboard.tsx` layout/labels.
  - A stray nested `frontend/FoodGuard-AI/` directory is present in the working tree and causes duplicate Vitest discovery until cleaned up.
  - `RestaurantComplaintsList.tsx` exists in `frontend/src/pages/restaurant/` and is awaiting route wiring in `App.tsx`.
