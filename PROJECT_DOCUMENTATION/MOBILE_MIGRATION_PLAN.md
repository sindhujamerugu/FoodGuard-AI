# FoodGuard AI — Mobile Migration Plan

## 1. Recommended Mobile Technology: **React Native + Expo (TypeScript)**

After auditing the actual codebase (not just assuming React), **React Native with Expo (Managed Workflow + Expo Router)** is strongly recommended over Flutter for this specific project.

### Why React Native + Expo Fits Best Here
1. **Direct TypeScript & Domain Logic Reuse**:
   - The existing frontend already has clean, framework-agnostic TypeScript modules in `frontend/src/types/` (12 type modules), `frontend/src/lib/schemas.ts` (Zod validation schemas), `frontend/src/lib/format.ts`, `frontend/src/lib/restaurantLocalization.ts` (630+ lines of Indian city/state/restaurant localization & cross-script search), and all 7 i18n dictionaries (`en`, `te`, `hi`, `ta`, `kn`, `mr`, `ml`).
   - With React Native + Expo, **100% of these TypeScript types, Zod schemas, i18n dictionaries, Axios + JWT refresh logic, and TanStack React Query hooks can be reused** (only replacing browser `localStorage` with `expo-secure-store`).
2. **Existing REST API Compatibility**:
   - The Django backend is already a clean, stateless JWT REST API (`/api/v1/...`) with `multipart/form-data` image uploads and structured JSON responses — zero HTML/session coupling. Both web and mobile can share the exact same backend simultaneously.
3. **Why Not Flutter?**
   - Flutter (Dart) would require rewriting all 12 TypeScript type definitions, Zod validators, 7 translation dictionaries, restaurant localization logic, and Axios/React Query caching from scratch in Dart, with no meaningful runtime advantage for a form-, camera-, map-, and workflow-driven civic reporting app.
4. **Why Not a WebView?**
   - A WebView wrapper cannot deliver native camera/gallery UX, smooth native stack/tab navigation, secure hardware-backed JWT storage, offline draft resilience, or native push notifications.

---

## 2. Reusability Audit: Web vs. Mobile

| Layer | Reuse Strategy | Details |
|---|---|---|
| **Backend (`Django + DRF + PostgreSQL`)** | **100% Reused** | All `/api/v1/` endpoints, permissions, service layers, Pillow image validation, AI inference, and PostgreSQL schema work as-is for mobile clients. |
| **TypeScript Types & Zod Schemas** | **100% Reused** | `frontend/src/types/*` and `frontend/src/lib/schemas.ts` can move to a shared `packages/shared` workspace or be copied cleanly. |
| **API Client & React Query Hooks** | **~90% Reused** | `api/*.ts` and `hooks/*.ts` work verbatim. Only `tokenStorage.ts` changes from `localStorage` → `expo-secure-store` (async), and `http.ts` reads `EXPO_PUBLIC_API_URL`. |
| **i18n Dictionaries & Restaurant Localization** | **~95% Reused** | `src/i18n/{en,te,hi,ta,kn,mr,ml}.ts` and `restaurantLocalization.ts` work as-is; replace `localStorage` persistence in `LanguageContext` with `@react-native-async-storage/async-storage`. |
| **UI Components & Pages** | **Rebuilt Natively** | Replace HTML/Tailwind/Leaflet DOM components with React Native primitives (`View`, `Text`, `Pressable`, `FlatList`, `TextInput`, `expo-image`, `react-native-maps`). |

---

## 3. Backend Compatibility & Required Adjustments for Mobile

The existing backend already supports mobile clients, with **4 small adjustments** recommended before mobile release:

1. **CORS / Network Access in Local Dev**:
   - Native mobile apps (Expo Go / iOS / Android) don't send browser CORS preflights, **but** they cannot reach `127.0.0.1` on a physical phone. Add your machine's LAN IP (e.g., `192.168.x.x`) to `DJANGO_ALLOWED_HOSTS` during dev, and configure `EXPO_PUBLIC_API_URL` to your LAN IP (or `10.0.2.2:8000` on Android emulator).
2. **Async Token Storage in Axios (`http.ts`)**:
   - Browser `localStorage.getItem()` is synchronous; `expo-secure-store` (`SecureStore.getItemAsync()`) is asynchronous. Update `http.ts` request interceptor to `await tokenStorage.getAccess()`.
3. **Push Notifications (Optional Phase 2)**:
   - Currently notifications are pull-only (`GET /api/v1/notifications/` every 60s). To send background mobile alerts when a complaint changes status or AI finishes, add a `DevicePushToken` model + Expo Push API / FCM integration inside `notifications/services.py`.
4. **Pagination on List Endpoints**:
   - Currently `/reports/`, `/complaints/`, `/restaurants/`, and `/feedback/` return unpaginated arrays. For mobile data efficiency at scale, consider enabling optional DRF pagination (`?page=`) just like `/notifications/` already supports.

---

## 4. Mobile-Specific Features & Native Integrations

| Capability | Recommended Expo / RN Package | Replaces Web Mechanism |
|---|---|---|
| **Secure JWT Storage** | `expo-secure-store` | `localStorage` (Keychain on iOS, EncryptedSharedPreferences on Android) |
| **Camera & Photo Evidence** | `expo-image-picker` / `expo-camera` + `expo-image-manipulator` | HTML `<input type="file">` in `ImageUploader.tsx`; compress/resize photos before upload to stay well under the 5 MB backend limit |
| **GPS Location Capture** | `expo-location` | Browser `navigator.geolocation` in `ComplaintWizard.tsx` Step 4 |
| **Maps (Reviewer View)** | `react-native-maps` (Google Maps / Apple Maps) | `leaflet` + `react-leaflet` in `ComplaintLocationMapCard.tsx` |
| **Push Notifications** | `expo-notifications` | 60-second React Query polling in `Topbar.tsx` |
| **Preferences Storage** | `@react-native-async-storage/async-storage` | `localStorage` for `preferred_language` cache |

### Required Device Permissions (Android & iOS)
- **Camera** (`NSCameraUsageDescription` / `android.permission.CAMERA`) — capture food evidence photos directly.
- **Photo Library** (`NSPhotoLibraryUsageDescription` / `READ_MEDIA_IMAGES`) — select existing photo evidence.
- **Location When In Use** (`NSLocationWhenInUseUsageDescription` / `ACCESS_FINE_LOCATION`) — optional GPS tagging in Step 4 of complaint wizard.
- **Notifications** (`POST_NOTIFICATIONS` on Android 13+ / APNs permission on iOS) — status updates.

---

## 5. Navigation Architecture & Screen-by-Screen Mapping

Use **Expo Router** (file-based navigation) with a Root Auth Gate (`AuthProvider` + `SplashScreen` while hydrating SecureStore tokens) and role-specific Bottom Tab Navigators + Stack screens:

### Auth Stack (Unauthenticated)
- `Landing` / Welcome onboarding → `Login` (`Login.tsx`) → `Register` (`Register.tsx`)

### Role 1: `CUSTOMER` Tabs & Screens
- **Tab 1 — Home (`Dashboard.tsx`)**: Welcome banner, 4 KPI tiles, recent reports/complaints, quick "Report Food Issue" FAB/CTA.
- **Tab 2 — Reports (`ReportsList.tsx`)**: Status filter chips + `FlatList` → Stack: `ReportDetail`, `ReportCreate`/`Edit`, `ReportAIAnalysis`.
- **Tab 3 — Complaints (`ComplaintsList.tsx`)**: `FlatList` → Stack: `ComplaintDetail` (with Timeline, Evidence Image, AI Card, Officer Assignment Card), `ComplaintWizard` (5-step native stepper with `expo-camera`/`expo-image-picker` + `expo-location`), `FeedbackForm` (`?complaintId=`).
- **Tab 4 — Notifications (`Notifications.tsx`)**: Unread badge on tab icon, mark-read swipe/tap, mark-all-read button.
- **Tab 5 — Profile (`Profile.tsx`)**: Profile edit modal, Language picker (`LanguageSettings.tsx` integrated directly), `MyFeedback` link, Logout.

### Role 2: `RESTAURANT_USER` Tabs & Screens
- **Tab 1 — My Restaurants (`RestaurantDashboard.tsx`)**: Owned & pending-claim cards → Stack: `RestaurantCreate`, `RestaurantEdit`, `ClaimRestaurantModal` (search & claim).
- **Tab 2 — Profile (`Profile.tsx`)**: Account & language settings.
*(Recommendation: When backend adds complaint visibility for restaurant owners, add a Complaints tab here.)*

### Role 3 & 4: `REVIEWER` / `ADMIN` Tabs & Screens
- **Tab 1 — Dashboard**: `ReviewerDashboard` (queue + KPIs) or `AdminDashboard` (analytics summary cards/bars + switcher for Admin).
- **Tab 2 — Queue**: Segmented switch for `ReviewerReportsList` & `ReviewerComplaintsList` → Stack: `ReviewerReportDetail`, `ReviewerComplaintDetail` (with `react-native-maps`, image lightbox, transition actions, Reject/Escalate modals), `ReviewerComplaintInvestigation`.
- **Tab 3 — Restaurants (`ReviewerRestaurants.tsx`)**: Pending claims approval/rejection + verified/active toggles.
- **Tab 4 — Activity & Alerts**: `ReviewerActivity` + `ReviewerNotifications`.
- **Tab 5 — Profile (`Profile.tsx`)**.

---

## 6. Phased Mobile Development & Testing Roadmap

1. **Phase 0 — Shared Foundation & Backend Prep (1 week)**:
   - Extract shared TypeScript types, Zod schemas, i18n dictionaries, and API clients into a shared module (or `mobile/src/shared/`).
   - Fix `Dashboard.test.tsx` and the hardcoded role string in `Profile.tsx`; ensure Django `ALLOWED_HOSTS` accepts local LAN IP for device testing.
2. **Phase 1 — Expo App Shell, Auth & Secure Storage (1–2 weeks)**:
   - Initialize Expo TypeScript project with Expo Router, React Query, `expo-secure-store`, and `LanguageContext`.
   - Build `Login`, `Register`, `Profile`, and role-based tab routing.
3. **Phase 2 — Customer Core Flows (2–3 weeks)**:
   - Implement `CustomerDashboard`, `ReportsList`, `ReportDetail`, `ReportCreate`/`Edit`, `ReportAIAnalysis`.
   - Build native 5-step `ComplaintWizard` using `expo-image-picker` + `expo-image-manipulator` (auto-compress images < 5 MB) + `expo-location`.
   - Build `ComplaintsList`, `ComplaintDetail` (with `OfficerWorkflowSeam`), `FeedbackForm`, `MyFeedback`, and `Notifications`.
4. **Phase 3 — Restaurant & Reviewer/Admin Flows (2–3 weeks)**:
   - Build `RestaurantDashboard`, `RestaurantCreate`/`Edit`, and claim search modal.
   - Build `ReviewerDashboard`, `ReviewerReportsList`/`Detail`, `ReviewerComplaintsList`/`Detail` (with `react-native-maps`), `ReviewerComplaintInvestigation`, `ReviewerRestaurants`, `ReviewerActivity`, and `AdminDashboard`.
5. **Phase 4 — Native Polish, Push Notifications & QA (1–2 weeks)**:
   - Add `expo-notifications` (if backend push endpoint added) or background refresh.
   - Test on real Android & iOS devices (camera permissions, denied GPS, offline error states, token refresh during active sessions, RTL/Indic font rendering across all 7 languages).
   - Run Jest/React Native Testing Library tests + Detox/Maestro E2E smoke tests before EAS Build (`eas build`) for Google Play & App Store submission.
