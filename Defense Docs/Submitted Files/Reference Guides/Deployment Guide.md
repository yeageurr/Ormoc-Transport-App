# Deployment Guide

**Project:** Smart Public Transport Tracking and Commuter Information System with GPS-Based Predictive Arrival Estimation for Multicabs in Ormoc City  
**System scope:** Five pilot routes; Commuter and Driver mobile apps; System Administrator web portal  
**Hosting:** FastAPI Cloud, Supabase PostgreSQL, Railway, and Expo Application Services (EAS)

This guide describes how to release the current system using the project’s configured services. Keep credentials in each provider’s secret/environment settings. Never commit `.env` files or put private keys in Vite/Expo public variables.

For end-user app installation and developer workstation setup, see the [Installation Guide](Installation%20Guide.md).

## 1. Deployment topology

```text
Driver App ───────┐
                  ├── HTTPS/REST ── FastAPI Cloud ── PostgreSQL ── Supabase
Commuter App ─────┘        │                │
                           │                ├── SMTP email
Admin Web ─────── HTTPS ───┘                ├── UniSMS OTP
       Railway                                 └── Mapbox Directions (server-side)

Mobile binaries and compatible app updates: Expo Application Services
Database backups: scheduled GitHub Actions workflow → age-encrypted artifact → private repository
```

The API base URL used by the mobile apps and web portal is listed in the configuration note at the end of this guide. The Admin web URL is the public/custom domain configured for its Railway service. Use that exact HTTPS origin in backend CORS and the Admin web email-link configuration.

## 2. Release preparation

1. Select the approved release commit and confirm its migrations and application code are present.
2. Review the change set and confirm the five route names are consistent: Albuera, Montebello, Puertobello, Sabang Bao, and Valencia.
3. Confirm the scheduled database backup has produced a recent encrypted artifact. The backup and restore procedure is documented in [Backup and Restore Process and Evidence](../Backup,%20Recovery,%20and%20Maintenance/Backup%20and%20Restore%20Process%20and%20Evidence.pdf).
4. Prepare the service secrets listed below in their provider dashboards.
5. Apply database migrations before deploying API code that depends on the new schema.

## 3. Supabase PostgreSQL

### Configure the database

Use the Supabase project’s PostgreSQL connection string for the application database. Store it as the FastAPI Cloud secret `DATABASE_URL`; use a connection method that is reachable from FastAPI Cloud. Use the session-pooler connection string for scheduled backup jobs when that is the configured backup connection.

The target database must contain the current schema and reference data required by the application, including the terminal and five pilot routes. Route names, active state, route geometry, coordinates, and terminal geofence values should match the approved system configuration.

### Apply migrations

Run migrations from the backend project directory with `DATABASE_URL` set to the target Supabase database:

```bash
cd backend
python -m alembic upgrade head
python -m alembic current
```

Confirm the reported revision is the repository’s Alembic head before continuing. Take a fresh encrypted backup before schema changes. Use a forward migration to correct a deployed schema; do not use a downgrade as a routine release rollback.

### Seed the terminal and pilot routes

From `backend/`, run the repeat-safe route seed after migrations and before connecting the apps:

```bash
cd backend
python -m seed.seed_routes
```

This seed script is sufficient for route provisioning. It uses the configured-name terminal if present, otherwise the first existing terminal, and creates the configured terminal only if the terminal table is empty. It creates missing destination and route records, preserves existing coordinates and route distances, enables all five approved routes, and sets Montebello geometry to the supplied observed-trip GeoJSON LineString. Existing Montebello geometry is replaced with the seeded LineString when this script runs. The terminal geofence, Montebello destination coordinates, fallback distance, and geometry are in `backend/seed/seed_routes.py`. The LineString endpoint differs from the configured Montebello destination coordinate; the seed retains both supplied values.

### Create the initial administrator

The initial administrator is created by `backend/seed/seed_admin.py`. Set these values securely in the one-off command environment:

```text
SEED_ADMIN_USERNAME
SEED_ADMIN_PASSWORD
SEED_ADMIN_EMAIL
SEED_ADMIN_NAME   (optional; defaults to “System Admin”)
```

Then, from `backend/` with the target `DATABASE_URL` selected, run:

```bash
python -m seed.seed_admin
```

The seed leaves an existing administrator account and its status/password unchanged. Remove the one-off seed credentials from the command environment after the account is created. The account requires a password change on first sign-in.

## 4. FastAPI Cloud backend

### Runtime environment variables

Configure these in the FastAPI Cloud app’s Environment Variables page. Mark credentials and tokens as secrets.

Use the table below as the deployment configuration checklist rather than importing `backend/.env.example` wholesale; the template also contains development defaults and seed placeholders.

| Variable | Purpose |
|---|---|
| `DATABASE_URL` | Supabase PostgreSQL connection string. Secret. |
| `SECRET_KEY` | Signs authentication tokens. Generate a unique, high-entropy value. Secret. |
| `APP_NAME` | API name returned by the root endpoint and shown in API docs. |
| `DEBUG` | Set to `False` for the deployed service. |
| `ALLOWED_ORIGINS` | Comma-separated browser origins permitted by CORS. Include the exact Railway Admin web origin; do not include paths. |
| `WEB_APP_URL` | Public Admin web origin used for email links. |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL`, `SMTP_USE_TLS` | SMTP configuration for account email flows. Password is secret. |
| `UNISMS_SECRET_KEY`, `UNISMS_SENDER_ID` | UniSMS credentials and sender for OTP messages. Secret key is secret. |
| `MAPBOX_DIRECTIONS_ACCESS_TOKEN` | Backend-only token for Mapbox Directions requests, if configured for the service. Secret. |
| `ETA_MODEL_PATH` | Optional path to the deployed ETA model artifact when the service uses a non-default artifact path. |
| `OSRM_API_URL` | Optional routing service URL; the code has a public OSRM default. |

The pinned backend dependencies have a Python 3.11 minimum (`websockets==17.0.1` sets that floor). The project pins its local and FastAPI Cloud runtime to Python 3.14.10 in `backend/.python-version`; dependency installation and `pip check` were verified on Python 3.14.10, and other Python versions have not been verified.

The backend checks `ETA_MODEL_PATH`, defaulting to `ai_ml/models/eta_model.joblib`. A trained model needs the packages listed in `ai_ml/requirements.txt` (`joblib`, `pandas`, `numpy`, and `scikit-learn`) available in the FastAPI Cloud backend environment, as well as the model artifact at that path. The inference code imports `joblib` and `pandas`, then loads the serialized estimator, which requires its scikit-learn classes. If the model file is absent, or the optional imports/model runtime are unavailable, the API uses its distance/speed fallback instead of loading the trained model. Install the optional dependencies from the repository root with `python -m pip install -r ai_ml/requirements.txt` when preparing a backend environment that will serve the trained model.

Do not set `DATABASE_URL`, `SECRET_KEY`, SMTP credentials, or the UniSMS secret in Railway `VITE_*` variables or Expo `EXPO_PUBLIC_*` variables.

### Deploy the API

Authenticate the FastAPI Cloud CLI and link `backend/` to the existing FastAPI Cloud application. From the `backend/` directory, deploy the app:

```bash
cd backend
fastapi deploy
```

Select the existing API application when prompted. Review the deployment result and service logs in FastAPI Cloud. The application entry point is `app.main:app`.

### Confirm API readiness

Open these endpoints on the deployed domain:

- `/` — returns the application name and `running` status.
- `/health` — returns `{"status":"ok"}`.
- `/docs` — displays the FastAPI OpenAPI interface.

A healthy status confirms the API process responds. Also confirm that an authenticated database-backed request succeeds, the deployed Alembic revision is current, and CORS permits the exact Admin web origin.

## 5. Admin web portal on Railway

### Service configuration

Configure the Railway service for the monorepo as follows:

- **Repository:** the Ormoc Transport App GitHub repository.
- **Root directory:** `/web_ui/web`.
- **Build command:** `npm ci && npm run build`.
- **Start command:** serve the generated `dist` directory as a single-page app and bind to Railway’s `$PORT`.
- **Public networking:** generate or attach the Admin web domain in the Railway service settings and use HTTPS.

Railway must run a static-file server for the Vite build output; `web_ui/web/package.json` does not define a start script. For a new service, a suitable command is `serve --single --listen $PORT dist`, with `serve` installed as a project dependency. Preserve the existing service’s configured static-file server if it already serves `dist` and falls back to `index.html` for React Router paths.

### Railway environment variables

Set these for the Railway web service before deploying:

| Variable | Value |
|---|---|
| `VITE_API_BASE_URL` | Use the FastAPI Cloud API base URL listed in the configuration note at the end of this guide. |
| `VITE_MAPBOX_ACCESS_TOKEN` | Public Mapbox token restricted to the required browser map usage. |
| `VITE_ANDROID_INSTALL_URL` | Android EAS installation/download URL shown on the landing page. |
| `VITE_IOS_INSTALL_URL` | iOS EAS installation page or distribution URL shown on the landing page. |

Vite embeds `VITE_*` values in the built frontend. Changing one requires a new Railway build/deployment. Treat Mapbox public tokens as visible to users and restrict their allowed origins/scopes in Mapbox.

### Publish the web portal

Deploy the selected branch through the linked Railway service. Railway can deploy automatically from the connected GitHub branch; review the build and deployment logs after each release. After deployment, open the Railway public domain and verify the landing page, sign-in, `/users`, `/audit-logs`, and `/account`. Refresh each nested URL directly to confirm SPA fallback. Confirm browser requests reach the FastAPI URL without CORS errors.

## 6. Driver and Commuter apps with EAS

The two mobile apps are separate Expo projects with separate EAS project IDs and build profiles. Configure their EAS environments separately.

### Mobile environment variables

For each app, set the variables in the EAS environment used by its selected build profile:

| Variable | Purpose |
|---|---|
| `EXPO_PUBLIC_API_URL` | Use the FastAPI Cloud API base URL listed in the configuration note at the end of this guide. |
| `EXPO_PUBLIC_MAPBOX_ACCESS_TOKEN` | Public Mapbox token used by the native map SDK. Restrict it to the required Maps/Styles APIs. |

`EXPO_PUBLIC_*` values are compiled into the mobile application and are visible to the app user. Do not put provider secrets or database credentials in these variables. Android native Mapbox downloads no longer require a private Downloads token in this project’s generated Gradle configuration.

### Build installable releases

The existing `preview` profile is configured for internal distribution. From each app directory, build the required platform:

```bash
cd mobile/driver-app
npx eas-cli@latest build --platform android --profile preview
npx eas-cli@latest build --platform ios --profile preview
```

```bash
cd mobile/commuter-app
npx eas-cli@latest build --platform android --profile preview
npx eas-cli@latest build --platform ios --profile preview
```

Use the resulting EAS installation/distribution links for authorized users. For iOS internal installation, use the Apple provisioning/distribution flow required by the EAS build. The current product’s download page describes these as unofficial builds, not App Store or Play Store releases.

Use the `production` profile only for the release path configured for the intended store or distribution channel. Follow Expo’s account credential and signing prompts for each app/platform. The project has distinct app identifiers in each `app.json`.

### OTA updates

For JavaScript and bundled-asset changes that remain compatible with the installed native runtime, publish an EAS Update to the matching channel from the relevant app directory. Changes to native modules, permissions, app identifiers, native configuration, or runtime version require a new EAS build. Rebuild after changing the API URL or other build-time configuration to ensure the installed binary contains the intended values.

Update the Railway `VITE_ANDROID_INSTALL_URL` and `VITE_IOS_INSTALL_URL` to the approved EAS links after generating new builds, then redeploy the landing page.

## 7. Release order and post-deployment validation

Deploy in this order:

1. Complete and confirm the encrypted database backup.
2. Apply Supabase migrations and verify the Alembic head.
3. Confirm the five routes and terminal configuration are present.
4. Configure FastAPI Cloud variables and deploy the backend.
5. Confirm health, authentication, database-backed API access, email/SMS delivery configuration, and CORS.
6. Configure Railway variables and deploy the web portal.
7. Configure EAS variables and build both mobile apps for the required platforms.
8. Set the landing-page installation links and redeploy the Railway web service.

Review this checklist after release:

- Admin can sign in and open the driver accounts, audit trail, and account pages.
- A Driver can sign in, retrieve assigned vehicle/profile data, start and complete a route trip, and upload GPS pings.
- The Commuter app can load the live map and public route/vehicle data from the deployed API.
- The trip GPS location appears on the Commuter map, and trip ETA/delay information follows the configured API behavior.
- OTP flows use the configured UniSMS sender and email flows use the configured SMTP service.
- App logs show the deployed API hostname, and no installed build points to a loopback or development address.
- The public landing page offers the correct Android/iOS installation links and direct React Router URLs load after refresh.

## 8. Rollback and maintenance

- **Web:** use the Railway service’s deployment history to redeploy the previous successful deployment.
- **API:** deploy the previous compatible application revision through FastAPI Cloud. Keep the deployed database schema compatible with that revision.
- **Database:** use the encrypted backup and documented restore procedure for recovery. Schema changes should use a reviewed forward migration; restore the database when a migration requires data recovery.
- **Mobile:** distribute a new EAS build for native changes. For compatible JavaScript/asset updates, publish an EAS Update to the correct channel.
- **Credentials:** rotate compromised API, database, SMTP, UniSMS, and Mapbox credentials in their provider dashboards, then redeploy the services/builds that consume them.
- **Recurring operations:** retain the scheduled GitHub Actions database backup and GPS archive workflows, review their run status, and preserve encrypted artifacts in the private repository.

## 9. Configuration references

- Backend variable template: [backend/.env.example](../../backend/.env.example)
- Web variable template: [web_ui/web/.env.example](../../web_ui/web/.env.example)
- Driver build profiles: [mobile/driver-app/eas.json](../../mobile/driver-app/eas.json)
- Commuter build profiles: [mobile/commuter-app/eas.json](../../mobile/commuter-app/eas.json)
- FastAPI Cloud environment-variable guide: [FastAPI Cloud docs](https://fastapicloud.com/docs/builds-and-deployments/environment-variables/)
- FastAPI Cloud Python-version guide: [FastAPI Cloud docs](https://fastapicloud.com/docs/builds-and-deployments/install-dependencies/)
- FastAPI Cloud deploy command: [FastAPI Cloud CLI docs](https://fastapicloud.com/docs/fastapi-cloud-cli/deploy/)
- Railway deployment basics: [Railway docs](https://docs.railway.com/build-deploy)
- Railway monorepo configuration: [Railway docs](https://docs.railway.com/deployments/monorepo)
- Railway Vite static-site start command: [Railway docs](https://docs.railway.com/deployments/troubleshooting/no-start-command-could-be-found)
- EAS environment variables: [Expo docs](https://docs.expo.dev/eas/environment-variables/usage/)
- EAS Build: [Expo docs](https://docs.expo.dev/build/)

## 10. Configuration values to confirm before submission

| Configuration | Value |
|---|---|
| FastAPI Cloud API base URL (`VITE_API_BASE_URL`, `EXPO_PUBLIC_API_URL`) | `https://backend-058249b5.fastapicloud.dev` |
| Approved pilot routes | Albuera, Montebello, Puertobello, Sabang Bao, Valencia |
