# FoodGuard AI — Implemented Features & Audit Status

Every feature below was traced across the React frontend, Django REST API, service layer, and PostgreSQL database.

**Status Legend:**
- **Complete**: Implemented end-to-end (UI + API + DB + permissions).
- **Partial**: Core backend/API exists, or part of the workflow works, but UI/integrations are incomplete or prototype-only.
- **UI Only / Placeholder**: UI exists without real data/backend support.
- **Not Working / Missing**: Broken, unimplemented, or blocked on missing pieces.

---

## 1. Authentication & User Management

| Feature | Accessible By | Status | Implementation Details |
|---|---|---|---|
| Email + Password Registration | Public (unauthenticated) | **Complete** | `POST /api/v1/auth/register/` (`Register.tsx`). Always creates `CUSTOMER` role; validates password strength, email uniqueness, and preferred language. Rate-limited (`10/min`). |
| JWT Login & Token Refresh | Public (unauthenticated) | **Complete** | `POST /api/v1/auth/login/` (`Login.tsx`) returns 30-min access + 7-day refresh JWT. Axios interceptor automatically refreshes expired tokens via `/api/v1/auth/token/refresh/` with rotation & blacklisting. |
| Logout (Token Blacklist) | All authenticated users | **Complete** | `POST /api/v1/auth/logout/` blacklists the refresh token in DB and clears `localStorage`. |
| Profile View & Edit | All authenticated users | **Complete** (minor UI bug) | `GET/PATCH /api/v1/auth/profile/` (`Profile.tsx`). Updates `first_name`, `last_name`, `phone`, `preferred_language`. **Note:** `Profile.tsx` hero banner hardcodes `t('role.customer')` instead of the user's actual role label, although the Account Details card shows the true role. |
| Role-Based Route & API Guards | All roles | **Complete** | Frontend `ProtectedRoute` / `GuestRoute` / `RoleGuard` + backend DRF permission classes (`IsCustomer`, `IsReviewer`, `IsAdmin`, `IsReviewerOrAdmin`, `IsRestaurantUser`). |

---

## 2. Restaurant Management & Claim Workflow

| Feature | Accessible By | Status | Implementation Details |
|---|---|---|---|
| List & Search Restaurants | All authenticated users | **Complete** | `GET /api/v1/restaurants/?search=`. Frontend `RestaurantSearchSelect` also performs multilingual cross-script matching across Indian cities/states/names. |
| Create Restaurant | `RESTAURANT_USER`, `ADMIN`, `CUSTOMER` (API) / `RESTAURANT_USER` (UI) | **Complete** | `POST /api/v1/restaurants/` (`RestaurantCreate.tsx`). Deduplicates active `(name, city)` matches (returns `200` with existing record). `RESTAURANT_USER`/`ADMIN` becomes owner; `CUSTOMER` creates unclaimed restaurant. |
| Edit / Deactivate Restaurant | Owner (`RESTAURANT_USER`) or `ADMIN` | **Complete** | `PATCH /api/v1/restaurants/<id>/` (`RestaurantEdit.tsx`). Owner cannot self-verify (`is_verified` blocked with `403`). |
| Claim Unclaimed Restaurant | `RESTAURANT_USER` | **Complete** | `POST /api/v1/restaurants/<id>/claim/` via modal in `RestaurantDashboard.tsx`. Transitions `claim_status` to `PENDING` and notifies reviewers/admins. |
| Approve / Reject Claim & Verify Restaurant | `REVIEWER`, `ADMIN` | **Complete** | `POST /api/v1/restaurants/<id>/approve-claim/`, `reject-claim/`, and `PATCH` `is_verified` / `is_active` in `ReviewerRestaurants.tsx`. |
| Restaurant Owner Complaint View/Response | `RESTAURANT_USER` | **Complete** | Verified restaurant owners see complaints for their restaurant in the restaurant dashboard and can submit official responses/corrective actions from `RestaurantComplaintDetail.tsx`. |

---

## 3. Food Safety Reports (Evidence Capture)

| Feature | Accessible By | Status | Implementation Details |
|---|---|---|---|
| Create Draft Report | `CUSTOMER` | **Complete** | `POST /api/v1/reports/` (`ReportCreate.tsx` or Step 1 of `ComplaintWizard.tsx`). Supports `multipart/form-data` image upload and optional `location_lat`/`location_lng`. |
| 4-Stage Image Upload Validation | `CUSTOMER` | **Complete** | `validate_report_image` checks extension (`.jpg/.jpeg/.png`), MIME type, size (`<= 5 MB`), and Pillow `Image.verify()`. Saved with UUID filename in `media/food_reports/`. |
| Edit / Delete Draft Report | `CUSTOMER` (owner, `DRAFT` only) | **Complete** | `PATCH`/`DELETE /api/v1/reports/<id>/` (`ReportEdit.tsx`, `ReportDetail.tsx`). Blocked (`403`) once submitted. |
| Submit Report (`DRAFT -> SUBMITTED`) | `CUSTOMER` (owner) | **Complete** | `POST /api/v1/reports/<id>/submit/` requires title, description, restaurant, and image. Notifies all `REVIEWER`/`ADMIN` users. |
| View Reports List & Detail | `CUSTOMER` (own), `REVIEWER`/`ADMIN` (all) | **Complete** | `ReportsList.tsx`, `ReportDetail.tsx`, `ReviewerReportsList.tsx`, `ReviewerReportDetail.tsx`. |
| GPS Location Capture & Map Preview | `CUSTOMER` (capture), `REVIEWER`/`ADMIN` (map view) | **Complete** | Browser Geolocation API in `ComplaintWizard.tsx` saves structured `location_lat`/`location_lng`; Leaflet + OpenStreetMap renders map in `ComplaintLocationMapCard.tsx`. (Simple `ReportForm.tsx` does not capture GPS). |

---

## 4. AI Visual Assessment

| Feature | Accessible By | Status | Implementation Details |
|---|---|---|---|
| Trigger & View AI Visual Assessment | `CUSTOMER` (own report), `REVIEWER`/`ADMIN` (any) | **Partial (real-model artifacts unavailable)** | `POST /api/v1/reports/<id>/analyze/` and `GET /api/v1/reports/<id>/analysis/` use the MobileNetV3 inference path when all trained artifacts and runtime dependencies exist. Missing artifacts/dependencies return `503 MODEL_NOT_AVAILABLE`; no mock success or synthetic fallback is saved. No validated real-food artifacts are committed; the synthetic geometric-shape generator is not used for deployment. |
| Mandatory Non-Certification Disclaimer | All viewers | **Complete** | `AIDisclaimer` component and backend messages explicitly clarify preliminary visual status only. |

---

## 5. Formal Complaints & Reviewer Workflow

| Feature | Accessible By | Status | Implementation Details |
|---|---|---|---|
| 5-Step Guided Complaint Wizard | `CUSTOMER` | **Complete** | `ComplaintWizard.tsx` (`/complaints/new`) chains: create `DRAFT` report -> submit report -> file formal complaint against it. |
| Simple Complaint Form | `CUSTOMER` | **Complete** | `ComplaintCreate.tsx` (`/complaints/new/simple`) files a complaint against an existing `SUBMITTED` report that has no complaint yet (1 complaint per report DB constraint). |
| Complaint Triage & Lifecycle Transitions | `REVIEWER`, `ADMIN` | **Complete** | `ReviewerComplaintsList.tsx` & `ReviewerComplaintDetail.tsx` (`PATCH /api/v1/complaints/<id>/`). Enforces state transitions: `SUBMITTED -> UNDER_REVIEW -> RESOLVED -> CLOSED`, or `UNDER_REVIEW -> REJECTED` (requires reason), or `UNDER_REVIEW -> SUBMITTED`. Allows priority & resolution notes updates. |
| Structured Complaint Investigation Workspace | `REVIEWER`, `ADMIN` | **Complete** | `ReviewerComplaintInvestigation.tsx` (`/reviewer/complaints/:id/investigation`) manages `ComplaintInvestigation` (`start`, `update` summary/findings/observations/evidence notes/actions/recommendation/remarks, `complete`, `history`). |
| Immutable Reviewer Audit Trail | `REVIEWER`, `ADMIN` | **Complete** | `ReviewerActivity` model + `GET /api/v1/complaints/activity/` (`ReviewerActivity.tsx`) records status changes, rejections, priority updates, escalations, and investigation steps. |

---

## 6. Escalation Systems (Two Separate Implementations)

| Feature | Accessible By | Status | Implementation Details |
|---|---|---|---|
| Internal 3-Tier Escalation and SLA Monitor (`escalation` app) | `REVIEWER`, `ADMIN` | **Complete** | `POST/GET/PATCH /api/v1/escalations/`; automatic priority-based deadline checks and escalation step-ups run through the scheduler. `/reviewer/escalations` provides SLA check, status/level/reassignment controls, resolution notes, and history. Row locking and fresh response history prevent stale-deadline and audit-response races. |
| Prototype 5-Level Food Safety Officer Routing (`food_safety_officers` app) | `CUSTOMER` (read-only seam), `ADMIN`/`REVIEWER` (backend/Django Admin) | **Partial (Prototype)** | New complaints route when a `RestaurantOfficerMapping` exists; automatic deadline escalation skips terminal complaints and assignment creation is idempotent under a complaint row lock. Customer `ComplaintDetail.tsx` renders `OfficerWorkflowSeam.tsx`. Officer configuration, holds, and mapping management remain in Django Admin/API rather than React. |

---

## 7. Satisfaction Feedback & Ratings

| Feature | Accessible By | Status | Implementation Details |
|---|---|---|---|
| Submit Rating & Comments | `CUSTOMER` (own `RESOLVED`/`CLOSED` complaints) | **Complete** | `POST /api/v1/feedback/` (`FeedbackForm.tsx`, 1–5 stars, 1 feedback per complaint). |
| View Own Feedback History | `CUSTOMER` | **Complete** | `GET /api/v1/feedback/` (`MyFeedback.tsx`) shows rating, comments, and moderation status (`PENDING`/`APPROVED`/`REJECTED`). |
| Moderate Feedback (`APPROVED`/`REJECTED`) | `REVIEWER`, `ADMIN` | **Complete** | `PATCH /api/v1/feedback/<id>/moderate/` is available in `/reviewer/feedback`; internal moderation notes are not returned by the customer-safe read serializer. |
| Restaurant Aggregated Rating | All authenticated users | **Complete** | `GET /api/v1/restaurants/<id>/rating/` aggregates only approved feedback; `RestaurantRatingSummary` renders the rating and empty/error states in customer and restaurant complaint details. |

---

## 8. Notifications, Analytics & Multilingual Support

| Feature | Accessible By | Status | Implementation Details |
|---|---|---|---|
| In-App Notifications | All authenticated users | **Complete** | `Notifications.tsx` (customer/restaurant user), `ReviewerNotifications.tsx` (reviewer/admin), plus `Topbar.tsx` unread badge. Polls `/api/v1/notifications/` every 60 seconds. Supports mark-read and mark-all-read. |
| Admin Analytics Dashboard | `ADMIN` (UI), `REVIEWER`/`ADMIN` (API) | **Complete** | `GET /api/v1/analytics/summary/` (`AdminDashboard.tsx`). Live SQL `COUNT` aggregations for reports, complaints, AI analyses, and restaurants pending verification. |
| Multilingual UI and backend static messages | Public + All authenticated users | **Partial** | Seven UI dictionaries (`en`, `te`, `hi`, `ta`, `kn`, `mr`, `ml`) have matching keys and persist/sync language preference. Backend static strings and supported notification templates cover all seven languages. Some legacy screens still contain hard-coded English text; user-entered content is preserved in its original language and is not machine translated. |
| Live User-Content Translation | All users | **Not Implemented (Stub)** | `TranslationService` uses `NullTranslationProvider` (`TRANSLATION_PROVIDER=none`), returning `status="unavailable"` and is never called anywhere. User descriptions remain in original language. |
