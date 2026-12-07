# Installation Guide

**Project:** Smart Public Transport Tracking and Commuter Information System with GPS-Based Predictive Arrival Estimation for Multicabs in Ormoc City  
**System scope:** Five pilot routes; Driver and Commuter mobile apps; System Administrator web portal

This guide explains how to install and configure the system for use, and how a developer can prepare its application components on a workstation. The deployed web portal is hosted on Railway, the API is hosted on FastAPI Cloud, and PostgreSQL is hosted by Supabase. End users do not need to install or run the backend or database.

For service releases, database migration and seed commands, and EAS build procedures, see the [Deployment Guide](Deployment%20Guide.md).

## 1. Installation options

| User | What to install or open |
|---|---|
| Driver | The signed Driver Android or iOS app distributed through the project’s EAS installation link. |
| Commuter | The signed Commuter Android or iOS app distributed through the project’s EAS installation link. |
| System Administrator | A supported web browser and the Railway-hosted Admin portal URL. |
| Developer | Git, Python, Node.js/npm, and the project components described in Section 4. |

The mobile apps connect to the FastAPI Cloud API. The Admin web portal connects to that same API. Do not enter database credentials in either mobile app or the web portal.

## 2. Install the mobile apps

### Android

1. Open the official EAS installation link for the Driver app or Commuter app on the Android device.
2. Download and install the APK provided by the project’s distribution page.
3. If Android asks, allow installation from the browser or file manager used to download the APK. Android may label this setting **Install unknown apps**.
4. Open the installed app and grant location permission when prompted. Location access is needed to show the device’s position; the Driver app also uses it to record trip GPS pings.
5. Keep device location services enabled while using location features.

Install the app using the same signing/distribution channel as its existing installation. Android will reject an update if the existing app and new APK have incompatible signing certificates. If that occurs, use the release owner’s compatible build; uninstalling first removes that app’s locally stored data.

### iOS

1. Open the official EAS iOS installation or distribution link on the iPhone.
2. Follow the distribution flow assigned to the build, including device registration or profile installation when required.
3. Install and open the app, then grant location access when prompted.

iOS installation depends on the build’s Apple signing and distribution configuration. Use the provided EAS distribution link and an eligible registered device or distribution method.

### First use

- Drivers sign in with the account credentials issued to them. If the account requires a first password change, complete that step before continuing.
- Commuters can open the live map without signing in. Grant location access to show their current position and use location-based queue prompts.
- Keep the mobile app updated through the distribution link supplied by the project. Native changes require a newly installed build; compatible JavaScript updates may be delivered through the configured Expo Updates channel.

## 3. Open the Admin web portal

1. Open the Railway public or custom HTTPS URL provided by the project administrator.
2. Sign in using a System Administrator account.
3. Use a current version of Chrome, Edge, Firefox, or Safari with JavaScript and secure HTTPS connections enabled.

The web portal is served by Railway. Its API requests go to FastAPI Cloud; a successful portal page load alone does not confirm that API access is configured. If sign-in or data loading fails, the project operator should check the Railway web deployment, its `VITE_API_BASE_URL`, FastAPI Cloud availability, and backend CORS configuration.

## 4. Prepare the project on a developer workstation

### Prerequisites

- Git
- Python 3.14.10 for the backend (pinned in `backend/.python-version` and installation-checked)
- Node.js 20 LTS or newer, with npm
- Android Studio and Android SDK for Android native builds, or Xcode on macOS for iOS native builds
- An Expo account for EAS builds and updates
- A Mapbox public access token for map display
- Access to the project’s Supabase database and FastAPI Cloud environment configuration when deploying

### Tested versions

| Component | Tested version |
|---|---|
| Python | 3.14.10 |
| Node.js | v24.22.2 |
| npm | 12.2.2 |
| Expo CLI (Driver app) | 57.0.29 |
| Expo CLI (Commuter app) | 57.0.17 |
| EAS CLI | 26.0.0 (linux-x64) |

The pinned backend dependencies have a Python 3.11 minimum (`websockets==17.0.1` sets that floor). The project pins its local and FastAPI Cloud runtime to Python 3.14.10 in `backend/.python-version`; dependency installation and `pip check` were verified on Python 3.14.10, and other Python versions have not been verified.

The app-specific Expo CLI versions differ because the apps have separate lockfiles: both `package.json` files allow Expo `~57.0.15`, but the Driver lockfile resolves Expo 57.0.28 with `@expo/cli` 57.0.29, while the Commuter lockfile resolves Expo 57.0.15 with `@expo/cli` 57.0.17.

### Get the source code

```bash
git clone <repository-url>
cd Ormoc-Transport-App
```

Use the approved release branch or commit for the system version being prepared.

### Install backend dependencies

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

On Windows PowerShell, activate the environment with:

```powershell
.venv\Scripts\Activate.ps1
```

Create `backend/.env` from `backend/.env.example` and set the values required by the target API and PostgreSQL environment. For a workstation-run API, `DATABASE_URL` must point to a PostgreSQL database reachable from that workstation, and `SECRET_KEY` must be a unique generated value. Configure email, UniSMS, and Mapbox settings when those API features are being used. Never commit `.env` or share its secrets.

After applying the Alembic migrations, run `python -m seed.seed_routes` from `backend/` to provision the terminal and five pilot routes. The script is sufficient for route provisioning and safe to rerun: it uses the configured-name terminal if present, otherwise the first existing terminal, and creates the configured terminal only if the terminal table is empty. It creates missing destination and route records, enables the five routes, preserves existing coordinates and distances, and sets Montebello geometry to the supplied observed-trip GeoJSON LineString. No separate per-route Swagger requests are required. The LineString endpoint differs from the configured Montebello destination coordinate; the script retains both supplied values. See Section 3 of the [Deployment Guide](Deployment%20Guide.md) for details.

Run the API from `backend/`:

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

The API health endpoint is `http://127.0.0.1:8000/health`. For a physical phone connecting to a workstation-run API, configure the app with the workstation’s reachable LAN address, or use the configured USB reverse port forwarding. A phone’s `localhost` points to the phone itself.

### Install the Admin web dependencies

Open another terminal:

```bash
cd web_ui/web
npm ci
```

Create `web_ui/web/.env` from `.env.example` and set:

```dotenv
VITE_API_BASE_URL=http://127.0.0.1:8000
VITE_MAPBOX_ACCESS_TOKEN=pk.your_public_mapbox_token
```

Start Vite:

```bash
npm run dev
```

The development web app is normally available at `http://localhost:5173`. Add this exact origin to the API’s `ALLOWED_ORIGINS` when using a workstation-run API. For the deployed web app, Railway provides the origin and FastAPI Cloud must allow it through CORS.

### Install mobile dependencies

Install each app separately:

```bash
cd mobile/driver-app
npm ci
```

```bash
cd mobile/commuter-app
npm ci
```

For each app, create its `.env` from that app’s `.env.example`. Set `EXPO_PUBLIC_API_URL` to the API base URL reachable from the device and set `EXPO_PUBLIC_MAPBOX_ACCESS_TOKEN` to a public Mapbox token. For a workstation-run API and a physical Android device connected by USB, use the configured reverse port and `http://127.0.0.1:8000`; over Wi-Fi, use the workstation’s LAN IP. Do not put database passwords, `SECRET_KEY`, SMTP passwords, or UniSMS secrets in Expo public variables.

Start the app’s Expo development server from its directory:

```bash
npm start
```

For native development builds, install the platform prerequisites and run the app’s configured native command (`npm run android` or, on macOS with Xcode, `npm run ios`). Mapbox and other native configuration changes require rebuilding the native app.

When a trained ETA model artifact is included in the backend installation, install its optional model runtime dependencies from the repository root. This file includes `joblib`, `pandas`, `numpy`, and `scikit-learn`:

```bash
python -m pip install -r ai_ml/requirements.txt
```

Place the packaged model at the configured `ETA_MODEL_PATH`, or at the application’s default model path `ai_ml/models/eta_model.joblib`.

## 5. Build and distribute mobile installations

The Driver and Commuter apps have separate Expo projects and EAS configuration. Configure their EAS environment variables independently, including `EXPO_PUBLIC_API_URL` and `EXPO_PUBLIC_MAPBOX_ACCESS_TOKEN`. For Android and iOS build commands, profiles, and distribution steps, follow Section 6 of the [Deployment Guide](Deployment%20Guide.md). Share only the intended EAS installation links. Build profiles and project identifiers are in each app’s `eas.json` and `app.json`.

## 6. Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| The live map loads but data fails with “CLEARTEXT communication to 127.0.0.1 not permitted.” | The installed build contains a loopback API URL. | Set `EXPO_PUBLIC_API_URL` to the deployed API URL, then create and install a new app build. |
| The live map fails with “UnknownHostException: Unable to resolve host.” | The API hostname is incorrect, or the device has an internet connection or DNS issue. | Check the API hostname and the device’s internet connection or DNS, then retry. |
| A live-map request fails with an Expo `NativeRequest` type-cast error or “shared object already released.” | The app build and Expo fetch/native module versions do not match. | Check that the app build and Expo fetch/native module versions match, then rebuild the app if needed. |
| The Admin portal loads but sign-in or data loading fails. | `VITE_API_BASE_URL` or backend `ALLOWED_ORIGINS` (CORS) is incorrect. | Check `VITE_API_BASE_URL` in the Railway web service and ensure backend `ALLOWED_ORIGINS` includes the exact Railway portal origin. |
| Android refuses to install an app update. | The update’s signing certificate does not match the installed app. | Use a build signed with the matching certificate and distribution channel. Uninstalling first removes the app’s locally stored data. |
| Password recovery email or OTP delivery fails. | SMTP or UniSMS settings are incorrect, or the delivery service reports an error. | Check the SMTP and UniSMS settings and review the backend logs. |

## 7. Configuration and security notes

- The installed apps must use the deployed FastAPI Cloud API URL or a reachable developer API URL.
- The production Admin web portal runs on Railway. Set its API URL at build time and configure the exact Railway domain in FastAPI Cloud CORS settings.
- Supabase database credentials are used only by the backend and authorized maintenance workflows.
- Variables beginning with `VITE_` or `EXPO_PUBLIC_` are included in client-side bundles and are visible to users. Use them only for public configuration such as API base URLs and restricted public map tokens.
- Keep private credentials in the appropriate service’s secret store or a developer-only ignored `.env` file.
- Schema changes are installed with Alembic migrations. Back up the database before applying production migrations, following the [Deployment Guide](Deployment%20Guide.md) and backup/recovery documentation.

## 8. Project configuration references

- Backend dependencies: [backend/requirements.txt](../../backend/requirements.txt)
- Backend environment template: [backend/.env.example](../../backend/.env.example)
- Admin web dependencies: [web_ui/web/package.json](../../web_ui/web/package.json)
- Admin web environment template: [web_ui/web/.env.example](../../web_ui/web/.env.example)
- Driver app configuration: [mobile/driver-app/app.json](../../mobile/driver-app/app.json), [mobile/driver-app/eas.json](../../mobile/driver-app/eas.json)
- Driver environment template: [mobile/driver-app/.env.example](../../mobile/driver-app/.env.example)
- Commuter app configuration: [mobile/commuter-app/app.json](../../mobile/commuter-app/app.json), [mobile/commuter-app/eas.json](../../mobile/commuter-app/eas.json)
- Commuter environment template: [mobile/commuter-app/.env.example](../../mobile/commuter-app/.env.example)

## 9. Configuration values to confirm before submission

| Configuration | Value |
|---|---|
| FastAPI Cloud API base URL (`VITE_API_BASE_URL`, `EXPO_PUBLIC_API_URL`) | `https://backend-058249b5.fastapicloud.dev` |
| Approved pilot routes | Albuera, Montebello, Puertobello, Sabang Bao, Valencia |
| Tested Python, Node.js, npm, Expo CLI, and EAS CLI versions | Python 3.14.10, Node.js v24.22.2, npm 12.2.2, Expo CLI 57.0.29 (Driver) and 57.0.17 (Commuter), EAS CLI 26.0.0 (see Section 4). |
