# FoodGuard AI — Project Overview

## What This Application Does
**FoodGuard AI** is a full-stack food-safety reporting and complaint-management platform designed for the Indian restaurant market. It enables customers to report food quality or hygiene issues with photographic evidence, receive a **preliminary AI visual assessment**, file formal complaints, and track how reviewers investigate and resolve those cases.

> **Important AI Disclaimer:** All AI analysis outputs are **preliminary visual assessments only**. They do **not** represent scientific food-safety certification, laboratory proof of contamination, regulatory enforcement, or medical advice. Human reviewers always make the final decision.

---

## Purpose & Target Users

The platform connects four distinct user roles:

| Role | Who They Are | Primary Purpose |
|---|---|---|
| **Customer** (`CUSTOMER`) | Everyday diners / citizens | Submit food safety reports with photos and optional GPS coordinates, run preliminary AI visual checks, file formal complaints, track progress, and leave satisfaction feedback. |
| **Restaurant User** (`RESTAURANT_USER`) | Restaurant owners / managers | Register new restaurants, claim ownership of existing/unclaimed restaurant listings, and update their restaurant details. |
| **Reviewer** (`REVIEWER`) | Food safety moderators / investigators | Triage incoming reports and complaints, trigger AI analysis, run structured investigations, change complaint statuses/priorities, escalate cases, approve/reject restaurant ownership claims, and verify restaurants. |
| **Admin** (`ADMIN`) | Platform administrators | Everything Reviewers can do, plus access to the aggregated Analytics Dashboard and Django Admin / backend APIs for configuring prototype Food Safety Officer escalation levels and mappings. |

---

## Overall Architecture

FoodGuard AI uses a **decoupled client-server architecture**:

```text
+-------------------------------------------------------------------+
|                     Frontend (React 19 SPA)                       |
|   Vite 8 · TypeScript · Tailwind CSS · TanStack Query · React     |
|   Router 7 · 7 Indian UI Languages (en, te, hi, ta, kn, mr, ml)   |
+---------------------------------+---------------------------------+
                                  | HTTPS / HTTP REST API (JSON + Multipart)
                                  | Auth: JWT Bearer Token in Authorization Header
                                  v
+-------------------------------------------------------------------+
|                 Backend (Django 5.2 + DRF 3.17)                   |
|   11 Django Apps · Service-Layer Pattern · SimpleJWT Auth         |
|   OpenAPI / Swagger (/api/docs/) · WhiteNoise Static Serving      |
+-----------------+-------------------------------+-----------------+
                  |                               |
                  v                               v
+---------------------------------+   +-----------------------------+
|     PostgreSQL 18 Database      |   |   AI Visual Assessment      |
|   Native Windows Service (5432) |   |   MobileNetV3-Small with a  |
|   Stores users, restaurants,    |   |   validated model bundle;   |
|   reports, complaints, etc.     |   |   absent -> HTTP 503        |
|                                 |   |   MODEL_NOT_AVAILABLE       |
+---------------------------------+   +-----------------------------+
```

---

## How Different Modules Communicate

### 1. Frontend ↔ Backend Communication
- The React frontend uses a centralized Axios HTTP client (`frontend/src/lib/http.ts`) pointing at `VITE_API_URL` (default `http://127.0.0.1:8000`, prefix `/api/v1`).
- **Authentication**: On login, the backend issues a short-lived **JWT access token** (30 minutes) and a **refresh token** (7 days). The frontend stores both in browser `localStorage` and attaches `Authorization: Bearer <access>` to every API request.
- **Automatic Token Refresh**: When an API call returns `401 Unauthorized`, the Axios response interceptor automatically calls `POST /api/v1/auth/token/refresh/` (with refresh-token rotation enabled) and retries the original request. If refresh fails, tokens are cleared and the user is logged out.
- **Server-State Caching**: `TanStack React Query` caches API responses, manages loading/error states, and invalidates related queries after mutations (e.g., submitting a report refreshes reports and notifications).

### 2. Backend App Modularity (Service-Layer Pattern)
The Django backend is split into **11 focused apps** under the project root. Views (`views.py`) stay thin—validating input via Serializers (`serializers.py`) and delegating business rules to Service classes (`services.py`):

| Django App | Responsibility | Communicates With |
|---|---|---|
| `config` | Global Django settings, root URL routing, `/healthz/` check | All apps |
| `users` | Custom email-based `User` model, roles, JWT login/register/logout/profile | Referenced as FK by nearly all apps |
| `restaurants` | Restaurant CRUD, ownership claim workflow (`UNCLAIMED -> PENDING -> CLAIMED`), verification | `users`, `notifications` |
| `food_reports` | Report creation (`DRAFT`), 4-stage Pillow image validation, optional GPS coordinates, `DRAFT -> SUBMITTED` state machine | `users`, `restaurants`, `notifications` |
| `ai_analysis` | Triggers/retrieves `AIAnalysis` (`1-to-1` with `FoodReport`); requires a complete validated model bundle and reports `MODEL_NOT_AVAILABLE` when unavailable | `food_reports`, `notifications`, `translation` |
| `complaints` | Formal complaints (`1` per submitted report), status/priority workflow, structured `ComplaintInvestigation`, immutable `ReviewerActivity` audit log | `food_reports`, `restaurants`, `users`, `notifications`, `food_safety_officers` |
| `escalation` | Internal 3-tier (`LEVEL_1`, `LEVEL_2`, `LEVEL_3`) escalation workflow (`PENDING -> IN_REVIEW -> RESOLVED -> CLOSED`) | `complaints`, `users`, `notifications` |
| `feedback` | Customer 1–5 star satisfaction ratings on `RESOLVED`/`CLOSED` complaints, moderation (`PENDING`/`APPROVED`/`REJECTED`), restaurant rating aggregation | `complaints`, `restaurants`, `users`, `notifications` |
| `notifications` | Synchronous database-backed in-app notifications for 12 event types; frontend polls every 60 seconds | `users`, `food_reports`, `complaints`, `translation` |
| `analytics` | Read-only SQL `COUNT` aggregations for `REVIEWER` and `ADMIN` dashboards | `food_reports`, `complaints`, `ai_analysis`, `restaurants` |
| `translation` | Static catalog (`strings.py`) for `en`/`te`/`hi` system messages + `TranslationService` interface (currently `NullTranslationProvider` returning `"unavailable"`) | `ai_analysis`, `notifications` |
| `food_safety_officers` | **Prototype** 5-level automated officer routing, SLA deadlines, hold/resume, and escalation audit events | `complaints`, `restaurants`, `users`, `notifications` |

### 3. Media & Static Files
- Uploaded food photos are validated via Pillow (`JPEG`/`PNG`, max 5 MB), stored on disk under `media/food_reports/<uuid>.<ext>`, and served by Django (`SERVE_MEDIA_VIA_DJANGO=True`).
- Static assets for Django Admin and Swagger/ReDoc UI are served via `WhiteNoiseMiddleware`.

### 4. Standalone ML & Data Tooling (`src/`)
- `src/ml/` and `src/data/` are standalone Python modules (not imported at runtime by Django unless training/generating datasets). When a complete, validated model bundle is provisioned and PyTorch is installed, `ai_analysis/inference.py` lazily imports PyTorch to run CPU inference. Without the required artifacts or runtime dependency, the API returns `503 MODEL_NOT_AVAILABLE`; it never substitutes a mock prediction.
