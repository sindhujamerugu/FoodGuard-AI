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
| Restaurant Owner Complaint View/Response | `RESTAURANT_USER` | **Not Working / Missing** | Despite README mentioning restaurant owners viewing/responding to complaints, `complaints/views.py` explicitly excludes `RESTAURANT_USER` from seeing complaints (`filter(customer=request.user)` returns 0 rows), and `RestaurantDashboard.tsx` has no complaints UI. Restaurant owners only receive a notification if their restaurant is verified & claimed. |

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
| Trigger & View AI Visual Assessment | `CUSTOMER` (own report), `REVIEWER`/`ADMIN` (any) | **Partial (Mock Mode locally)** | `POST /api/v1/reports/<id>/analyze/` & `GET /api/v1/reports/<id>/analysis/` (`ReportAIAnalysis.tsx`, `ReportDetail.tsx`, `AIReviewAssessment.tsx`). **Locally runs in Mock Mode** (`mock-foodguard-ai`, `risk: HUMAN_REVIEW`, `confidence: 0.0`) because `torch`/`torchvision` and `models/food_quality/model.pt` are not present. Even when trained via `render.yaml`, the repo only includes a synthetic geometric-shape generator, not a real food dataset. |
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
| Internal 3-Tier Escalation (`escalation` app) | `REVIEWER`, `ADMIN` | **Partial** | `POST/GET/PATCH /api/v1/escalations/`. Reviewers can **create** escalations via `EscalateCaseModal.tsx` (`LEVEL_1`/`2`/`3`), and `ReviewerComplaintDetail` displays escalation badge/timestamp, **but there is no UI page to list, manage, reassign, or resolve escalations** (`useUpdateEscalation` hook is unused in UI). |
| Prototype 5-Level Food Safety Officer Routing (`food_safety_officers` app) | `CUSTOMER` (read-only seam), `ADMIN`/`REVIEWER` (backend/Django Admin) | **Partial (Prototype)** | Auto-routes new complaints when a `RestaurantOfficerMapping` exists; customer `ComplaintDetail.tsx` renders `OfficerWorkflowSeam.tsx`. **No React UI exists** for admins/reviewers to manage levels, officers, mappings, holds, or escalations (must use Django `/admin/` or raw API). SLA escalation requires running `python manage.py check_escalation_deadlines` externally. |

---

## 7. Satisfaction Feedback & Ratings

| Feature | Accessible By | Status | Implementation Details |
|---|---|---|---|
| Submit Rating & Comments | `CUSTOMER` (own `RESOLVED`/`CLOSED` complaints) | **Complete** | `POST /api/v1/feedback/` (`FeedbackForm.tsx`, 1–5 stars, 1 feedback per complaint). |
| View Own Feedback History | `CUSTOMER` | **Complete** | `GET /api/v1/feedback/` (`MyFeedback.tsx`) shows rating, comments, and moderation status (`PENDING`/`APPROVED`/`REJECTED`). |
| Moderate Feedback (`APPROVED`/`REJECTED`) | `REVIEWER`, `ADMIN` | **Partial (Backend Only)** | `PATCH /api/v1/feedback/<id>/moderate/` exists and works in backend, **but there is NO frontend UI** for reviewers/admins to moderate feedback. |
| Restaurant Aggregated Rating | All authenticated users | **Partial (Backend Only)** | `GET /api/v1/restaurants/<id>/rating/` returns average & distribution of `APPROVED` feedback, **but no UI page or card calls it** (`useRestaurantRating` hook is unused). |

---

## 8. Notifications, Analytics & Multilingual Support

| Feature | Accessible By | Status | Implementation Details |
|---|---|---|---|
| In-App Notifications | All authenticated users | **Complete** | `Notifications.tsx` (customer), `ReviewerNotifications.tsx` (reviewer/admin), plus `Topbar.tsx` unread badge. Polls `/api/v1/notifications/` every 60 seconds. Supports mark-read and mark-all-read. **Note:** `RESTAURANT_USER` receives backend notifications on claim approval/rejection/complaints, but has no `/notifications` link in `RESTAURANT_NAV` and `RoleGuard` blocks them from `/notifications`! |
| Admin Analytics Dashboard | `ADMIN` (UI), `REVIEWER`/`ADMIN` (API) | **Complete** | `GET /api/v1/analytics/summary/` (`AdminDashboard.tsx`). Live SQL `COUNT` aggregations for reports, complaints, AI analyses, and restaurants pending verification. |
| Multilingual UI (i18n) | Public + All authenticated users | **Partial** | 7 UI languages supported in `LanguageContext.tsx` (`en`, `te`, `hi`, `ta`, `kn`, `mr`, `ml`) with `localStorage` persistence & backend `preferred_language` sync. However, many reviewer, restaurant, and feedback pages still use hardcoded English copy, `translation/strings.py` only covers `en`/`te`/`hi` for AI/3 notification types, and `LanguageSettings.tsx` (`/language-settings`) has no navigation link in sidebar/topbar. |
| Live User-Content Translation | All users | **Not Implemented (Stub)** | `TranslationService` uses `NullTranslationProvider` (`TRANSLATION_PROVIDER=none`), returning `status="unavailable"` and is never called anywhere. User descriptions remain in original language. |
