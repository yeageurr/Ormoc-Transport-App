# Software Requirements Specification (SRS): Non-functional Requirements — Reliability

**Document ID:** SRS-NFR-REL
**Version:** 1.0
**Review date:** 2026-11-29

## 1. Purpose and scope

This document defines continuity and recoverability requirements for backend state changes, Driver trips/GPS, Commuter queue presence, notifications, and authentication.

## 2. Requirements

### 2.1 API and persistent state

- **SRS-NFR-REL-API-001:** The backend shall report a state-changing operation as successful only after its required database transaction commits.
- **SRS-NFR-REL-API-002:** A transient notification, email, SMS, or WebSocket delivery failure shall not roll back an already committed trip, profile, account, or queue state unless the operation explicitly requires delivery as a precondition.
- **SRS-NFR-REL-API-003:** Retryable state-changing requests shall either be idempotent or return enough state for a client to determine whether the original request committed before retrying.

### 2.2 Driver trips and GPS

- **SRS-NFR-REL-TRIP-001:** A trip start, pause/resume event, and trip completion shall remain associated with the same persisted trip record after app navigation or process restart.
- **SRS-NFR-REL-GPS-001:** The Driver app shall retain captured GPS samples in durable local storage when uploads fail and automatically retry synchronization after connectivity returns. Samples shall be removed from the local queue only after server acknowledgement.
- **SRS-NFR-REL-GPS-002:** GPS retry shall not create duplicate server samples; each sample shall have a stable client-generated identifier or equivalent idempotency mechanism.
- **SRS-NFR-REL-GPS-003:** If GPS permission, GNSS service, or a fresh fix is unavailable, the app shall indicate the limitation and shall not represent an old fix as a current reading.

### 2.3 Commuter passenger queue

- **SRS-NFR-REL-QUEUE-001:** If a queue heartbeat or leave request fails, the app shall preserve its session token and retry while the session remains valid and the app can run.
- **SRS-NFR-REL-QUEUE-002:** The backend shall exclude inactive or stale queue entries from counts even when a commuter app closes without sending a leave event.
- **SRS-NFR-REL-QUEUE-003:** Loss of WebSocket delivery shall not prevent the Driver from refreshing the authoritative queue count through REST.

### 2.4 Notifications and authentication

- **SRS-NFR-REL-NOTIF-001:** Persistent in-app notifications shall remain retrievable after reconnect even if real-time delivery fails.
- **SRS-NFR-REL-AUTH-001:** A temporary network failure during session restoration shall result in a recoverable loading/error state, not a permanently blank screen or silent deletion of valid credentials.

### 2.5 Database backup and GPS archive

- **SRS-NFR-REL-BACKUP-001:** GitHub Actions shall create a full PostgreSQL dump of the current schema and data on a daily 02:00 Asia/Manila schedule, encrypt it with age, and publish the dump.age artifact to a private GitHub repository.
- **SRS-NFR-REL-BACKUP-002:** The backup workflow shall support restoration of the encrypted dump to a separate PostgreSQL/Supabase database. Restore validation shall compare the recovered schema and data with the source dump contents.
- **SRS-NFR-REL-GPS-ARCHIVE-001:** A separate GitHub Actions workflow shall select GPS pings at least 16 days old and publish a dump artifact containing those selected records for archival and recovery.
- **SRS-NFR-REL-GPS-ARCHIVE-002:** The GPS archive artifact shall preserve the selected ping records and their trip references so archived data can be associated with its source trip.

## 3. System behavior

- Trip state and pause/resume history persist across navigation and app restart. State-changing API responses follow committed database transactions, and retryable operations use idempotent behavior.
- GPS samples are durably queued on the Driver device during connectivity loss and synchronized after reconnection. The server acknowledges samples and deduplicates stable client identifiers; location capture follows device permission and GNSS availability.
- Commuter queue heartbeats renew presence, and the backend excludes stale sessions even when a client closes without an explicit leave event. REST retrieval recovers the Driver count when WebSocket delivery is interrupted.
- In-app notifications persist for retrieval after reconnect. Email, SMS, and WebSocket delivery are handled independently from committed account/trip state, with retry behavior for transient delivery failures.
- GitHub Actions produces a daily age-encrypted full-database dump artifact and a separate GPS-ping archive artifact for records at least 16 days old. A restore of the full dump has been tested against a separate Supabase project and compared with the original database.
