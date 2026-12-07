# Ormoc Transport App

**Project:** Smart Public Transport Tracking and Commuter Information System with GPS-Based Predictive Arrival Estimation for Multicabs in Ormoc City

This repository contains the Driver and Commuter mobile apps, System Administrator web portal, FastAPI backend, PostgreSQL schema, and ETA model utilities for the five pilot routes in Ormoc City.

## Documentation

- [Installation Guide](https://github.com/yeageurr/Ormoc-Transport-App/blob/SystemDocumentation/Defense%20Docs/Submitted%20Files/Reference%20Guides/Installation%20Guide.md) — end-user app installation and developer workstation setup.
- [Deployment Guide](https://github.com/yeageurr/Ormoc-Transport-App/blob/SystemDocumentation/Defense%20Docs/Submitted%20Files/Reference%20Guides/Deployment%20Guide.md) — hosting, release configuration, database migrations, EAS builds, and rollback procedures.
- [System Administrator User Manual](https://github.com/yeageurr/Ormoc-Transport-App/blob/SystemDocumentation/Defense%20Docs/Submitted%20Files/Reference%20Guides/System%20Administrator%20User%20Manual.md)
- [Driver User Manual](https://github.com/yeageurr/Ormoc-Transport-App/blob/SystemDocumentation/Defense%20Docs/Submitted%20Files/Reference%20Guides/Driver%20User%20Manual.md)
- [Commuter User Manual](https://github.com/yeageurr/Ormoc-Transport-App/blob/SystemDocumentation/Defense%20Docs/Submitted%20Files/Reference%20Guides/Commuter%20User%20Manual.md)
- Final defense documents (SRS, test cases, user stories, prototype, and UI files) are kept on the [SystemDocumentation branch](https://github.com/yeageurr/Ormoc-Transport-App/tree/SystemDocumentation).
- [System Architecture](https://github.com/yeageurr/Ormoc-Transport-App/blob/SystemDocumentation/System%20Architecture.md)
- [Database Model](https://github.com/yeageurr/Ormoc-Transport-App/blob/SystemDocumentation/Functional%20Requirements/Database%20Model.md) · [Database Matrix](https://github.com/yeageurr/Ormoc-Transport-App/blob/SystemDocumentation/Functional%20Requirements/Database%20Matrix.md) · [ERD](https://github.com/yeageurr/Ormoc-Transport-App/blob/SystemDocumentation/Defense%20Docs/Submitted%20Files/05%20-%20System%20Design%20Documentation/Entity%20Relationship%20Diagram.pdf)
- [DFD source and diagrams](https://github.com/yeageurr/Ormoc-Transport-App/blob/SystemDocumentation/Defense%20Docs/Submitted%20Files/05%20-%20System%20Design%20Documentation/DFD/DFD%20Diagrams.md) · [UML source and diagrams](https://github.com/yeageurr/Ormoc-Transport-App/blob/SystemDocumentation/Defense%20Docs/Submitted%20Files/05%20-%20System%20Design%20Documentation/UML/UML%20Diagrams.md)

## Deployed system configuration

| Component | Platform / service | Configuration point |
|---|---|---|
| Backend API | FastAPI Cloud | FastAPI Cloud environment variables; runtime pinned in `backend/.python-version`; entry point is `app.main:app`. |
| Admin web portal | Railway | Railway service variables and public HTTPS domain. |
| Driver app | Expo Application Services (EAS) | Driver app’s EAS environment and build profile. |
| Commuter app | Expo Application Services (EAS) | Commuter app’s EAS environment and build profile. |
| PostgreSQL database | Supabase | Supabase connection string is supplied to the backend as `DATABASE_URL`. |
| Database backup | GitHub Actions and private repository | Scheduled workflow creates and encrypts database backup artifacts with age. |

The deployed FastAPI Cloud API base URL is `https://backend-058249b5.fastapicloud.dev`. The Railway web origin must be allowed by backend CORS and configured as `WEB_APP_URL` where email links require it.

## Client configuration

Each client project has an `.env.example` file. For workstation configuration, copy the template to `.env` in that same project directory. For deployed services, configure values in Railway or the matching EAS environment instead.

| Variable | Component | Purpose and exposure |
|---|---|---|
| `VITE_API_BASE_URL` | Admin web portal | FastAPI API base URL; included in the built client. |
| `VITE_MAPBOX_ACCESS_TOKEN` | Admin web portal | Public Mapbox browser token; included in the built client. |
| `VITE_ANDROID_INSTALL_URL` | Admin web portal | Public Android installation link displayed on the landing page. |
| `VITE_IOS_INSTALL_URL` | Admin web portal | Public iOS installation link displayed on the landing page. |
| `EXPO_PUBLIC_API_URL` | Driver and Commuter apps | FastAPI API base URL; included in the app bundle. |
| `EXPO_PUBLIC_MAPBOX_ACCESS_TOKEN` | Driver and Commuter apps | Public Mapbox native-map token; included in the app bundle. |

`VITE_*` and `EXPO_PUBLIC_*` values are visible to users. Never put database credentials, `SECRET_KEY`, SMTP credentials, UniSMS credentials, or other secrets in them. A physical device must be configured with an API address it can reach; a device’s `localhost` refers to the device itself.

## Backend configuration

For workstation configuration, use `backend/.env.example` as the template for `backend/.env`. For the deployed API, set these values in FastAPI Cloud’s environment configuration.

| Variable(s) | Purpose | Secret? |
|---|---|---|
| `DATABASE_URL` | Supabase PostgreSQL connection string. | Yes |
| `SECRET_KEY` | Authentication token signing key. | Yes |
| `APP_NAME`, `DEBUG` | API display name and debug setting. | No; set `DEBUG=False` for deployment. |
| `ALLOWED_ORIGINS` | Browser origins permitted by CORS; include the Railway web origin. | No |
| `WEB_APP_URL` | Admin web origin used in email links. | No |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL`, `SMTP_USE_TLS` | Email delivery configuration. | `SMTP_PASSWORD` is secret. |
| `UNISMS_SECRET_KEY`, `UNISMS_SENDER_ID` | UniSMS OTP delivery configuration. | `UNISMS_SECRET_KEY` is secret. |
| `MAPBOX_DIRECTIONS_ACCESS_TOKEN` | Backend-only Mapbox Directions access. | Yes |
| `ETA_MODEL_PATH` | Optional path to a trained ETA model artifact. | No |
| `OSRM_API_URL` | Optional routing service URL. | No |

Create the initial administrator by setting `SEED_ADMIN_USERNAME`, `SEED_ADMIN_PASSWORD`, and `SEED_ADMIN_EMAIL`, then running `python -m seed.seed_admin` from `backend/`. The initial account must change its password at first sign-in. Apply schema changes with `python -m alembic upgrade head`; the Deployment Guide contains the complete migration and seed procedure.

The approved pilot routes are **Albuera, Montebello, Puertobello, Sabang Bao, and Valencia**. After applying migrations, run `python -m seed.seed_routes` from `backend/`; this seed script is sufficient for route provisioning. It uses the configured-name terminal if present, otherwise the first existing terminal, and creates the configured terminal only if the terminal table is empty. It creates missing destination and route records, enables the five routes, preserves existing coordinates and distances, and sets Montebello geometry to the supplied observed-trip GeoJSON LineString. The script is safe to rerun. The provided LineString endpoint differs from the configured Montebello destination coordinate; the script retains both supplied values. See the Deployment Guide for the procedure.

## Technology and dependency configuration

| Component | Main technologies |
|---|---|
| Backend | Python, FastAPI, SQLAlchemy, Alembic, PostgreSQL |
| Admin web | React 19, React Router 7, Vite 8, Tailwind CSS |
| Driver and Commuter apps | Expo SDK 57, React Native 0.86.2, React 19.2.3, Expo Router, native Mapbox Maps |
| ETA utilities | Python model training and inference utilities |

- Backend dependencies: [backend/requirements.txt](backend/requirements.txt)
- ETA training and optional model-serving dependencies: [ai_ml/requirements.txt](ai_ml/requirements.txt)
- Admin web dependency lockfile: [web_ui/web/package-lock.json](web_ui/web/package-lock.json)
- Driver and Commuter dependency manifests and lockfiles: `mobile/driver-app/` and `mobile/commuter-app/`

`requests` is a direct backend dependency used by SMS, Mapbox Directions, and OSRM services. If a trained ETA artifact is present at `ETA_MODEL_PATH` or the default `ai_ml/models/eta_model.joblib`, the backend needs the packages in `ai_ml/requirements.txt` to load it. If the artifact or its runtime packages are unavailable, ETA uses the distance/speed fallback. See the Deployment Guide for model deployment configuration.

The mobile apps use native Mapbox modules and require native development builds; Expo Go does not include those modules. The Installation Guide provides the app-specific development build commands.

## Recorded tool versions

| Tool | Version recorded |
|---|---|
| Python | 3.14.10; pinned in `backend/.python-version` and backend dependencies checked on this version. |
| Node.js | v24.22.2 |
| npm | 12.2.2 |
| Expo CLI (Driver app) | 57.0.29 |
| Expo CLI (Commuter app) | 57.0.17 |
| EAS CLI | 26.0.0 (linux-x64) |

The pinned backend dependencies have a Python 3.11 minimum (`websockets==17.0.1` sets that floor). The project pins its local and FastAPI Cloud runtime to Python 3.14.10 in `backend/.python-version`; dependency installation and `pip check` were verified on Python 3.14.10, and other Python versions have not been verified. Android native builds require Android Studio and the Android SDK. iOS native builds require macOS and Xcode.

The app-specific Expo CLI versions differ because the apps have separate lockfiles: both `package.json` files allow Expo `~57.0.15`, but the Driver lockfile resolves Expo 57.0.28 with `@expo/cli` 57.0.29, while the Commuter lockfile resolves Expo 57.0.15 with `@expo/cli` 57.0.17.

## Running checks

There is no backend test suite or test command defined in the repository. The web and mobile apps have no test scripts. Their available lint commands are:

| Project | Command (run from that project directory) |
|---|---|
| Admin web portal | `npm run lint` |
| Driver app | `npm run lint` |
| Commuter app | `npm run lint` |

Defect log: [CSV](https://github.com/yeageurr/Ormoc-Transport-App/blob/SystemDocumentation/Defense%20Docs/Submitted%20Files/06%20%E2%80%93%20Testing%20and%20Evaluation/Defect%20Log%20and%20Retesting%20Evidence.csv) and [PDF](https://github.com/yeageurr/Ormoc-Transport-App/blob/SystemDocumentation/Defense%20Docs/Submitted%20Files/06%20%E2%80%93%20Testing%20and%20Evaluation/Defect_Log_and_Retesting_Evidence.pdf) on the SystemDocumentation branch.

The backend dependency check was run in a fresh Python 3.14.10 virtual environment: `python -m pip install -r backend/requirements.txt`, followed by `python -m pip check`. The output was `No broken requirements found.`

## Repository layout

| Directory | Contents |
|---|---|
| `backend/` | FastAPI API, models, schemas, routers, Alembic migrations, and seed scripts |
| `web_ui/web/` | System Administrator React/Vite portal |
| `mobile/driver-app/` | Driver Expo/React Native app |
| `mobile/commuter-app/` | Commuter Expo/React Native app |
| `ai_ml/` | ETA model requirements, training, and inference utilities |
| Final defense documents | Final defense documents are kept on the [SystemDocumentation branch](https://github.com/yeageurr/Ormoc-Transport-App/tree/SystemDocumentation). |
