# Initial Project Reviewer Brief

**Project:** Smart Public Transport Tracking and Commuter Information System with GPS-Based Predictive Arrival Estimation for Multicabs in Ormoc City  
**Team:** ARTFusion  
**System version:** Current no-dispatch system  
**Prepared:** 1 December 2026  
**Purpose:** Give a project reviewer a concise explanation of the system's scope, technology choices, data model, backup/recovery approach, and GPS-data growth controls.

## 1. Project overview and scope

The system helps commuters see active multicabs on a map and provides drivers with trip recording, GPS tracking, route information, and delay broadcasting. An administrator manages Driver accounts and vehicles and reviews audit activity.

### Included scope

- **Pilot routes:** Ormoc City Terminal routes for Albuera, Sabang Bao, Puertobello, and Valencia, as listed in the route seed data. Whether a route is currently offered depends on its active status in the deployed database.
- **Vehicle class:** Multicabs. Driver and vehicle administration, trip tracking, commuter map presentation, and ETA are scoped around multicab operations.
- **Users:** Drivers and System Administrators have accounts. Commuters use the map and anonymous passenger-presence queue without creating an account.
- **Core functions:** Route-based one-way trips, live/recorded GPS, commuter vehicle map, ETA prediction, optional delay notices, anonymous terminal passenger-presence tracking, Driver account/vehicle management, audit history, and backup/recovery.

### Excluded scope

- Dispatch assignment and dispatch-operation management.
- Dispatch ticketing, QR tickets, reservations, and dispatcher accounts/apps.
- Dispatch queue numbering or ticket-based queue workflows.
- Incident reporting as a separate module.

**Queue clarification:** The commuter app has an anonymous terminal passenger-presence queue used to estimate how many commuters are waiting for a route. This is not dispatch queue management, a reservation, a numbered ticket, or a verified count of passengers aboard.

## 2. Technology stack and rationale

| Layer | Technology | Why it fits this system |
|---|---|---|
| Driver and Commuter mobile apps | React Native, Expo, TypeScript/JavaScript, Expo Router | One mobile codebase supports Android and iOS, while native location and mapping integrations provide device GPS and map behavior. The two separate apps can share the React Native ecosystem while keeping each user flow distinct. |
| Maps and location | Mapbox SDK and device location services | Mapbox renders route geometry and vehicle markers. The phone's location provider supplies GPS fixes; the backend stores trip samples and the latest Driver location. |
| Admin web portal | React, Vite, Tailwind CSS | React supports the account-management interface, Vite provides a fast development/build workflow, and Tailwind keeps page styling consistent. It is a focused portal for Driver/vehicle management and audit review. |
| Backend API | Python, FastAPI, Pydantic | FastAPI provides typed request validation and REST/WebSocket endpoints with a lightweight ASGI runtime. Python also keeps backend services in the same language ecosystem as the ETA model and its data-processing pipeline. |
| ORM and schema migrations | SQLAlchemy and Alembic | SQLAlchemy maps relational entities to application models; Alembic versions schema changes so local and hosted databases can be upgraded in a controlled order. |
| Database | PostgreSQL hosted on Supabase | PostgreSQL provides relational constraints, transactions, indexes, and JSON support. Supabase supplies managed PostgreSQL hosting suited to a capstone deployment, while the database remains accessible through standard PostgreSQL tooling. Coordinates are stored as numeric latitude/longitude and route geometry as JSON; the project does not depend on PostGIS for its current geofence/map logic. |
| Real-time updates | WebSockets, with REST refresh/recovery | WebSockets push queue-count and targeted notification events to connected Driver clients without waiting for the next poll. REST remains the durable read/write interface and can refresh the count after a dropped connection. The Commuter live map polls the backend for current vehicle and delay-notice data. |
| ETA model | scikit-learn `HistGradientBoostingRegressor`, with pandas/NumPy/joblib | The model estimates remaining trip time from route progress, GPS speed, route-level speed context, elapsed time, direction, and local time features. HistGradientBoostingRegressor handles nonlinear tabular relationships; the API can use a clearly labeled distance/speed fallback when the model or required live inputs are unavailable. |
| Messaging | SMTP email and UniSMS | Email and SMS deliver account verification and password-recovery codes or account notices through provider integrations configured in the backend environment. Provider credentials stay outside source code. |
| Backup and archival automation | GitHub Actions and `age` encryption | Scheduled workflows run independently of application traffic, can use protected GitHub secrets, and publish recovery artifacts outside the live database service. `age` public-key encryption lets the workflow encrypt without possessing the private decryption key. |

## 3. Database structure and why entities are separated

The system uses a normalized relational model: each table represents a record type with its own lifecycle and relationships. Separating these records avoids repeating the same Driver, route, or vehicle data in every trip, supports foreign-key validation, and lets high-volume GPS history be managed separately from account and trip summaries.

### Application tables

| Table | Purpose and relationship |
|---|---|
| `accounts` | Login identity, role, status, password hash, and initial-password state. A Driver profile links to an account; Admin accounts do not need a Driver profile. |
| `users` | Driver's personal, contact, and license details. `account_id` links the profile to its credentials; this separation keeps authentication data apart from the Driver profile. |
| `vehicles` | Vehicle identity, owner, optional borrower, body/plate/registration information, condition, and activity state. A borrower references the same vehicle record without replacing its canonical owner. |
| `terminals` | Terminal identity and geofence boundaries. Routes use a terminal as their origin; commuter presence and geofence events refer to terminals. |
| `destinations` | Named destination and coordinates, separated so routes can reference a stable endpoint rather than duplicating its address and coordinates. |
| `routes` | Connects a terminal to a destination and stores distance, optional average-duration reference, active state, and route geometry. Trips and commuter queue sessions reference routes. |
| `trips` | One route-based trip leg, directly linked to one Driver, vehicle, and route. Direction (`outgoing`/`returning`) is separate from the completion flag. |
| `gps_logs` | Ordered raw GPS samples for a trip, including coordinates, time, speed, and optional accuracy. Kept apart from `trips` because a single trip can generate many samples and this table grows much faster. |
| `driver_locations` | The latest known location for a Driver/vehicle, one row per Driver. It supports current map display without scanning the full historical `gps_logs` table. |
| `trip_pause_events` | Separate pause/resume intervals and optional delay reason/details/broadcast choice. A trip can have multiple pause events; pause history does not overwrite the trip summary. |
| `geofence_events` | Records terminal enter/exit events for a vehicle, separately from the latest location and trip samples so transitions can be reviewed. |
| `passenger_queue_entries` | Anonymous commuter presence session tied to one route and terminal. It uses an opaque session token and timestamps instead of a commuter account or passenger identity. |
| `notifications` | Persistent account-targeted messages with their own read state and creation time. This lets clients retrieve missed notifications after reconnecting. |
| `audit_logs` | Actor, action, affected record, outcome, context, and timestamp. Kept separate from operational tables so reviewing an action does not depend on reconstructing it from current account/vehicle values. |
| `email_verifications` | Pending email-change OTP challenge, expiry, attempt count, and hashed code, separate from the committed email address. |
| `password_reset_otps` | Password-recovery OTP state, delivery target, expiry, cooldown, and hashed verification/reset values. Isolated from account credentials to control the temporary recovery lifecycle. |
| `password_change_otps` | OTP state for authenticated password changes, separate from password recovery because the two flows have different authorization and verification lifecycles. |

### Main relationship flow

```text
accounts ── 0..1 users (Driver profile)
users ── vehicles (owner) and optional vehicles (borrower)
terminals ── routes ── destinations
users + vehicles + routes ── trips ── gps_logs
trips ── trip_pause_events
users + vehicles ── driver_locations
terminals + vehicles ── geofence_events
routes + terminals ── passenger_queue_entries
accounts ── notifications, audit_logs, and account-specific OTP records
```

The repository's [Database Model](../Functional%20Requirements/Database%20Model.md), [Database Matrix](../Functional%20Requirements/Database%20Matrix.md), and [ERD](../Functional%20Requirements/Entity%20Relationship%20Diagram.md) provide more schema detail. This brief lists the current ORM entities; `alembic_version`, if present, is migration metadata rather than an application table.

## 4. Backup and recovery process

The team operates the scheduled backup workflows in a **separate private GitHub repository**. They are not part of the mobile/web request path and are maintained outside this application repository.

### Full database backup

1. **Schedule:** GitHub Actions runs the full PostgreSQL backup daily at **02:00 Philippine time**.
2. **Connect:** The workflow uses the Supabase PostgreSQL session-pooler connection string stored as a protected GitHub secret; secrets are not placed in the repository or generated artifact in plaintext.
3. **Dump:** It creates a database dump containing the schema and data.
4. **Encrypt:** The dump is encrypted with `age` using a public key. Only the holder of the matching private key can decrypt it.
5. **Store off-platform:** The encrypted `dump.age` artifact is uploaded to a private GitHub repository, separate from the live Supabase project.

### Restore and recovery

- Retrieve the required encrypted artifact from the private backup repository.
- Decrypt it in a controlled environment using the protected private key.
- Restore it to a PostgreSQL/Supabase target, preferably a separate recovery/test project first.
- Validate the restored schema and data before treating it as a recovery copy.

The team reports testing recovery by restoring a dump into a separate Supabase project and comparing the restored database with the source. The operational goal for scheduled backups is a worst-case recovery point of up to 24 hours, based on the daily schedule; actual recovery time depends on dump size, transfer, and restore duration.

GitHub Actions is used because scheduled automation is repeatable, independent of a developer workstation, and can store deployment credentials as protected secrets. The private repository keeps the encrypted recovery copy off the primary database platform. Encryption limits the value of an artifact if repository access is compromised, provided the decryption key remains protected separately.

## 5. Managing database growth, especially `gps_logs`

`gps_logs` is expected to be the largest and fastest-growing application table. During active trips the Driver app captures location samples at approximately five-second intervals when the device can provide fixes. Each accepted sample is associated with a trip. This produces many small rows per trip, while accounts, vehicles, routes, and trip summaries grow much more slowly.

### Current growth-control approach

The team operates a separate scheduled GPS archive/cleanup workflow:

1. **Select:** Identify completed trips with no new GPS samples for at least 16 days.
2. **Export:** Select the GPS samples belonging to exactly that eligible trip set and create an archive artifact.
3. **Verify:** Compare the exported trip/sample counts with the selected source records. A mismatch stops cleanup.
4. **Protect and store:** Encrypt the archive and upload it to the off-platform private backup repository.
5. **Delete narrowly:** After successful export and verification, remove only the GPS samples for that same archived trip set. The process is trip-scoped rather than deleting arbitrary rows based only on a timestamp cutoff.
6. **Retain trip summaries:** Keep the `trips` rows and their route, driver, vehicle, direction, timing, completion, and measured-summary fields. The cleanup targets raw GPS samples, not the trip record.

This separation reduces primary-database storage while preserving trip-level operational history and an encrypted archive of older detailed paths. If selection, export, verification, encryption, or upload fails, cleanup should not proceed; the source pings remain available for a later retry.

### Why this is safer than simple age-based deletion

- It selects a stable set of completed trips, so active trips are not archived or partially erased.
- Export and deletion use the same trip list, preventing a broad time filter from deleting records that were not included in the archive.
- Count verification checks that exported data represents the selected source before deletion.
- Trip summaries remain queryable in the live application even after old raw path points are archived.
- Off-platform encrypted copies support recovery independently of the production database.

### Review note on long-term model training

The current ETA training-data exporter reads eligible GPS samples from the live PostgreSQL database. Archived samples are not automatically re-imported by that exporter. If future retraining needs data older than the live retention window, the team must use the protected archive through a controlled training-data pipeline or restore the relevant sample set before export. This keeps archive retention and model-training needs consistent without leaving all old GPS points in the operational database.

## 6. Reviewer summary

- This is a route-based Driver and Commuter information system for pilot multicab routes, not a dispatch-ticketing platform.
- The relational schema separates identity, operational entities, high-volume GPS history, latest location, audit history, and temporary verification state according to different purposes and lifecycles.
- PostgreSQL is the durable source of truth; REST reads/writes persisted state, while WebSockets distribute selected live updates.
- Daily encrypted backups protect full schema/data state; a separate trip-scoped archive process controls growth in raw GPS history.
- GPS deletion is preceded by export and verification, and the trip summary is retained. Older archived GPS must be made available explicitly if it is needed for future model retraining.

## 7. Source references

- [System Architecture](../System%20Architecture.md)
- [Database Model](../Functional%20Requirements/Database%20Model.md)
- [Database Matrix](../Functional%20Requirements/Database%20Matrix.md)
- [Entity Relationship Diagram](../Functional%20Requirements/Entity%20Relationship%20Diagram.md)
- Route seed data: `backend/seed/seed_routes.py`
- SQLAlchemy entities: `backend/app/models/`
- Alembic migrations: `backend/alembic/versions/`
