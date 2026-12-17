# FoodGuard AI — Database Schema

FoodGuard AI uses **PostgreSQL 18** (managed via Django ORM across 11 apps). Below is the complete database schema extracted from Django models and migrations.

---

## Entity-Relationship Overview

```text
users_user
  ├──< restaurants_restaurant (owner_id, PROTECT; claimed_by_id, SET_NULL)
  ├──< food_reports_foodreport (customer_id, SET_NULL)
  ├──< complaints_complaint (customer_id, SET_NULL; rejected_by_id, SET_NULL)
  ├──< complaints_complaintinvestigation (investigator_id, assigned_reviewer_id, SET_NULL)
  ├──< complaints_revieweractivity (actor_id, SET_NULL)
  ├──< escalation_escalation (created_by_id, PROTECT; assigned_to_id, SET_NULL)
  ├──< feedback_feedback (customer_id, CASCADE)
  ├──< notifications_notification (recipient_id, CASCADE)
  └─── food_safety_officers_prototypeofficer (1:1 user_id, CASCADE)

restaurants_restaurant
  ├──< food_reports_foodreport (restaurant_id, PROTECT)
  ├──< complaints_complaint (restaurant_id, PROTECT)
  └─── food_safety_officers_restaurantofficermapping (1:1 restaurant_id, CASCADE)

food_reports_foodreport
  ├─── ai_analysis_aianalysis (1:1 food_report_id, CASCADE)
  └─── complaints_complaint (unique food_report_id, PROTECT — max 1 complaint/report)

complaints_complaint
  ├─── complaints_complaintinvestigation (1:1 complaint_id, CASCADE)
  ├──< complaints_revieweractivity (complaint_id, CASCADE)
  ├──< escalation_escalation (complaint_id, PROTECT)
  ├─── feedback_feedback (unique complaint_id, CASCADE — max 1 feedback/complaint)
  ├──< food_safety_officers_officercomplaintassignment (complaint_id, CASCADE)
  └──< food_safety_officers_escalationevent (complaint_id, CASCADE)
```

---

## Tables by App

### 1. `users_user` (`users.User`)
Custom `AbstractUser` with `username = None` (email is the login identifier).

| Column | Type | Constraints / Indexes | Notes |
|---|---|---|---|
| `id` | `BIGINT` (PK) | Auto-increment | Primary key |
| `password` | `VARCHAR(128)` | Not null | PBKDF2/Argon2 hashed password |
| `last_login` | `TIMESTAMP` | Nullable | Updated on token refresh/login |
| `is_superuser` | `BOOLEAN` | Default `False` | Django superuser flag |
| `email` | `VARCHAR(254)` | `UNIQUE`, `INDEX` | Unique login identifier (`USERNAME_FIELD`) |
| `first_name` | `VARCHAR(150)` | Not null | Required |
| `last_name` | `VARCHAR(150)` | Not null | Required |
| `phone` | `VARCHAR(20)` | Default `""` | Optional phone |
| `role` | `VARCHAR(20)` | `INDEX`, Default `CUSTOMER` | `CUSTOMER`, `RESTAURANT_USER`, `REVIEWER`, `ADMIN` |
| `preferred_language` | `VARCHAR(5)` | Default `en` | `en`, `te`, `hi`, `ta`, `kn`, `mr`, `ml` |
| `is_staff` | `BOOLEAN` | Default `False` | Django admin access |
| `is_active` | `BOOLEAN` | Default `True` | Soft deactivation flag |
| `date_joined` | `TIMESTAMP` | Auto | Account creation time |
| `updated_at` | `TIMESTAMP` | Auto-now | Last modification time |

*(Plus `django.contrib.auth`, `sessions`, `admin`, and `rest_framework_simplejwt.token_blacklist` tables: `token_blacklist_outstandingtoken`, `token_blacklist_blacklistedtoken`.)*

---

### 2. `restaurants_restaurant` (`restaurants.Restaurant`)

| Column | Type | Constraints / Indexes | Notes |
|---|---|---|---|
| `id` | `BIGINT` (PK) | Auto-increment | Primary key |
| `name` | `VARCHAR(255)` | Not null | Stored as entered |
| `description` | `TEXT` | Default `""` | Optional description |
| `address` | `TEXT` | Not null | Street address |
| `city` | `VARCHAR(100)` | `INDEX` (`restaurant_city_idx`) | City |
| `state` | `VARCHAR(100)` | `INDEX` (`restaurant_state_idx`) | State |
| `pincode` | `VARCHAR(10)` | Not null | 4–10 char postal code |
| `contact_email` | `VARCHAR(254)` | Default `""` | Optional |
| `contact_phone` | `VARCHAR(20)` | Default `""` | Optional |
| `owner_id` | `BIGINT` (FK → `users_user.id`) | Nullable, `ON DELETE PROTECT` | Set when created by owner or claim approved |
| `claimed_by_id` | `BIGINT` (FK → `users_user.id`) | Nullable, `ON DELETE SET NULL` | Pending claim requester |
| `claim_status` | `VARCHAR(20)` | `INDEX`, Default `UNCLAIMED` | `UNCLAIMED`, `PENDING`, `CLAIMED` (derived in `save()`) |
| `is_verified` | `BOOLEAN` | `INDEX`, Default `False` | Controlled only by `REVIEWER`/`ADMIN` |
| `is_active` | `BOOLEAN` | `INDEX`, Default `True` | Soft active toggle |
| `created_at` | `TIMESTAMP` | Auto | Created timestamp |
| `updated_at` | `TIMESTAMP` | Auto-now | Updated timestamp |

---

### 3. `food_reports_foodreport` (`food_reports.FoodReport`)

| Column | Type | Constraints / Indexes | Notes |
|---|---|---|---|
| `id` | `BIGINT` (PK) | Auto-increment | Primary key |
| `customer_id` | `BIGINT` (FK → `users_user.id`) | Nullable, `INDEX`, `ON DELETE SET NULL` | Derived from `request.user` |
| `restaurant_id` | `BIGINT` (FK → `restaurants_restaurant.id`) | Not null, `INDEX`, `ON DELETE PROTECT` | Target restaurant |
| `title` | `VARCHAR(255)` | Not null | Food item / report title |
| `description` | `TEXT` | Not null | Detailed description |
| `image` | `VARCHAR(100)` | Nullable | Path `food_reports/<uuid>.<ext>` |
| `location_lat` | `NUMERIC(9, 6)` | Nullable | Browser GPS latitude (`-90..90`) |
| `location_lng` | `NUMERIC(10, 6)` | Nullable | Browser GPS longitude (`-180..180`) |
| `status` | `VARCHAR(20)` | `INDEX`, Default `DRAFT` | `DRAFT`, `SUBMITTED`, `UNDER_REVIEW`, `RESOLVED`, `CLOSED` |
| `priority` | `VARCHAR(10)` | `INDEX`, Default `LOW` | `LOW`, `MEDIUM`, `HIGH`, `CRITICAL` |
| `created_at` | `TIMESTAMP` | `INDEX`, Auto | Created timestamp |
| `updated_at` | `TIMESTAMP` | Auto-now | Updated timestamp |

---

### 4. `ai_analysis_aianalysis` (`ai_analysis.AIAnalysis`)

| Column | Type | Constraints / Indexes | Notes |
|---|---|---|---|
| `id` | `BIGINT` (PK) | Auto-increment | Primary key |
| `food_report_id` | `BIGINT` (FK → `food_reports_foodreport.id`) | `UNIQUE` (1:1), `ON DELETE CASCADE` | Upserted on re-analysis |
| `status` | `VARCHAR(20)` | `INDEX`, Default `PENDING` | `PENDING`, `PROCESSING`, `COMPLETED`, `FAILED` |
| `risk` | `VARCHAR(20)` | `INDEX`, Default `LOW` | `LOW`, `MEDIUM`, `HIGH`, `HUMAN_REVIEW` |
| `confidence` | `NUMERIC(4, 3)` | Default `0.0`, `0.0..1.0` | Model confidence score |
| `concerns` | `JSONB` | Default `[]` | List of concern label strings |
| `message` | `TEXT` | Default `""` | Canonical English assessment message |
| `analyzed_at` | `TIMESTAMP` | Nullable | Completion time |
| `model_name` | `VARCHAR(100)` | Blank until a real model runs | e.g., `foodguard-quality-v1` |
| `model_version` | `VARCHAR(50)` | Blank until a real model runs | Model version string |
| `created_at` | `TIMESTAMP` | Auto | Created timestamp |
| `updated_at` | `TIMESTAMP` | Auto-now | Updated timestamp |

---

### 5. `complaints_complaint`, `complaints_complaintinvestigation`, `complaints_revieweractivity`

#### `complaints_complaint`
| Column | Type | Constraints / Indexes | Notes |
|---|---|---|---|
| `id` | `BIGINT` (PK) | Auto-increment | Primary key |
| `food_report_id` | `BIGINT` (FK → `food_reports_foodreport.id`) | `UNIQUE` (`unique_complaint_per_food_report`), `ON DELETE PROTECT` | Max 1 complaint per report |
| `customer_id` | `BIGINT` (FK → `users_user.id`) | Nullable, `INDEX`, `ON DELETE SET NULL` | Derived server-side |
| `restaurant_id` | `BIGINT` (FK → `restaurants_restaurant.id`) | Not null, `INDEX`, `ON DELETE PROTECT` | Derived from `food_report.restaurant` |
| `title` | `VARCHAR(255)` | Not null | Complaint title |
| `description` | `TEXT` | Not null | Formal complaint description |
| `category` | `VARCHAR(20)` | `INDEX` | `FOOD_QUALITY`, `SPOILAGE`, `FOREIGN_OBJECT`, `HYGIENE`, `TASTE_OR_ODOR`, `OTHER` |
| `original_language` | `VARCHAR(5)` | `INDEX`, Default `en` | Immutable; copied from user's `preferred_language` |
| `status` | `VARCHAR(20)` | `INDEX`, Default `SUBMITTED` | `SUBMITTED`, `UNDER_REVIEW`, `RESOLVED`, `CLOSED`, `REJECTED` |
| `priority` | `VARCHAR(10)` | `INDEX`, Default `LOW` | `LOW`, `MEDIUM`, `HIGH`, `CRITICAL` |
| `resolution_notes` | `TEXT` | Default `""` | Reviewer notes |
| `rejection_reason` | `TEXT` | Default `""` | Required when `status = REJECTED` |
| `rejected_by_id` | `BIGINT` (FK → `users_user.id`) | Nullable, `ON DELETE SET NULL` | Staff member who rejected |
| `submitted_at`, `updated_at`, `resolved_at`, `rejected_at` | `TIMESTAMP` | `submitted_at` indexed | Lifecycle timestamps |

#### `complaints_complaintinvestigation`
- `id` (PK), `complaint_id` (1:1 FK → `complaints_complaint.id`, `CASCADE`), `investigator_id` (FK → `users_user.id`), `assigned_reviewer_id` (FK → `users_user.id`), `status` (`NOT_STARTED`, `IN_PROGRESS`, `AWAITING_INFORMATION`, `COMPLETED`), `summary`, `findings`, `observations`, `evidence_review_notes`, `actions_taken`, `recommendation` (`RESOLVE_COMPLAINT`, `REJECT_COMPLAINT`, `ESCALATE_COMPLAINT`, `REQUEST_MORE_INFORMATION`), `remarks`, `started_at`, `completed_at`, `created_at`, `updated_at`.

#### `complaints_revieweractivity`
- `id` (PK), `actor_id` (FK → `users_user.id`, `SET NULL`), `complaint_id` (FK → `complaints_complaint.id`, `CASCADE`, nullable), `escalation_id` (FK → `escalation_escalation.id`, `SET NULL`, nullable), `action_type` (`VARCHAR(64)`, indexed), `summary` (`TEXT`), `metadata` (`JSONB`), `created_at` (`TIMESTAMP`, indexed). Composite indexes on `(complaint, created_at)`, `(actor, created_at)`, `(action_type, created_at)`.

---

### 6. `escalation_escalation` (`escalation.Escalation`)
- `id` (PK), `complaint_id` (FK → `complaints_complaint.id`, `PROTECT`), `created_by_id` (FK → `users_user.id`, `PROTECT`), `assigned_to_id` (FK → `users_user.id`, `SET NULL`, nullable), `escalation_level` (`LEVEL_1`, `LEVEL_2`, `LEVEL_3`), `reason` (`TEXT`), `original_language` (`VARCHAR(5)`), `status` (`PENDING`, `IN_REVIEW`, `RESOLVED`, `CLOSED`), `resolution_notes` (`TEXT`), `created_at`, `updated_at`, `resolved_at`.

---

### 7. `feedback_feedback` (`feedback.Feedback`)
- `id` (PK), `complaint_id` (FK → `complaints_complaint.id`, `UNIQUE` `unique_feedback_per_complaint`, `CASCADE`), `customer_id` (FK → `users_user.id`, `CASCADE`), `rating` (`SMALLINT`, `1..5`), `comments` (`TEXT`), `original_language` (`VARCHAR(5)`), `moderation_status` (`PENDING`, `APPROVED`, `REJECTED`), `moderation_note` (`TEXT`, admin-only), `created_at`, `updated_at`.

---

### 8. `notifications_notification` (`notifications.Notification`)
- `id` (PK), `recipient_id` (FK → `users_user.id`, `CASCADE`), `event_type` (`VARCHAR(30)`, indexed; 12 event choices), `message` (`TEXT`), `related_report_id` (FK → `food_reports_foodreport.id`, `SET NULL`, nullable), `related_complaint_id` (FK → `complaints_complaint.id`, `SET NULL`, nullable), `is_read` (`BOOLEAN`, indexed, default `False`), `created_at` (`TIMESTAMP`, indexed). Composite index `(recipient, is_read)`.

---

### 9. `food_safety_officers_*` (Prototype Escalation Tables)
1. `food_safety_officers_escalationlevel`: `id`, `name`, `code` (`UNIQUE`), `order`, `is_enabled`, `response_deadline_days` (default `15`), `description`, `created_at`, `updated_at`.
2. `food_safety_officers_prototypeofficer`: `id`, `user_id` (`1:1` FK → `users_user.id`, `CASCADE`), `level_id` (FK → `escalationlevel.id`, `PROTECT`), `designation`, `jurisdiction`, `is_active`, `created_at`, `updated_at`.
3. `food_safety_officers_restaurantofficermapping`: `id`, `restaurant_id` (`1:1` FK → `restaurants_restaurant.id`, `CASCADE`), `level_1_officer_id` (FK → `prototypeofficer.id`, `SET NULL`), `jurisdiction_notes`, `created_at`, `updated_at`.
4. `food_safety_officers_officercomplaintassignment`: `id`, `complaint_id` (FK → `complaints_complaint.id`, `CASCADE`), `officer_id` (FK → `prototypeofficer.id`, `PROTECT`), `level_id` (FK → `escalationlevel.id`, `PROTECT`), `status` (`ASSIGNED`, `UNDER_INVESTIGATION`, `ACTION_TAKEN`, `ESCALATED`, `RESOLVED`, `ON_HOLD`), `investigation_notes`, `action_taken`, `assigned_at`, `deadline_at`, `hold_started_at`, `hold_reason`, `hold_duration_days`, `updated_at`, `resolved_at`.
5. `food_safety_officers_escalationevent`: `id`, `complaint_id` (FK, `CASCADE`), `from_level_id` (FK, nullable), `to_level_id` (FK), `from_officer_id` (FK, nullable), `to_officer_id` (FK, nullable), `trigger` (`AUTOMATIC` | `ADMINISTRATIVE`), `reason`, `deadline_exceeded_at`, `performed_by_id` (FK, nullable), `customer_message`, `created_at`.

---

## Data Flow Summary
1. User registers (`users_user`) and authenticates via JWT.
2. Restaurant exists or is created/claimed (`restaurants_restaurant`).
3. Customer creates a `DRAFT` `FoodReport` with photo & optional GPS (`food_reports_foodreport`), then submits it (`SUBMITTED`), triggering `Notification` rows for `REVIEWER`/`ADMIN` users.
4. Customer or Reviewer triggers `AIAnalysis` (`ai_analysis_aianalysis`), writing risk/confidence/concerns and notifying the customer.
5. Customer files a `Complaint` (`complaints_complaint`) referencing the submitted `FoodReport`. This notifies staff + verified restaurant owner, and best-effort auto-creates an `OfficerComplaintAssignment` + `EscalationEvent` if `RestaurantOfficerMapping` exists.
6. Reviewer/Admin investigates (`ComplaintInvestigation`), logs audit entries (`ReviewerActivity`), optionally creates `Escalation`, and transitions the complaint to `RESOLVED`/`CLOSED` or `REJECTED`.
7. Customer submits `Feedback` (`feedback_feedback`) on `RESOLVED`/`CLOSED` complaints; once `APPROVED`, ratings feed `GET /api/v1/restaurants/<id>/rating/`.
