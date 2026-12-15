# FoodGuard AI — User Flows & Navigation

This document walks through how each type of user navigates and interacts with FoodGuard AI step by step.

---

## 1. Navigation & Route Map

### Public Routes (Unauthenticated / Guest)
- `/` → **Landing Page** (`Landing.tsx`): Marketing overview, "Sign in" and "Get started" CTAs.
- `/login` → **Login** (`Login.tsx`): Redirects logged-in users to their role's default dashboard via `GuestRoute`.
- `/register` → **Register** (`Register.tsx`): Always creates a `CUSTOMER` account, then redirects to `/login`.

### Default Landing Routes After Login (`frontend/src/lib/roles.ts`)
- `CUSTOMER` → `/dashboard`
- `RESTAURANT_USER` → `/restaurant`
- `REVIEWER` → `/reviewer`
- `ADMIN` → `/admin`

### Role-Based Navigation Menus (`frontend/src/components/layout/navConfig.ts`)

| Role | Sidebar Links |
|---|---|
| `CUSTOMER` | Dashboard (`/dashboard`), Reports (`/reports`), Complaints (`/complaints`), Notifications (`/notifications`), My Feedback (`/my-feedback`), Profile (`/profile`) |
| `RESTAURANT_USER` | My Restaurants (`/restaurant`), Profile (`/profile`) |
| `REVIEWER` | Dashboard (`/reviewer`), Reports (`/reviewer/reports`), Complaints (`/reviewer/complaints`), Activity (`/reviewer/activity`), Notifications (`/reviewer/notifications`), Restaurants (`/reviewer/restaurants`), Profile (`/profile`) |
| `ADMIN` | Dashboard (`/admin`), Reports (`/reviewer/reports`), Complaints (`/reviewer/complaints`), Activity (`/reviewer/activity`), Notifications (`/reviewer/notifications`), Restaurants (`/reviewer/restaurants`), Profile (`/profile`) |

*(Note: `/language-settings` and `/complaints/new/simple` exist as valid customer routes in `App.tsx`, though they are not listed in the sidebar.)*

---

## 2. Authentication Flow

```text
User visits /login or /register
  │
  ├─► Register (POST /api/v1/auth/register/)
  │     • Validates email, password (>=8 chars + Django validators), first/last name, language
  │     • Creates User with role=CUSTOMER
  │     • Redirects to /login with "accountCreated" banner
  │
  └─► Login (POST /api/v1/auth/login/)
        • Verifies email + password
        • Receives { access, refresh, id, email, first_name, last_name, role, preferred_language }
        • Stores tokens in localStorage (`foodguard.access`, `foodguard.refresh`)
        • Calls GET /api/v1/auth/profile/ to hydrate AuthContext
        • Syncs LanguageContext with user's preferred_language
        • Redirects to role's default route (or previous `from` path)

Subsequent API Calls:
  • Axios request interceptor attaches `Authorization: Bearer <access>`
  • If 401 received -> single shared refresh promise calls POST /api/v1/auth/token/refresh/
  • Saves rotated tokens and retries failed request
  • If refresh fails -> clears tokens, clears React Query cache, redirects to /login

Logout:
  • Calls POST /api/v1/auth/logout/ with refresh token (blacklisted in DB)
  • Clears localStorage tokens & React Query cache -> navigates to /login
```

---

## 3. Customer Journeys

### Journey A: Guided 5-Step Complaint Filing (`/complaints/new` — Primary CTA)
1. Customer clicks **"Report Food Issue"** on `/dashboard` → opens `ComplaintWizard`.
2. **Step 1 (Food & Restaurant)**: Enters food item name and picks an active restaurant using `RestaurantSearchSelect` (supports multilingual city/name search).
3. **Step 2 (Complaint Details)**: Selects category (`FOOD_QUALITY`, `SPOILAGE`, `FOREIGN_OBJECT`, `HYGIENE`, `TASTE_OR_ODOR`, `OTHER`), title, description, and incident date.
4. **Step 3 (Evidence Upload)**: Optionally attaches a `.jpg`/`.jpeg`/`.png` photo (<= 5 MB) with live preview. *(Note: Submitting a report requires an image! If skipped in Step 3, Step 5 submission will fail at `/reports/:id/submit/` with `"An image is required before a report can be submitted."`)*
5. **Step 4 (Location)**: Optionally clicks **"Allow Location"** to capture device GPS coordinates (`location_lat`, `location_lng`) via `navigator.geolocation`, or skips.
6. **Step 5 (Review & Submit)**: Reviews summary and clicks Submit. Frontend executes 3 sequential API calls:
   - `POST /api/v1/reports/` → creates `DRAFT` report
   - `POST /api/v1/reports/<id>/submit/` → transitions to `SUBMITTED` & notifies reviewers/admins
   - `POST /api/v1/complaints/` → creates `Complaint` (and auto-assigns a prototype officer if mapped)
7. Displays reference IDs and links to `/reports/:id` and `/complaints/:id`.

### Journey B: Draft Report → AI Assessment → Separate Complaint
1. Customer opens `/reports/new` (`ReportCreate`), fills title/restaurant/description/image, and clicks **Save Draft** (`status = DRAFT`).
2. On `/reports/:id`, customer can **Edit** (`/reports/:id/edit`), **Delete**, or **Submit for Review**.
3. Once submitted (not `DRAFT`), customer can open **AI Visual Assessment** (inline on `/reports/:id` or dedicated `/reports/:id/ai-analysis`) and click **Run AI Assessment** (`POST /api/v1/reports/:id/analyze/`).
4. Once `SUBMITTED` (and no complaint exists yet), customer clicks **File Complaint** → `/complaints/new?reportId=<id>` (or `/complaints/new/simple`).

### Journey C: Tracking & Post-Resolution Feedback
1. Customer opens `/complaints/:id` (`ComplaintDetail`) to inspect complaint metadata, status timeline (`ComplaintTimeline`), evidence image, AI assessment, resolution notes or rejection reason, and prototype officer status (`OfficerWorkflowSeam`).
2. Once complaint reaches `RESOLVED` or `CLOSED`, a **"Submit Feedback"** CTA appears → navigates to `/feedback/new?complaintId=<id>`.
3. Customer chooses 1–5 stars + optional comments → `POST /api/v1/feedback/` (created with `moderation_status = PENDING`).
4. Customer can view past ratings and moderation status on `/my-feedback`.

---

## 4. Restaurant User Journey
1. Logs in → lands on `/restaurant` (`RestaurantDashboard`).
2. **Option 1 — Add Restaurant**: Clicks **Add Restaurant** (`/restaurant/new`) → fills name, description, address, city, state, pincode, email, phone → `POST /api/v1/restaurants/`. Created with `owner = user`, `claim_status = CLAIMED`, `is_verified = False`.
3. **Option 2 — Claim Existing Restaurant**: Clicks **Claim Existing Restaurant** → searches unclaimed listings → clicks **Claim Ownership** (`POST /api/v1/restaurants/<id>/claim/`). Moves into **Pending Ownership Claims** until approved by a reviewer/admin.
4. **Edit Restaurant**: Clicks a restaurant card to open `/restaurant/:id/edit` and update details or toggle `is_active`.

---

## 5. Reviewer & Admin Journeys

1. **Triage Dashboard (`/reviewer` or `/admin`)**:
   - `REVIEWER` lands on `/reviewer`: views KPIs (reports needing attention, complaints needing attention, pending claims, high-priority cases), unified Priority Review Queue, pending restaurant claims, and live `ReviewerActivity` audit feed.
   - `ADMIN` lands on `/admin`: views platform-wide SQL `COUNT` metrics & breakdown charts (`AdminDashboard`), and uses sidebar links to enter all `/reviewer/*` operational pages.
2. **Reviewing a Complaint (`/reviewer/complaints/:id`)**:
   - Inspects customer statement, evidence photo (with full-screen lightbox), Leaflet GPS map (`ComplaintLocationMapCard`), and runs/views AI Visual Assessment.
   - Moves complaint `SUBMITTED -> UNDER_REVIEW`.
   - Optionally opens **Investigation Workspace** (`/reviewer/complaints/:id/investigation`) to start, save findings/observations/evidence notes/recommendation, and complete a `ComplaintInvestigation`.
   - Can **Escalate** internally (`EscalateCaseModal` → `POST /api/v1/escalations/`), **Resolve** (`RESOLVED` with notes), **Reject** (`REJECTED` with mandatory >=10-char reason), or **Close** (`CLOSED`, terminal).
3. **Verifying Restaurants (`/reviewer/restaurants`)**:
   - Reviews pending ownership claims (`Approve` → sets `owner`, `claim_status=CLAIMED`, `is_verified=True`; `Reject` → resets to `UNCLAIMED`).
   - Toggles `is_verified` and `is_active` for any restaurant.
4. **Monitoring Audit & Alerts (`/reviewer/activity`, `/reviewer/notifications`)**:
   - Searches immutable `ReviewerActivity` log and filters unread notifications by category (`complaints`, `escalations`, `reports`, `other`).
