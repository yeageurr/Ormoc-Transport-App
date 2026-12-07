# Technology Stack

## 1. Overview

The system provides route-based trip tracking and delay notices through Driver and Commuter mobile apps, with account and vehicle management through a System Administrator web portal. A FastAPI service handles application APIs and GPS/ETA processing, while Supabase hosts the PostgreSQL database.

**Stack summary:** Expo/React Native mobile clients, a React/Vite administrator portal, a Python/FastAPI API, PostgreSQL on Supabase, and the connected mapping, messaging, hosting, and backup services listed below.

## 2. Technology stack by layer

| Layer | Technology | Version | Purpose in the system |
|---|---|---|---|
| Driver mobile app | React Native, React, Expo; TypeScript | React Native 0.86.2; React 19.2.3; Expo 57.0.28 (locked); TypeScript 6.0.3 | Native Driver app UI and shared iOS/Android application code. The package manifest permits Expo `~57.0.15`; the lockfile resolves 57.0.28. |
| Commuter mobile app | React Native, React, Expo; TypeScript | React Native 0.86.2; React 19.2.3; Expo 57.0.15 (locked); TypeScript 6.0.3 | Native Commuter live map, route prompt, and queue-session UI. |
| Mobile navigation | Expo Router | Driver 57.0.26; Commuter 57.0.15 | File-based navigation and app entry routing in each mobile client. |
| Mobile maps and location | `@rnmapbox/maps`; `expo-location` | Driver Maps 10.3.8; Commuter Maps 10.3.11; Location 57.0.17 in both lockfiles | Native Mapbox maps; device location for Driver trip pings and the Commuter location/map and geofence flows. |
| Mobile secure storage and HTTP | `expo-secure-store`; Axios | Secure Store 57.0.3; Axios 1.20.0 | Secure local storage for app session data and HTTP requests to the FastAPI API. |
| System Administrator web portal | React, React DOM, JavaScript/JSX, Vite | React/React DOM 19.2.8; Vite 8.2.2 | Component-based Admin interface and frontend development/build pipeline. |
| Web routing and styling | React Router DOM; Tailwind CSS | React Router DOM 7.18.3; Tailwind CSS 3.4.19 | Client-side page routing and utility-class styling. |
| Web HTTP client | Axios | 1.20.0 | Browser requests to the FastAPI API. |
| Backend language and API | Python; FastAPI | Python 3.14.10 runtime pin; FastAPI 0.141.1 | REST API, dependency-injected request handling, role checks, and API schemas. |
| Backend server | Uvicorn (ASGI) | 0.52.4 | Serves the FastAPI application as an ASGI service. |
| ORM and migrations | SQLAlchemy; Alembic | SQLAlchemy 2.0.52; Alembic 1.19.1 | Relational data access and versioned PostgreSQL schema migrations. |
| Validation and authentication | Pydantic; `python-jose`; Passlib; bcrypt | Pydantic 2.13.4; python-jose 3.5.0; Passlib 1.7.4; bcrypt 4.0.1 | Request/data validation, JWT handling, and password hashing. |
| Backend HTTP and WebSockets | Requests; FastAPI WebSocket support; `websockets` | Requests 2.34.2; websockets 17.0.1 | Server requests to UniSMS, Mapbox Directions, and OSRM; WebSocket delivery for supported live updates. |
| Database | PostgreSQL hosted by Supabase; `psycopg2-binary` | PostgreSQL 17.12; driver 2.9.12 | Persistent relational records for accounts, vehicles, routes, trips, GPS history, queue sessions, notices, and audit events. |
| ETA model and utilities | `HistGradientBoostingRegressor`; scikit-learn, pandas, NumPy, joblib; project training/inference utilities | Requirements ranges: scikit-learn `>=1.5,<2.0`; pandas `>=2.2,<3.0`; NumPy `>=1.26,<3.0`; joblib `>=1.4,<2.0`. No lockfile or deployed model artifact is present. | `ai_ml/src/` contains data export, feature, training, and prediction utilities. The API currently uses a distance/speed fallback because no trained artifact is deployed. |
| Routing and distance services | Mapbox Directions; OSRM | Mapbox Directions API; OSRM API (no client version specified) | Mapbox Directions can generate road-following route geometry. OSRM supplies road distance during route seeding; it is not repeatedly queried for each ETA. ETA remaining distance is calculated locally from stored route geometry. |
| Email and SMS | SMTP; UniSMS | Provider/protocol versions are not specified in the repository. | SMTP sends password-reset and email-verification messages. UniSMS sends OTP messages to Philippine mobile numbers. |
| Hosting and app delivery | FastAPI Cloud; Railway; Expo Application Services (EAS) | Managed services; service release versions are not pinned in this repository. | FastAPI Cloud hosts the API, Railway serves the Admin web portal, and EAS builds, distributes, and updates the mobile apps. |
| DevOps and backup | GitHub Actions; PostgreSQL 17 container; `age`; `actions/upload-artifact` | `postgres:17`; upload-artifact `@v4`; `age` is installed from the runner package repository without a pinned version | Scheduled full database dumps and GPS archives are encrypted with age before artifact upload. Workflow YAML copies are in `Defense Docs/Backup, Recovery, and Maintenance/`; the operational source workflows are maintained in a private repository. |
| Development tools | TypeScript; ESLint; Git; Visual Studio Code workspace settings | TypeScript 6.0.3; web ESLint 10.9.1; Driver ESLint 9.39.5; Git/editor versions not pinned | Type checking/lint scripts are present for the client projects; repository files show Git use and VS Code workspace configuration. |

The Driver and Commuter apps use separate package lockfiles. Their Expo resolutions therefore differ even though both manifests allow Expo `~57.0.15`. Web `mapbox-gl` and `recharts` are declared in `web_ui/web/package.json`, but no imports from the current web source were found; they are not described here as active portal features.

## 3. Architecture alignment

| Architecture part | Implemented technology and responsibility |
|---|---|
| Mobile clients | Driver and Commuter React Native/Expo apps; native Mapbox maps; device location; Axios API requests. |
| Web client | React/Vite System Administrator portal; React Router; Tailwind CSS; Axios API requests. |
| Backend | FastAPI on Uvicorn; SQLAlchemy/Alembic; Pydantic validation; authentication and role authorization; REST and WebSocket endpoints; ETA calculation and external service calls. |
| ETA component | Backend ETA service and `ai_ml/` utilities. The service loads a compatible joblib model only when configured and available; otherwise it labels and returns the distance/speed fallback. |
| Database | PostgreSQL on Supabase, accessed by the backend through SQLAlchemy and psycopg2. Mobile and web clients communicate with the API rather than connecting directly to the database. |
| External services | Mapbox maps and Directions, OSRM routing-distance lookup, SMTP email, and UniSMS OTP delivery. |
| Operations | FastAPI Cloud, Railway, EAS, GitHub Actions, and age-encrypted backup artifacts. |

## 4. Technology justification

The manuscript’s Chapter 3 lists the principal implementation technologies, and Section 4.3 describes how the clients, API, database, and ETA component interact. The project’s [Initial Project Reviewer](Initial%20Project%20Reviewer.md) documents the selection rationale for the main implementation technologies; the summaries below follow that document and the current implementation.

- **Expo and React Native:** One mobile codebase supports Android and iOS, while native location and mapping integrations provide device GPS and map behavior. The separate apps keep the Driver and Commuter flows distinct.
- **FastAPI:** Typed request validation and REST/WebSocket endpoints support the API’s client and real-time needs. Python also keeps the backend in the same language ecosystem as the ETA model and data-processing pipeline.
- **PostgreSQL and Supabase:** PostgreSQL provides relational constraints, transactions, indexes, and JSON support for the project’s records and route geometry. Supabase supplies managed PostgreSQL hosting suited to the capstone deployment and retains compatibility with standard PostgreSQL tools.
- **React and Vite:** React supports the focused account-management and audit interface; Vite provides the web portal’s development and build workflow. Tailwind CSS keeps page styling consistent.
- **Mapbox:** Mapbox renders route geometry and vehicle markers in the mobile apps. Device location services supply GPS fixes; the backend can use Mapbox Directions to generate route geometry.
- **HistGradientBoostingRegressor:** The model is intended to estimate remaining trip time from route progress, GPS speed, route-level speed context, elapsed time, direction, and time-of-day features. The estimator handles nonlinear tabular relationships; the current API still uses distance/speed fallback because no trained artifact is deployed.
- **Expo Application Services (EAS):** EAS Build produces installable Android and iOS builds for both Expo/React Native apps without requiring every team member’s workstation to have Xcode and the Android SDK configured. The apps use native Mapbox modules, so they need custom development builds rather than Expo Go; EAS supports those builds, signing credentials, and internal distribution for UAT on physical devices. Separate build profiles support the project’s environment-specific configurations (SRS §§7.2.1–7.2.2, 10.3, 10.6).
- **Railway:** Railway deploys the Vite/React portal from its connected GitHub branch, provides dashboard-based environment variables, and serves the portal at a stable HTTPS origin that can be explicitly allowed by backend CORS. Hosting the portal separately lets it deploy independently and avoids running a backend service in the web container. Railway’s straightforward, low-cost setup was considered suitable for the pilot scale described in the SRS (25 concurrent sessions; §10.6).
- **FastAPI Cloud:** The project selected a FastAPI-focused hosting service to reduce deployment configuration compared with a general-purpose host. Its documented `fastapi deploy` command detects and deploys a FastAPI app, supporting that rationale. Confirm the account’s active plan and resource limits in the FastAPI Cloud dashboard before stating capacity.
- **GitHub Actions and age:** Scheduled workflows run independently of application traffic, use protected repository secrets, and store recovery artifacts outside the live database service. Age public-key encryption allows the workflow to encrypt without holding the private decryption identity.

## 5. Third-party services and data handling

| Service | Data sent or handled | Key classification and handling |
|---|---|---|
| FastAPI Cloud API | Authenticated account/API requests; Driver trip and GPS coordinates; route, vehicle, queue, and delay-notice data. | Server secrets remain in FastAPI Cloud configuration. Client API URL is public (`EXPO_PUBLIC_API_URL` / `VITE_API_BASE_URL`). |
| Supabase PostgreSQL | Persistent application records sent by the backend, including account, trip, route, and GPS data. | `DATABASE_URL` is server-side and secret; clients do not connect directly to PostgreSQL. |
| Mapbox Maps | Mobile map rendering and map style/tile requests; the web token variable is configured but current web source does not import Mapbox GL. | Native `EXPO_PUBLIC_MAPBOX_ACCESS_TOKEN` and web `VITE_MAPBOX_ACCESS_TOKEN` are public client values. Restrict public tokens to the necessary scopes/origins. |
| Mapbox Directions | Ordered route coordinates sent by the backend when generating route geometry. | `MAPBOX_DIRECTIONS_ACCESS_TOKEN` is a server-side secret. |
| OSRM | Origin/destination coordinates for road-distance lookup, used by route seeding. The configured default URL is HTTP; deployments can override `OSRM_API_URL`. | No API key is configured by the current client. Do not send account credentials. |
| SMTP provider | Recipient email address and password reset, verification, or account-notice content. | SMTP credentials are server-side; `SMTP_PASSWORD` is secret. Provider brand is not specified in the repository. |
| UniSMS | Recipient phone number, sender ID, and OTP message content. | `UNISMS_SECRET_KEY` is a server-side secret; sender ID is configured server-side. |
| Railway | Admin web build and public runtime/build configuration; browser users then call the FastAPI API. | `VITE_*` values are included in the client bundle and are public, not secrets. |
| Expo Application Services | Mobile source/build inputs, app configuration, EAS updates, and bundled public Expo configuration. | `EXPO_PUBLIC_*` values are visible in installed apps. Provider credentials belong in EAS’s protected environment, not the app bundle. |
| GitHub Actions / artifact storage | Full database dump and selected GPS archive are encrypted with age before artifact upload. | Age recipient/public key is not secret; the matching private decryption identity is sensitive and access-controlled. Workflow secrets and repository access must remain protected. |

## 6. System requirements and supported platforms

| Component | Repository-supported environment |
|---|---|
| Driver and Commuter apps | Both Android builds have minimum API level 24 (Android 7.0) and target API level 36. Both generated iOS projects have deployment target 16.4. |
| System Administrator portal | Browser-based React application. Recorded evaluation environment: Kali Linux with Brave Browser 158.1.100.62. The project does not define a minimum browser version or claim compatibility with other browser/version combinations. |
| Backend runtime | Python 3.14.10, pinned in `backend/.python-version`. This is the version recorded and dependency-checked for the project; other runtime versions are not verified in the repository documentation. |
| Web/mobile development | Node.js v24.22.2 and npm 12.2.2 are the recorded tool versions. The lockfiles were generated for npm lockfile version 3. |
| Expo/EAS tooling | Recorded Expo CLI: Driver 57.0.29 and Commuter 57.0.17; recorded EAS CLI 26.0.0. Each EAS profile sets its own required CLI range. |
| Native build workstations | Android builds require Android Studio and Android SDK. iOS native builds require macOS and Xcode, as stated in the Installation Guide. |

## 7. Known constraints

- The mobile apps use native Mapbox modules; Expo Go does not include them. Use an EAS or local native development build.
- The repository contains ETA training code but no trained `eta_model.joblib` artifact. The API currently calculates ETA from remaining route distance and speed; it uses current speed when usable and route-average speed as a fallback. A trained model requires a compatible artifact and the optional packages in `ai_ml/requirements.txt` in the backend environment.
- The ETA dependency file specifies version ranges rather than exact pins, and no lockfile is present for those packages. Exact deployed model-library versions are therefore not established by this repository.
- The Android APKs declare minimum API 24 and target API 36. Both generated iOS projects declare deployment target 16.4. Browser support is documented only for the recorded Kali Linux/Brave Browser 158.1.100.62 evaluation environment; no minimum version or cross-browser compatibility claim is made.
- OSRM’s source default is `http://router.project-osrm.org`; use of that default sends route coordinates over HTTP. The `OSRM_API_URL` setting can point to another service endpoint.
- The web portal declares Mapbox GL and Recharts dependencies, but current source searches found no imports for either. The `VITE_MAPBOX_ACCESS_TOKEN` remains documented/configurable but is not evidence that the portal currently renders a Mapbox map.
