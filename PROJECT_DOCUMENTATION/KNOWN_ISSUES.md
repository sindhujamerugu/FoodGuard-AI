# FoodGuard AI — Known Issues, Gaps & Limitations

This document records every bug, incomplete workflow, test failure, and architectural limitation found during the audit and testing phases.

---

## 1. Incomplete / Missing Features (Backend Exists, No UI)

1. **Restaurant Owners Cannot View or Respond to Complaints**:
   - `README.md` states restaurant owners can view and respond to complaints against their restaurant.
   - In reality, `complaints/views.py` restricts `GET /api/v1/complaints/` to `CUSTOMER` (own) and `REVIEWER`/`ADMIN` (all) — `RESTAURANT_USER` receives an empty list `[]`. `RestaurantDashboard.tsx` and `RESTAURANT_NAV` have no complaints or notifications pages.
2. **Restaurant User Notifications Inaccessible in UI**:
   - Backend `ComplaintService.create()` and `RestaurantApproveClaimView` / `RejectClaimView` create `Notification` records for `RESTAURANT_USER`, and `Topbar.tsx` shows the unread bell count, **but clicking the bell navigates to `/notifications` which is protected by `RoleGuard allow={['CUSTOMER']}`**, blocking `RESTAURANT_USER`!
3. **No UI for Feedback Moderation or Public Restaurant Ratings**:
   - `PATCH /api/v1/feedback/<id>/moderate/` and `GET /api/v1/restaurants/<id>/rating/` are implemented in `feedback/views.py`, and `useRestaurantRating` exists in `hooks/useFeedback.ts`, **but no reviewer or customer page renders or calls them**.
4. **No UI for Managing Internal Escalations**:
   - Reviewers can create an escalation (`EscalateCaseModal.tsx` -> `POST /api/v1/escalations/`), **but there is no page to list, reassign, move `PENDING -> IN_REVIEW -> RESOLVED -> CLOSED`, or inspect escalation details**. (`useUpdateEscalation` is unused.)
5. **Prototype Food Safety Officer Workflow (`food_safety_officers`) Has No Admin/Reviewer UI**:
   - Only the read-only customer card (`OfficerWorkflowSeam.tsx`) is wired in React (`GET /api/v1/officer-assignments/<id>/`). Escalation levels, prototype officers, restaurant mappings, holds, and manual escalations must be configured via Django Admin (`/admin/`) or raw API calls. `check_escalation_deadlines` must also be scheduled externally.

---

## 2. AI & Translation Limitations

6. **AI Model Runs in Mock Mode Locally (No Real Food Model)**:
   - `models/food_quality/model.pt` is not present locally and `torch`/`torchvision` are not in `requirements.txt` / `.venv`. All local AI requests return `model_name: "mock-foodguard-ai"`, `risk: "HUMAN_REVIEW"`, `confidence: 0.0`.
   - Even when `render.yaml` trains a model during deployment, it trains on synthetic geometric shapes (`src/data/synthetic/`), **not real food images**.
7. **Live Translation Is a Stub (`NullTranslationProvider`)**:
   - `translation/services.py` always returns `status="unavailable"` and is never called. User-entered report/complaint titles and descriptions always stay in their original language.
   - `translation/strings.py` translates AI messages and 3 notification types into only **3 languages** (`en`, `te`, `hi`) — `ta`, `kn`, `mr`, `ml` fall back to English.
   - `ml.ts` (Malayalam) and parts of `te.ts`/`hi.ts`/`ta.ts`/`kn.ts`/`mr.ts` still contain fallback English strings for newer complaint/location/activity keys.

---

## 3. UI & UX Bugs Found During Audit

8. **`Profile.tsx` Hero Banner Hardcodes `"Customer"` Role Label**:
   - Line 201 renders `{t('role.customer')}` regardless of whether the logged-in user is `ADMIN`, `REVIEWER`, or `RESTAURANT_USER` (the Account Details section below renders the true `roleLabel`).
9. **Wizard Image Requirement Trap (`ComplaintWizard.tsx`)**:
   - Step 3 ("Evidence Upload") does not block clicking "Next" when no photo is attached, even though Step 5 calls `POST /api/v1/reports/<id>/submit/` which fails with `400 Bad Request` (`"An image is required before a report can be submitted."`) if no image was uploaded. This leaves an orphan `DRAFT` report in the database on failure.
10. **Non-Atomic 3-Step Submission in `ComplaintWizard.tsx`**:
    - Step 5 runs 3 separate HTTP calls (`createReport` -> `submit` -> `createComplaint`). If call 2 or 3 fails, the earlier records remain saved in PostgreSQL.
11. **Unlinked Routes**:
    - `/language-settings` (`LanguageSettings.tsx`) and `/complaints/new/simple` (`ComplaintCreate.tsx`) have no links in `navConfig.ts` or `Topbar.tsx`.
12. **`NotificationUnreadCount` Duplicated in `Topbar.tsx`**:
    - `Topbar.tsx` runs an inline `useQuery(['notifications'])` fetching the entire notifications list instead of using `GET /api/v1/notifications/unread-count/`.

---

## 4. Test & Schema Warnings

13. **9 Failing Tests in `frontend/src/pages/customer/Dashboard.test.tsx`**:
    - `Dashboard.tsx` UI copy/links were updated in an earlier commit (`"Report Food Issue"` -> `/complaints/new`, `"Total Reports"`, skeleton loaders) without updating `Dashboard.test.tsx` (which still asserts `"New Report"` -> `/reports/new`, `"Total reports"`, `'—'`).
14. **11 ML Test Errors When `torch` Is Not Installed**:
    - Running `python manage.py test` without `--exclude-tag` or app list picks up `src/ml/tests/*.py` which fail with `ModuleNotFoundError: No module named 'torch'`. Also `pytest` is not listed in `requirements.txt`.
15. **OpenAPI (`drf-spectacular`) Schema Generation Warnings**:
    - Visiting `/api/schema/` logs warnings about `APIView` classes missing `serializer_class` (e.g., `ComplaintDetailView`, `FeedbackModerateView`, `food_safety_officers` views), duplicate component names (`ComplaintMinimalSerializer`, `CustomerMinimalSerializer`), and `operationId` collisions between list and detail views in `food_safety_officers`.
16. **Large Single Frontend JS Bundle**:
    - `vite build` emits a bundle > 1.2 MB (`dist/assets/index-*.js`) because routes are eagerly imported rather than code-split with `React.lazy`.
17. **Media Storage Is Local Disk**:
    - Uploaded evidence images are stored in local `media/food_reports/` (ephemeral on PaaS hosts like Render unless object storage such as S3/R2 is added).
