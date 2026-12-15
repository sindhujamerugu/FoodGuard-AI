# FoodGuard AI — API Documentation

All API endpoints are mounted under `/api/v1/` unless noted as utility endpoints.
Interactive OpenAPI documentation is available locally when the backend is running:
- **Swagger UI**: `GET /api/docs/`
- **ReDoc**: `GET /api/redoc/`
- **OpenAPI JSON/YAML Schema**: `GET /api/schema/`

**Authentication**: Include `Authorization: Bearer <access_token>` header on all protected endpoints.

---

## 1. Utility & Health

| Method | Endpoint | Auth | Purpose | Response |
|---|---|---|---|---|
| `GET` | `/healthz/` | Public | Database connectivity health check | `200 {"status": "ok"}` or `503 {"status": "unavailable"}` |
| `GET` | `/api/schema/` | Public | OpenAPI 3.0 schema | Schema document |
| `GET` | `/api/docs/` | Public | Swagger UI | HTML |
| `GET` | `/api/redoc/` | Public | ReDoc UI | HTML |

---

## 2. Authentication & Profile (`/api/v1/auth/`)

| Method | Endpoint | Auth | Request Body | Response / Notes |
|---|---|---|---|---|
| `POST` | `/api/v1/auth/register/` | Public (10/min) | `{ email, password, first_name, last_name, phone?, preferred_language? }` | `201` user object (no password). Always creates `role: "CUSTOMER"`. |
| `POST` | `/api/v1/auth/login/` | Public (10/min) | `{ email, password }` | `200 { access, refresh, id, email, first_name, last_name, role, preferred_language }` or `401`. |
| `POST` | `/api/v1/auth/token/refresh/` | Public | `{ refresh }` | `200 { access, refresh }` (rotates & blacklists old refresh token). |
| `GET` | `/api/v1/auth/profile/` | JWT | — | `200` full user profile (`id, email, first_name, last_name, phone, role, preferred_language, is_active, date_joined, updated_at`). |
| `PATCH` | `/api/v1/auth/profile/` | JWT | Partial of `{ first_name, last_name, phone, preferred_language }` | `200` updated profile. Rejects unauthorized fields (`role`, `email`, `is_active`, etc.) with `400`. |
| `POST` | `/api/v1/auth/logout/` | JWT | `{ refresh }` | `200 {"detail": "Successfully logged out."}` — blacklists refresh token. |

---

## 3. Restaurants (`/api/v1/restaurants/`)

| Method | Endpoint | Auth / Role | Request Body / Params | Response / Notes |
|---|---|---|---|---|
| `GET` | `/api/v1/restaurants/` | JWT (Any) | Query `?search=` (matches name/city/state) | `200` array of active restaurants with nested `owner`, `claimed_by`, `claim_status`, `is_claimed`, `is_verified`, `is_active`. |
| `POST` | `/api/v1/restaurants/` | JWT (`RESTAURANT_USER`, `ADMIN`, `CUSTOMER`) | `{ name, description?, address, city, state, pincode, contact_email?, contact_phone?, is_active? }` | `201` created (or `200` if active `(name, city)` duplicate exists). `RESTAURANT_USER`/`ADMIN` becomes owner; `CUSTOMER` creates unclaimed. `REVIEWER` denied (`403`). |
| `GET` | `/api/v1/restaurants/<id>/` | JWT (Any) | — | `200` restaurant detail. |
| `PATCH` | `/api/v1/restaurants/<id>/` | Owner (`RESTAURANT_USER`) or `REVIEWER`/`ADMIN` | Partial restaurant fields (`is_verified` restricted to `REVIEWER`/`ADMIN`) | `200` updated restaurant (`403` if non-staff attempts to set `is_verified`). |
| `DELETE` | `/api/v1/restaurants/<id>/` | Owner or `ADMIN` | — | `204 No Content`. |
| `POST` | `/api/v1/restaurants/<id>/claim/` | `RESTAURANT_USER` | — | `200` sets `claimed_by = user`, `claim_status = PENDING`, notifies reviewers/admins. |
| `POST` | `/api/v1/restaurants/<id>/approve-claim/` | `REVIEWER`, `ADMIN` | — | `200` assigns `owner = claimed_by`, `claim_status = CLAIMED`, `is_verified = True`, notifies new owner. |
| `POST` | `/api/v1/restaurants/<id>/reject-claim/` | `REVIEWER`, `ADMIN` | `{ reason? }` | `200` clears `claimed_by`, resets `claim_status = UNCLAIMED`, notifies applicant. |
| `GET` | `/api/v1/restaurants/<restaurant_id>/rating/` | JWT (Any) | — | `200 { restaurant_id, restaurant_name, average_rating, total_ratings, distribution: {"1".."5"}, has_ratings }` (aggregates `APPROVED` feedback only). |

---

## 4. Food Reports (`/api/v1/reports/`)

| Method | Endpoint | Auth / Role | Request Body | Response / Notes |
|---|---|---|---|---|
| `GET` | `/api/v1/reports/` | `CUSTOMER` (own), `REVIEWER`/`ADMIN` (all) | — | `200` list of reports with absolute `image` URL, `location_lat`, `location_lng`, `status`, `priority`. |
| `POST` | `/api/v1/reports/` | `CUSTOMER` | `multipart/form-data` or JSON: `restaurant`, `title`, `description`, `image?` (`.jpg/.png <=5MB`), `location_lat?`, `location_lng?` (both or neither) | `201` created in `DRAFT` status (`priority: LOW`). |
| `GET` | `/api/v1/reports/<id>/` | Owner (`CUSTOMER`) or `REVIEWER`/`ADMIN` | — | `200` report detail (`RESTAURANT_USER` denied). |
| `PATCH` | `/api/v1/reports/<id>/` | Owner (`CUSTOMER`, `DRAFT` only) | Partial of `{ title, description, restaurant, image, location_lat, location_lng }` | `200` updated report. Rejects edits after submission or protected fields (`customer, status, priority`). |
| `DELETE` | `/api/v1/reports/<id>/` | Owner (`CUSTOMER`, `DRAFT` only) | — | `204 No Content`. |
| `POST` | `/api/v1/reports/<id>/submit/` | Owner (`CUSTOMER`) | Empty | `200` transitions `DRAFT -> SUBMITTED`. Requires title, description, restaurant, and image. Notifies all reviewers/admins. |

---

## 5. AI Visual Assessment (`/api/v1/reports/<report_id>/`)

| Method | Endpoint | Auth / Role | Request / Response |
|---|---|---|---|
| `POST` | `/api/v1/reports/<report_id>/analyze/` | Owner (`CUSTOMER`) or `REVIEWER`/`ADMIN` | Empty body. Requires `report.image`. Upserts `AIAnalysis` and notifies customer (`AI_ANALYSIS_COMPLETED`). Returns `200 { id, food_report, status, risk, confidence, concerns, message, localized_message, message_language, analyzed_at, model_name, model_version, created_at, updated_at }`. |
| `GET` | `/api/v1/reports/<report_id>/analysis/` | Owner (`CUSTOMER`) or `REVIEWER`/`ADMIN` | Returns existing `AIAnalysis` or `404` if not yet analyzed. |

---

## 6. Complaints, Investigations & Reviewer Activity (`/api/v1/complaints/`)

| Method | Endpoint | Auth / Role | Request Body / Params | Response / Notes |
|---|---|---|---|---|
| `GET` | `/api/v1/complaints/` | `CUSTOMER` (own), `REVIEWER`/`ADMIN` (all) | — | `200` array of complaints (`RESTAURANT_USER` receives `[]`). |
| `POST` | `/api/v1/complaints/` | `CUSTOMER` | `{ food_report, title, description, category }` | `201` complaint (`SUBMITTED`). Requires own `SUBMITTED` report with no existing complaint. Auto-notifies staff & verified restaurant owner, and attempts prototype officer auto-assignment. |
| `GET` | `/api/v1/complaints/<id>/` | Owner (`CUSTOMER`) or `REVIEWER`/`ADMIN` | — | `200` complaint detail. |
| `PATCH` | `/api/v1/complaints/<id>/` | `REVIEWER`, `ADMIN` | Partial of `{ status, priority, resolution_notes, rejection_reason }` | `200` updated complaint. Enforces state machine (`SUBMITTED -> UNDER_REVIEW -> RESOLVED -> CLOSED` or `UNDER_REVIEW -> REJECTED` with mandatory `rejection_reason`). Records `ReviewerActivity` and notifies customer. |
| `GET` | `/api/v1/complaints/activity/` | `REVIEWER`, `ADMIN` | Query `?action_type=`, `?search=`, `?ordering=-created_at|created_at`, `?page=1&page_size=20` | `200 { count, page, page_size, results: [...] }`. |
| `GET` | `/api/v1/complaints/<id>/investigation/` | `REVIEWER`, `ADMIN` | — | `200` investigation record, or `200 {"status": "NOT_STARTED", "detail": "..."}`. |
| `POST` | `/api/v1/complaints/<id>/investigation/start/` | `REVIEWER`, `ADMIN` | Empty | `201` creates/starts `ComplaintInvestigation` (`IN_PROGRESS`) and logs `ReviewerActivity`. |
| `PATCH` | `/api/v1/complaints/<id>/investigation/` | Assigned Investigator / `ADMIN` | `{ summary?, findings?, observations?, evidence_review_notes?, actions_taken?, recommendation?, remarks?, status? }` | `200` updated investigation (read-only once `COMPLETED`). |
| `POST` | `/api/v1/complaints/<id>/investigation/complete/` | Assigned Investigator / `ADMIN` | `{ summary, findings, actions_taken, recommendation, observations?, evidence_review_notes?, remarks? }` | `200` marks `COMPLETED`, sets `completed_at`, logs `ReviewerActivity`. |
| `GET` | `/api/v1/complaints/<id>/investigation/history/` | `REVIEWER`, `ADMIN` | — | `200 {"results": [...]}` filtered `ReviewerActivity` for investigation events. |

---

## 7. Internal Escalations (`/api/v1/escalations/`)

| Method | Endpoint | Auth / Role | Request Body | Response / Notes |
|---|---|---|---|---|
| `GET` | `/api/v1/escalations/` | `REVIEWER`, `ADMIN` | — | `200` array of internal escalations. |
| `POST` | `/api/v1/escalations/` | `REVIEWER`, `ADMIN` | `{ complaint, escalation_level? ("LEVEL_1"|"LEVEL_2"|"LEVEL_3"), reason, assigned_to? }` | `201` escalation (`PENDING`). Blocks resolved/closed complaints or duplicate active escalations. Logs `ReviewerActivity` and notifies assignee/staff. |
| `GET` | `/api/v1/escalations/<id>/` | `REVIEWER`, `ADMIN` | — | `200` escalation detail. |
| `PATCH` | `/api/v1/escalations/<id>/` | `REVIEWER`, `ADMIN` | Partial of `{ assigned_to, escalation_level, status, resolution_notes }` | `200` updated escalation (`PENDING -> IN_REVIEW -> RESOLVED -> CLOSED`). |

---

## 8. Feedback (`/api/v1/feedback/`)

| Method | Endpoint | Auth / Role | Request Body | Response / Notes |
|---|---|---|---|---|
| `GET` | `/api/v1/feedback/` | `CUSTOMER` (own), `REVIEWER`/`ADMIN` (all) | — | `200` array of feedback items (`moderation_note` is never exposed in `FeedbackReadSerializer`). |
| `POST` | `/api/v1/feedback/` | `CUSTOMER` | `{ complaint, rating (1..5), comments? }` | `201` feedback (`moderation_status: PENDING`). Requires own `RESOLVED` or `CLOSED` complaint, max 1 per complaint. |
| `GET` | `/api/v1/feedback/<id>/` | Owner (`CUSTOMER`) or `REVIEWER`/`ADMIN` | — | `200` feedback detail. |
| `PATCH` | `/api/v1/feedback/<id>/moderate/` | `REVIEWER`, `ADMIN` | `{ moderation_status ("PENDING"|"APPROVED"|"REJECTED"), moderation_note? }` | `200` updated feedback; notifies customer on `APPROVED`/`REJECTED`. |

---

## 9. Notifications (`/api/v1/notifications/`)

| Method | Endpoint | Auth | Request / Query Params | Response / Notes |
|---|---|---|---|---|
| `GET` | `/api/v1/notifications/` | JWT (Own only) | `?is_read=true|false`, `?category=complaints|escalations|reports|other`, `?event_type=`, `?ordering=`, `?page=&page_size=` | `200` array (or paginated `{ count, next, previous, results }` if `page`/`page_size` passed). Includes `localized_message` & `message_language`. |
| `GET` | `/api/v1/notifications/unread-count/` | JWT (Own only) | — | `200 {"unread_count": <int>}`. |
| `POST` | `/api/v1/notifications/mark-all-read/` | JWT (Own only) | Empty | `200 {"detail": "...", "updated_count": <int>}`. |
| `PATCH` | `/api/v1/notifications/<id>/` | Owner only | `{ is_read: boolean }` | `200` updated notification. |

---

## 10. Analytics (`/api/v1/analytics/`)

| Method | Endpoint | Auth / Role | Response |
|---|---|---|---|
| `GET` | `/api/v1/analytics/summary/` | `REVIEWER`, `ADMIN` | `200 { reports: { total, by_status, by_priority }, complaints: { total, by_status, by_priority }, ai_analysis: { by_status, by_risk }, restaurants: { total, pending_verification } }` |

---

## 11. Food Safety Officers — Prototype Workflow (`/api/v1/`)

| Method | Endpoint | Auth / Role | Purpose |
|---|---|---|---|
| `GET` | `/api/v1/officer-assignments/<complaint_id>/` | `CUSTOMER` (own) or `REVIEWER`/`ADMIN` | Active `OfficerComplaintAssignment` (`404` if none); excludes internal `investigation_notes`. |
| `GET` | `/api/v1/escalation-events/<complaint_id>/` | `CUSTOMER` (own) or `REVIEWER`/`ADMIN` | Public `EscalationEvent` timeline for the complaint. |
| `GET` / `POST` | `/api/v1/officer-levels/` | `ADMIN` | List or create configurable `EscalationLevel` definitions. |
| `GET` / `PATCH` | `/api/v1/officer-levels/<id>/` | `ADMIN` | Retrieve or update an `EscalationLevel`. |
| `GET` / `POST` | `/api/v1/prototype-officers/` | `ADMIN` | List or create `PrototypeOfficer` profiles (`user.role` must be `REVIEWER`/`ADMIN`). |
| `GET` / `PATCH` | `/api/v1/prototype-officers/<id>/` | `ADMIN` | Retrieve or update a `PrototypeOfficer`. |
| `GET` / `POST` | `/api/v1/restaurant-mappings/` | `ADMIN` | Map a restaurant to its Level-1 prototype officer. |
| `GET` / `PATCH` | `/api/v1/restaurant-mappings/<id>/` | `ADMIN` | Retrieve or update a `RestaurantOfficerMapping`. |
| `GET` | `/api/v1/officer-assignments/admin/` | `REVIEWER`, `ADMIN` | List all officer assignments (includes internal fields). |
| `GET` / `PATCH` | `/api/v1/officer-assignments/admin/<id>/` | `REVIEWER`, `ADMIN` | View or update `status`, `investigation_notes`, `action_taken`. |
| `POST` | `/api/v1/officer-assignments/admin/<id>/hold/` | `REVIEWER`, `ADMIN` | Pause deadline (`{ reason? }`). |
| `POST` | `/api/v1/officer-assignments/admin/<id>/resume/` | `REVIEWER`, `ADMIN` | Resume hold and extend deadline by days held. |
| `POST` | `/api/v1/officer-assignments/admin/<id>/escalate/` | `ADMIN` | Manually escalate assignment to next enabled level (`{ reason? }`). |
| `GET` | `/api/v1/escalation-events/admin/` | `REVIEWER`, `ADMIN` | Full escalation event audit log (`?complaint_id=`). |
