# System Test Cases — Ormoc Transport App (No Dispatch)

**Document ID:** STC-ND-001  
**Version:** 1.0  
**Review date:** 2026-10-31  
**Source baseline:** `main` no-dispatch system; traceability is to the current `Functional Requirements/` SRS documents.

## 1. Purpose and scope

This document defines end-to-end system test cases for the Driver mobile app, Commuter mobile app, Admin web portal, and FastAPI backend. It covers the current no-dispatch scope: account access, driver/vehicle management, route-based trips, GPS, passenger presence queue, commuter delay notices, notifications, dashboards, and audit records.

Dispatch ticketing, reservations, QR tickets, dispatcher workflows, and incident reporting are excluded. A pause-related delay notice is included because it is a distinct commuter-facing feature in the current system.

## 2. Test conventions

- **Test level:** system / end-to-end, using the mobile clients, web portal, API, and a non-production database together.
- **Execution status:** all cases start as `Not Run`. When executed, record the actual result, date, tester, available app/build and API/database identifiers, and defect ID. If an exact revision is unavailable, write `not recorded`; this alone does not block execution.
- **Priority:** `P1` = core access or trip/queue path; `P2` = important supporting behavior; `P3` = secondary or environment-dependent behavior.
- **Data safety:** use dedicated test accounts, test vehicles/routes, and disposable trips/queue sessions. Never exercise suspension, trip creation, OTP delivery, or destructive migration tests on production accounts/data.
- **Time handling:** date-boundary and daily metric cases use `Asia/Manila` unless a case says otherwise.
- **External services:** SMS cases require configured UniSMS and a test number/account whose delivery can be verified; email cases require configured SMTP and a mailbox controlled by the tester.

## 3. Entry criteria and test setup

Before execution:

1. Confirm the backend, clients, and target database are the intended test environment. Record available app/build identifiers and API/database revisions; if an exact identifier cannot be retrieved, record it as `not recorded` rather than delaying the test.
2. Confirm the test database is at the source Alembic head and contains an active terminal, at least one active route with geometry, and test multicab vehicles.
3. Create one active Driver with a vehicle, one Admin, a suspended Driver, a disabled Driver, and a second Driver for authorization/ownership checks.
4. Configure one account with verified email and one with a valid Philippine mobile number. Verify SMTP/UniSMS settings without exposing provider secrets in test evidence.
5. Install current Driver and Commuter builds on supported test devices; grant location permissions and enable device location. Use a known location inside and outside the terminal geofence.
6. Ensure a second device/session can observe commuter map and Driver queue changes. For GPS timing tests, allow the app to remain foregrounded and record the device/network conditions.

## 4. System test cases

### 4.1 Authentication and accounts

| ID | Traceability | Scenario and test data | Steps | Expected result | Priority | Status |
|---|---|---|---|---|---|---|
| ST-AUTH-001 | SRS-ND-AUTH-FR-001, FR-002 | Driver signs in through Driver portal with valid phone username and password. | Open Driver app; submit valid credentials. | Authentication succeeds and the Driver reaches the appropriate protected flow. No other portal's role is disclosed. | P1 | Pass |
| ST-AUTH-002 | SRS-ND-AUTH-FR-002 | Invalid password, unknown username, or role mismatch at a portal. | Submit credentials that are invalid or belong to a different portal role. | Access is denied with the generic account/credential failure behavior; no protected data is returned and the response does not disclose another portal's account role. | P1 | Pass |
| ST-AUTH-003 | SRS-ND-AUTH-FR-002 | Suspended and disabled Driver accounts attempt login. | Attempt login once with each inactive test account. | Both accounts are denied; account remains unchanged and the client receives no protected session. | P1 | Pass |
| ST-AUTH-004 | SRS-ND-AUTH-FR-003 | New account requires initial password change. | Sign in with a new account; try navigating to Home before changing the temporary password; complete a valid password change and sign in again. | Protected app functions are blocked until successful change; `must_change_password` becomes false; subsequent login reaches normal app flow. | P1 | Pass |
| ST-AUTH-005 | SRS-ND-AUTH-FR-004, FR-005 | Password recovery by email OTP. | Request reset for a test email; retrieve OTP; submit correct OTP; set and confirm a valid new password; log in. | OTP is delivered and validated; password is replaced; the new password works and the old one fails. OTP/password secrets are not exposed in client-visible responses or logs. | P1 | Pass |
| ST-AUTH-006 | SRS-ND-AUTH-FR-004, FR-007 | Password recovery by mobile OTP. | Request reset for a test Philippine mobile number; retrieve the SMS OTP; verify it; set a new password; log in. | UniSMS delivers the OTP; verification and password reset succeed; login accepts the new password. | P1 | Pass |
| ST-AUTH-007 | SRS-ND-AUTH-FR-008 | OTP resend cooldown. | Request a code, attempt another request inside 60 seconds, then test the three-send limit and subsequent cooldown using controlled time or recorded timestamps. | Resend requests are blocked during the 60-second cooldown; after three sends, the three-minute cooldown is applied. The test records exact observed API responses/times. | P2 | Pass |
| ST-AUTH-008 | SRS-ND-AUTH-FR-005, FR-006 | Password policy and logout. | Submit a password that violates configured validation; then log in successfully and log out. | Invalid password is rejected without changing credentials. Logout clears the local access token and protected pages require authentication. | P1 | Pass |

### Recorded execution results — Authentication and accounts

| Test case | Actual result | Tester | Date | Status |
|---|---|---|---|---|
| ST-AUTH-001 | Pass — valid Driver credentials were accepted and the protected Driver flow opened. | Driver | December 2–3, 2026 | Pass |
| ST-AUTH-002 | Pass — both portal role-mismatch checks were denied as expected: Driver credentials in the Admin portal and Admin credentials in the Driver app. | Developers | November 20, 2026 | Pass |
| ST-AUTH-003 | Pass — inactive Driver sign-ins were denied as expected during the reported post-debug test run. | Driver | December 2–3, 2026 | Pass |
| ST-AUTH-004 | Pass — the initial password-change flow behaved as expected during the reported post-debug test run. | Driver | December 2–3, 2026 | Pass |
| ST-AUTH-005 | Pass — email password recovery behaved as expected during the reported post-debug test run. | Driver | December 2–3, 2026 | Pass |
| ST-AUTH-006 | Pass — UniSMS mobile password recovery behaved as expected during the reported post-debug test run. | Driver | December 2–3, 2026 | Pass |
| ST-AUTH-007 | Pass — OTP resend cooldown behavior matched the expected limits during the reported post-debug test run. | Driver | December 2–3, 2026 | Pass |
| ST-AUTH-008 | Pass — password policy and logout behavior matched the expected results during the reported post-debug test run. | Driver | December 2–3, 2026 | Pass |

**Known policy exception:** repeated failed-login throttling and OTP verification-attempt limits are not implemented in the current source. Do not mark them passed unless implemented and separately verified.

### 4.2 Driver account, profile, and vehicle management

| ID | Traceability | Scenario and test data | Steps | Expected result | Priority | Status |
|---|---|---|---|---|---|---|
| ST-USER-001 | SRS-ND-ADMIN-FR-001, FR-007 | Admin creates Driver with a new vehicle. | In Admin portal, enter valid personal/license data and vehicle fields; submit. | Driver and vehicle are created and linked; vehicle type is fixed to Multicab; account requires initial password setup; success is shown only after backend success. | P1 | Pass |
| ST-USER-002 | SRS-ND-ADMIN-FR-002, FR-007 | Admin assigns an eligible existing multicab to a borrowing Driver. | Create a Driver and choose an eligible existing vehicle; submit; inspect owner and borrower records. | Existing vehicle is associated as borrowed without creating a duplicate or replacing its canonical owner; vehicle type/eligibility rules are enforced. | P1 | Pass |
| ST-USER-003 | SRS-ND-ADMIN-FR-001, SRS-ND-PROFILE-FR-006 | Invalid or duplicate account/vehicle values. | Attempt creation with malformed phone/email and duplicate phone/plate values. | Client/API validation rejects invalid data; no partial Driver or vehicle record is left behind. | P1 | Pass |
| ST-USER-004 | SRS-ND-ADMIN-FR-003 | Admin views Driver and associated vehicle. | Open a Driver's details/profile from Admin portal. | Correct Driver details and associated vehicle are shown; private fields belonging to another account are not exposed. | P2 | Pass |
| ST-USER-005 | SRS-ND-ADMIN-FR-003, FR-006 | Admin suspends and reactivates Driver. | Suspend a test Driver; confirm login denial; reactivate; sign in again. | Status transitions persist; suspension blocks access and reactivation restores access; each supported action creates its expected audit entry. | P1 | Pass |
| ST-USER-006 | SRS-ND-ADMIN-FR-006 | Admin edits license and vehicle regulatory fields. | Update license number/expiry and vehicle plate using Admin portal; try duplicate values. | Authorized edits persist and are audited; duplicates/invalid fields are rejected; unrelated personal details are unchanged. | P2 | Pass |
| ST-USER-007 | SRS-ND-PROFILE-FR-003, FR-006 | Driver edits personal details and verifies changed email. | Enter valid contact data; try a nonnumeric or wrong-length phone; change email and submit OTP. | Phone validation gives the specified feedback and prevents invalid submission. New email is saved only after correct OTP verification; cancellation/incorrect OTP leaves old email intact. | P1 | Pass |

### Recorded execution results — Driver account, profile, and vehicle management

| Test case | Actual result | Tester | Date | Status |
|---|---|---|---|---|
| ST-USER-001 | Pass — the reported result met the expected Driver and vehicle creation behavior. | Terminal Administrator | December 2, 2026 | Pass |
| ST-USER-002 | Pass — the reported result met the expected existing-vehicle assignment behavior. | Terminal Administrator | December 2, 2026 | Pass |
| ST-USER-003 | Pass — the reported invalid/duplicate input checks met the expected validation behavior. | Terminal Administrator | December 2, 2026 | Pass |
| ST-USER-004 | Pass — the reported Driver and vehicle details were displayed as expected. | Terminal Administrator | December 2, 2026 | Pass |
| ST-USER-005 | Pass — suspension and reactivation behavior matched the expected account-access and audit results (team-reported). | Developer | Approximately November 25, 2026 | Pass |
| ST-USER-006 | Pass — the reported Admin edits and field-validation checks matched the expected behavior. | Terminal Administrator | December 2, 2026 | Pass |
| ST-USER-007 | Pass — the reported Driver profile and email-verification flow matched the expected behavior. | Driver | December 2–3, 2026 | Pass |

### 4.3 Routes, terminals, and trip lifecycle

| ID | Traceability | Scenario and test data | Steps | Expected result | Priority | Status |
|---|---|---|---|---|---|---|
| ST-TRIP-001 | SRS-ND-ROUTE-FR-001, FR-002; SRS-ND-TRIP-FR-002 | Driver loads route choices. | Open trip-start flow with active and inactive routes in test data. | Only eligible active routes are selectable; route name, destination, direction, and available map geometry correspond to backend data. | P1 | Pass |
| ST-TRIP-002 | SRS-ND-TRIP-FR-003; SRS-ND-ROUTE-FR-003 | Outgoing trip starts immediately inside the terminal geofence. | Keep the Driver app foregrounded; obtain a fresh device location inside the configured terminal geofence; select an active route and start an outgoing trip without a dwell wait. | The backend accepts the fresh in-geofence location and creates one active outgoing trip for the authenticated Driver, associated vehicle, and selected route. | P1 | Pass |
| ST-TRIP-003 | SRS-ND-TRIP-FR-003 | Outgoing trip start outside the terminal geofence. | Obtain a fresh device location outside the configured terminal geofence and attempt to start an outgoing trip. | Start is rejected with an actionable reason; no trip record is created. | P1 | Pass |
| ST-TRIP-004 | SRS-ND-TRIP-FR-003 | Returning trip may start away from terminal. | Select returning and an active route while outside terminal geofence; start. | Trip starts without requiring terminal readiness and is stored as returning with direct Driver/vehicle/route identity. | P1 | Pass |
| ST-TRIP-005 | SRS-ND-TRIP-FR-004 | Prevent conflicting/invalid trip starts. | While a trip is active, try to start another; repeat with inactive route and unavailable vehicle. | Each invalid attempt is rejected; the existing trip remains unchanged and no duplicate active trip is created. | P1 | Pass |
| ST-TRIP-006 | SRS-ND-TRIP-FR-006, FR-008, FR-009 | GPS samples during active trip and ownership enforcement. | Start a trip; keep app foregrounded and moving; inspect trip samples; attempt a sample for another Driver's trip and after completion. | Valid fresh fixes are stored against the active owned trip at approximately five-second intervals when available. Unauthorized and completed-trip writes are rejected. | P1 | Pass |
| ST-TRIP-007 | SRS-ND-TRIP-FR-005, FR-007 | Complete trip and inspect trip history. | End the trip; open Trip Logs and its detail overlay. | Completion, arrival time, duration and available measurements are saved; the ordered GPS samples draw the recorded path. Missing samples are represented honestly, not as a fabricated path. | P1 | Pass |
| ST-TRIP-008 | SRS-ND-TRIP-FR-011; SRS-ND-NOTIF-FR-005 | Pause and resume without a commuter broadcast. | During active trip, pause; choose “Nothing's wrong”; resume trip. | Pause/resume timestamps are stored; no public delay notice is exposed; GPS logging continues where fresh fixes are available. | P1 | Pass |
| ST-TRIP-009 | SRS-ND-TRIP-FR-011; SRS-ND-NOTIF-FR-005 | Pause with broadcast reason and optional details. | Pause; choose each supported reason, including “Others” with details; enable broadcast; view Commuter live map; resume. | Pause reason/details and broadcast choice are stored. The matching route notice appears while active and follows the configured resume/expiry behavior; it is no longer presented as active after resumption. | P1 | Pass |
| ST-TRIP-010 | SRS-ND-REPORT-FR-001 to FR-003 | Driver Home daily metrics use completed trips for Manila date. | Complete known trips with known measured distance/speed on current day; view Home; repeat across date boundary or with no completed trips. | Each one-way completed trip counts once; distance and speed use available completed-trip measurements; current-day filtering uses Asia/Manila; empty values show zero/empty state without counting incomplete trips. | P2 | Pass |

### Recorded execution results — Routes, terminals, and trip lifecycle

| Test case | Actual result | Tester | Date | Status |
|---|---|---|---|---|
| ST-TRIP-001 | Pass — Driver route choices matched the expected active route data. | Driver | December 2–3, 2026 | Pass |
| ST-TRIP-002 | Pass — the outgoing trip started with a fresh location inside the terminal geofence, without a dwell wait. | Driver | December 2–3, 2026 | Pass |
| ST-TRIP-003 | Pass — an outgoing trip could not be started outside the terminal geofence. | Driver | December 2–3, 2026 | Pass |
| ST-TRIP-004 | Pass — a returning trip started away from the terminal as expected. | Driver | December 2–3, 2026 | Pass |
| ST-TRIP-005 | Pass — conflicting or invalid trip starts were rejected without replacing the active trip. | Driver | December 2–3, 2026 | Pass |
| ST-TRIP-006 | Pass — GPS sample and trip-ownership checks matched the expected behavior. | Driver | December 2–3, 2026 | Pass |
| ST-TRIP-007 | Pass — trip completion and trip-history behavior matched the expected result. | Driver | December 2–3, 2026 | Pass |
| ST-TRIP-008 | Pass — pause/resume without a broadcast matched the expected behavior. | Driver | December 2–3, 2026 | Pass |
| ST-TRIP-009 | Pass — the Driver broadcast appeared on the Commuter map for the matching route and cleared after the trip resumed. | Driver and Commuter | December 2–3, 2026 | Pass |
| ST-TRIP-010 | Pass — Driver Home daily metrics matched the expected completed-trip and date behavior. | Driver | December 2–3, 2026 | Pass |

### 4.4 Commuter live map and passenger queue

| ID | Traceability | Scenario and test data | Steps | Expected result | Priority | Status |
|---|---|---|---|---|---|---|
| ST-COMM-001 | SRS-ND-COMM-FR-001, FR-002, FR-003 | Commuter sees active routes, vehicles, and own location. | Open live map with location permission granted; compare route and vehicle data to backend; move device. | Active route/vehicle details match API data; location marker follows device GPS; human-readable address is shown when reverse geocoding succeeds; no Driver contact/account data is exposed. | P1 | Pass |
| ST-COMM-002 | SRS-ND-COMM-FR-004 | Geofence route prompt appears only inside terminal. | Test once inside and once outside configured terminal bounds. | Prompt appears inside the supported geofence; it does not appear outside. “No thanks” dismisses the prompt for the current terminal visit. | P1 | Pass |
| ST-COMM-003 | SRS-ND-COMM-FR-005, FR-008; SRS-ND-QUEUE-FR-001, FR-002 | Commuter confirms route and joins anonymous queue. | Inside geofence, select an active route and confirm; inspect API/database using test tooling. | One opaque session is created for selected route/terminal without personal identity; app shows processing then success and returns to live map. | P1 | Pass |
| ST-COMM-004 | SRS-ND-QUEUE-FR-003, FR-004; SRS-ND-COMM-FR-006 | Heartbeat, geofence exit, and stale session behavior. | Join queue; send heartbeats; leave geofence; separately allow a test session to become older than two minutes. | Valid heartbeats update last-seen; leaving deactivates the session; inactive/stale sessions are excluded from counts. Timeliness is bounded by foreground execution and refresh behavior. | P1 | Pass |
| ST-COMM-005 | SRS-ND-QUEUE-FR-005, FR-006 | Driver queue count follows commuter join/leave. | Connect Driver app and Commuter app; create and deactivate a queue session for the Driver's current route; interrupt WebSocket once. | Connected Driver receives count changes; REST polling/focus refresh recovers after interruption; API failure is shown as unavailable, not a false zero. | P1 | Pass |
| ST-COMM-006 | SRS-ND-COMM-FR-007 | Approaching vehicle cue. | With location permission, use a test vehicle whose fresh position approaches the commuter; then use stale/far vehicle data. | Wave/approach cue appears only when available current location and sufficiently fresh vehicle position satisfy the implementation's approach rule; stale/unrelated vehicle data does not create a false cue. | P2 | Pass |
| ST-COMM-007 | SRS-ND-COMM-FR-009; SRS-ND-NOTIF-FR-005 | Commuter sees a Driver delay broadcast. | Driver broadcasts a pause notice for a route; refresh or wait for map polling; resume trip. | Commuter sees the route-matched reason/details and pause state while valid; notice updates/ceases after resume or configured recency period. Unbroadcast pause is not public. | P1 | Pass |

### Recorded execution results — Commuter live map and passenger queue

| Test case | Actual result | Tester | Date | Status |
|---|---|---|---|---|
| ST-COMM-001 | Pass — active route/vehicle information and the Commuter location behavior matched the expected result. | Commuter | December 2–3, 2026 | Pass |
| ST-COMM-002 | Pass — the route prompt appeared inside the terminal geofence and was absent outside it. | Commuter | December 2–3, 2026 | Pass |
| ST-COMM-003 | Pass — the Commuter joined the selected route queue and received the expected confirmation. | Commuter | December 2–3, 2026 | Pass |
| ST-COMM-004 | Pass — queue heartbeat, geofence exit, and stale-session behavior matched the expected result. | Commuter | December 2–3, 2026 | Pass |
| ST-COMM-005 | Pass — Commuter join/leave changed the Driver queue count, and the count recovered after WebSocket interruption. | Driver and Commuter | December 2–3, 2026 | Pass |
| ST-COMM-006 | Pass — the approaching-vehicle cue matched the expected location/freshness behavior. | Commuter | December 2–3, 2026 | Pass |
| ST-COMM-007 | Pass — the Driver broadcast appeared on the Commuter map during the pause and cleared after resume. | Driver and Commuter | December 2–3, 2026 | Pass |

### Recorded execution results — Notifications, dashboard, and audit

| Test case | Actual result | Tester | Date | Status |
|---|---|---|---|---|
| ST-OPS-001 | Pass — the Driver notification and ownership behavior matched the expected result. | Driver | December 2–3, 2026 | Pass |
| ST-OPS-002 | Pass — Admin account/vehicle audit activity was available as expected. | Terminal Administrator | December 2, 2026 | Pass |
| ST-OPS-003 | Pass — the Driver trip appeared in Trip Logs and the Terminal Administrator account action appeared in Audit Logs. | Driver and Terminal Administrator | Driver: December 2–3, 2026; Admin: December 2, 2026 | Pass |
| ST-OPS-004 | Pass — the current Users, Audit Logs, and Account pages displayed the expected account/audit data. | Terminal Administrator | December 2, 2026 | Pass |

### 4.5 Notifications, dashboard, and audit

| ID | Traceability | Scenario and test data | Steps | Expected result | Priority | Status |
|---|---|---|---|---|---|---|
| ST-OPS-001 | SRS-ND-NOTIF-FR-001, FR-002 | Driver reads and marks own notification. | Create/receive a test notification; fetch it; mark it read; try to access another account's notification. | Owned notification appears and read state persists; cross-account access is denied; notification remains retrievable after reconnect if live delivery was missed. | P2 | Pass |
| ST-OPS-002 | SRS-ND-ADMIN-FR-004, FR-006; SRS-ND-AUD-FR-001, FR-004 | Admin reviews account/vehicle audit activity. | Create or update test account/vehicle, suspend/reactivate account; inspect audit page/API. | Supported actions include actor, action, target, and timestamp/context where implemented; audit access is restricted to authorized Admin. | P1 | Pass |
| ST-OPS-003 | SRS-ND-AUD-FR-002, FR-003 | Trip history is separate from audit history. | Start/end a test trip and generate one account action; inspect each history surface. | Trip and GPS data appear in trip history; account action appears in audit history; neither history is mislabeled as the other. | P2 | Pass |
| ST-OPS-004 | SRS-ND-ADMIN-FR-008; SRS-ND-AUD-FR-001 | Admin account-management and audit pages show current data. | Load Users, Audit Logs, and Account pages with known test records; compare displayed records to the Admin portal data. | Current account/audit data is displayed; pages respect Admin authorization and distinguish empty or unavailable states. | P2 | Pass |

### 4.6 Cross-cutting security and reliability checks

These cases verify observable safeguards. They do not assert unapproved numerical performance targets.

| ID | Traceability | Scenario and test data | Steps | Expected result | Priority | Status |
|---|---|---|---|---|---|---|
| ST-X-001 | SRS-ND-AUTH-FR-002; SRS-ND-ADMIN-FR-006; SRS-ND-AUD-FR-004 | API authorization boundaries. | With Driver credentials, request Admin-only account/audit/route-management endpoints; with one Driver token, request another Driver's profile/trip/notification. | Backend rejects unauthorized role/ownership requests; changing client UI or request parameters cannot grant access. | P1 | Pass |
| ST-X-002 | SRS-ND-TRIP-FR-006 to FR-009; SRS-ND-COMM-FR-006 | Temporary network loss during foreground use. | Interrupt network during trip GPS upload and during commuter heartbeat; restore network and inspect behavior. | App reports or recovers from connectivity failure without corrupting trip/queue state. Document missing GPS samples or delayed queue updates; do not expect durable replay because it is not implemented. | P2 | Not Run |
| ST-X-003 | SRS-ND-DATA-FR-001 to FR-005 | Referential integrity and duplicate submissions. | Submit invalid foreign keys/duplicate requests via authorized test API client; inspect persisted records. | Database/API constraints prevent orphan or duplicate-invalid records; a failed operation leaves no partial transaction. | P1 | Not Run |
| ST-X-004 | SRS-ND-NOTIF-FR-003, FR-004; SRS-ND-AUTH-FR-007 | Email/SMS provider unavailable. | In test environment, temporarily disable provider credentials or simulate provider error; perform an eligible account action. | Provider failure is handled without exposing secrets or undoing an already committed core account action; failure is observable through safe logs/client behavior and can be diagnosed. | P2 | Pass |

### Recorded execution results — Cross-cutting security and reliability checks

| Test case | Actual result | Tester | Date | Status |
|---|---|---|---|---|
| ST-X-001 | Pass — role-based access control rejected the unauthorized endpoint requests. | Developers | Not recorded | Pass |
| ST-X-004 | Pass — the developer-reported provider-failure test completed successfully. | Developer | Not recorded | Pass |
