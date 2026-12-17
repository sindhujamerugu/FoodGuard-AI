# FoodGuard AI — Technology Stack

This document lists every verified framework, library, runtime, database, and development tool used in the project along with exact versions observed in configuration files and the Python virtual environment.

---

## 1. Backend Stack (Python / Django)

| Category | Technology | Version | Purpose |
|---|---|---|---|
| **Language** | Python | `3.13.0` (installed locally; `3.12+` supported) | Backend runtime |
| **Web Framework** | Django | `5.2.17` | Core MVC/ORM, migrations, admin, static/media handling |
| **API Framework** | Django REST Framework (`djangorestframework`) | `3.17.1` | REST API views, serializers, parsers, permissions, throttling |
| **Authentication** | `djangorestframework-simplejwt` | `5.5.1` | JWT access/refresh tokens, token rotation, and token blacklisting (`PyJWT 2.15.1`) |
| **API Documentation** | `drf-spectacular` | `0.28.0` | OpenAPI 3 schema generation, Swagger UI (`/api/docs/`), ReDoc (`/api/redoc/`) |
| **CORS** | `django-cors-headers` | `4.9.0` | Cross-origin headers allowing the React SPA to call the API |
| **Database Driver** | `psycopg2-binary` | `2.9.10` | PostgreSQL adapter for Django |
| **DB URL Parser** | `dj-database-url` | `3.0.1` | Parses `DATABASE_URL` in hosted environments (Render) |
| **Image Processing** | `Pillow` | `11.3.0` | 4-stage image upload verification (corruption/MIME checks) |
| **Static File Serving** | `whitenoise` | `6.11.0` | Serves Django static files without a separate web server |
| **Production WSGI** | `gunicorn` | `23.0.0` | Production WSGI HTTP server (Linux/Render deploys) |

### Backend Architecture & Patterns
- **API Style**: Versioned REST over HTTP (`JSON` + `multipart/form-data` for report image uploads) mounted under `/api/v1/`.
- **Auth System**: Custom `users.User` model (`USERNAME_FIELD = "email"`, no `username` field) + JWT Bearer authentication (30-min access token, 7-day rotating & blacklisted refresh token) + Django `SessionAuthentication` (for browsable API/admin).
- **Rate Limiting**: DRF `ScopedRateThrottle` (`auth_anon: 10/min` on login and registration).

---

## 2. Database

| Component | Technology | Version | Notes |
|---|---|---|---|
| **Primary RDBMS** | PostgreSQL | `18.4` (local Windows service `postgresql-x64-18` on port `5432`) | Used for both local development and production |
| **ORM** | Django ORM | `5.2.17` | Schema managed via Django migrations across 11 apps |

---

## 3. AI / Machine Learning Stack (Optional Locally)

| Layer | Technology | Version / Details | Status |
|---|---|---|---|
| **Deep Learning Framework** | PyTorch (`torch`, `torchvision`) | `2.14.0` / `0.29.0` (CPU wheels in `requirements-render.txt`) | **Not installed** in local `.venv` by default; lazily imported so Django runs without it |
| **Model Architecture** | `MobileNetV3-Small` | 3-class classifier (`normal`, `spoilage_indicator`, `mold_like_growth`) | Trained via `src/ml/train.py` |
| **Unavailable Behavior** | Explicit API error | Returns HTTP `503` with `code: "MODEL_NOT_AVAILABLE"` when validated model artifacts or runtime dependencies are unavailable | Active until all required real-model artifacts are configured |

---

## 4. Frontend Stack (TypeScript / React)

| Category | Technology | Version (`package.json`) | Purpose |
|---|---|---|---|
| **Language** | TypeScript | `~6.0.2` | Static type safety across pages, hooks, and API types |
| **UI Library** | React / React DOM | `^19.2.8` | Component-based Single Page Application (SPA) |
| **Build Tool & Dev Server** | Vite (`vite`, `@vitejs/plugin-react`) | `^8.3.0` / `^6.1.1` | Fast HMR dev server (port `3000`) and production bundler |
| **Routing** | `react-router-dom` | `^7.18.4` | Client-side routing (`BrowserRouter`) with role & auth route guards |
| **Server State / Caching** | `@tanstack/react-query` | `^5.103.2` | Data fetching, caching, query invalidation, 60s notification polling |
| **HTTP Client** | `axios` | `^1.20.0` | REST requests, Bearer token injection, 401 refresh-and-retry interceptor |
| **Forms & Validation** | `react-hook-form` + `zod` + `@hookform/resolvers` | `^7.88.0` / `^4.6.5` / `^5.9.1` | Client-side schema validation and form state management |
| **Styling** | Tailwind CSS + PostCSS + Autoprefixer + `clsx` | `^4.3.3` / `^8.5.28` / `^10.6.1` / `^2.1.1` | Utility-first styling (`@tailwindcss/postcss`) |
| **Icons** | `lucide-react` | `^1.48.0` | SVG icon set |
| **Interactive Maps** | `leaflet` + `react-leaflet` | `^1.9.4` / `^5.0.0` | Displays GPS coordinates on Reviewer Complaint Detail & Investigation pages |

### Frontend Development & Testing Tools (`devDependencies`)

| Tool | Version | Purpose |
|---|---|---|
| **Vitest** | `^5.0.2` | Unit/component test runner |
| **React Testing Library** | `^16.3.3` (`jest-dom ^7.0.1`, `user-event ^14.6.7`) | Component & DOM interaction testing |
| **jsdom** | `^30.1.1` | Simulated browser DOM for Vitest |
| **oxlint** | `^1.81.0` | Fast JavaScript/TypeScript linter |
| **Node.js / npm** | `v22.23.2` / `10.9.8` (installed locally) | JavaScript runtime & package manager |

---

## 5. External Integrations & Hosting Configuration

| Integration / Platform | Status | Notes |
|---|---|---|
| **OpenStreetMap Tiles** (via `leaflet`) | Active (Browser-side) | Loaded on reviewer map cards when GPS coordinates (`location_lat`, `location_lng`) exist on a report; falls back gracefully on tile error |
| **Browser Geolocation API** | Active (Browser-side) | Optional GPS capture in Step 4 of `ComplaintWizard` |
| **External Translation Provider** | Not integrated (`NullTranslationProvider`) | `TRANSLATION_PROVIDER=none`; live translation of user-entered text is not implemented |
| **Render** (`render.yaml`) | Configured (not running locally) | Blueprint for hosted Python web service + managed PostgreSQL |
| **Vercel** (`frontend/vercel.json`) | Configured (not running locally) | SPA rewrite rules for static frontend hosting |
| **Email / SMS / Push Providers** | None | No SMTP, Twilio, or FCM/APNs integration exists |
