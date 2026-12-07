# System Demonstration Plan

## 1. Purpose and scope

This plan guides the 15-minute live demonstration of the Smart Public Transport Tracking and Commuter Information System. It demonstrates the System Administrator’s driver and vehicle management, the Driver’s route trip and delay broadcast, and the Commuter’s live map and terminal queue flow. It also shows role access control and two input/authentication error responses.

The demonstration covers the current no-dispatch system and the five pilot routes: Albuera, Montebello, Puertobello, Sabang Bao, and Valencia. It does not demonstrate dispatcher, ticketing, reservation, incident-reporting, fare-payment, or passenger-capacity features. Test case IDs in the run sheet are traceability references only: *System Test Cases v1.0* marks its cases **Not Run**, so this live demonstration must not be reported as completed formal test evidence.

## 2. Demonstration environment

| Component | Demonstration environment |
|---|---|
| API | FastAPI Cloud: `https://backend-058249b5.fastapicloud.dev`; health check: `/health`. |
| Database | PostgreSQL hosted on Supabase, containing the current schema, terminal, and pilot route records. No database credentials appear in this plan. |
| System Administrator portal | React/Vite portal deployed on Railway. Portal URL: `https://ormoc-transport-app-production.up.railway.app/login`. |
| Driver and Commuter apps | EAS-installed mobile builds configured for the deployed API. Record each installed app version/build identifier from the device and EAS build history during the pre-demo check. |
| Demonstration location | Ormoc City Bus Terminal, within the configured terminal geofence. |
| Devices | Driver phone: Infinix X6528, Android 13. Commuter phone: iPhone 13, iOS 27.1.1. Administrator desktop: Kali Linux with Brave Browser 158.1.100.62. |
| Network | Administrator laptop: mobile hotspot for the web portal. Driver and Commuter phones: mobile data if available. Verify both connections before the demonstration; no separate backup network has been identified. |

## 3. Demo accounts and test data

- Use an active System Administrator account in the web portal and an active Driver account with an associated Multicab. Prepare a separate test Driver account for status changes so the trip account remains usable. The Admin workflow will create one additional Driver and vehicle during the demonstration.
- Commuters do not sign in or need an account. Their queue entry is an anonymous app-presence session, not a ticket, reservation, or verified passenger headcount.
- Before the demonstration, confirm that all five pilot routes and the terminal/geofence are present and active. Have the selected demo route and vehicle ready; avoid a pre-existing active trip on the Driver account.
- Credentials provided separately and not included in this document.
- **GPS source and location:** the Driver app obtains device location with Expo Location (`getCurrentPositionAsync` and `watchPositionAsync`) while the active trip screen is open. Use real device GPS and safe physical movement; no repository-supported simulated-location input was found. The demonstration location is Ormoc City Bus Terminal. The Commuter queue prompt and outgoing trip start require a fresh device location inside the configured terminal geofence; verify both devices are inside it during rehearsal.
- Keep the Driver trip screen in the foreground and internet available. Failed GPS uploads are not durably queued for replay, and the app does not guarantee tracking while backgrounded or the phone is locked.

## 4. Pre-demo checklist (30 minutes before)

- [ ] Open `https://backend-058249b5.fastapicloud.dev/health` and confirm the API responds.
- [ ] Open the Railway portal at its confirmed URL; verify sign-in and the Users, Audit Logs, and My Account pages.
- [ ] Confirm both EAS mobile builds use the deployed API URL; launch them once before the panel arrives. Record app versions/build identifiers from the installed apps and EAS build history.
- [ ] Confirm Driver and Commuter location permissions and device location services are enabled.
- [ ] Sign in to the demo accounts once; check any required first-password change and ensure the Driver trip account has no active trip.
- [ ] At Ormoc City Bus Terminal, confirm an active Driver/vehicle, the terminal/geofence, and the five active routes. Verify fresh GPS fixes from both phones fall inside the configured geofence; rehearse the Commuter queue prompt and outgoing trip start there.
- [ ] Confirm the Driver phone is Infinix X6528 running Android 13 and the Commuter phone is iPhone 13 running iOS 27.1.1. Charge devices; verify the laptop hotspot and mobile data on both phones. No separate backup network has been identified.
- [ ] Assign the project members to the presenter/operator roles in Section 6 and rehearse the handoffs.
- [ ] Test screen mirroring, audio if used, and a spare cable/adapter.
- [ ] Recorded demonstration video: None. Make the offline screenshots accessible as the visual fallback.
- [ ] Make offline evidence accessible from `Defense Docs/Evidence/Implemented UI Screenshots/` and the defect evidence under `Defense Docs/Evidence/Testing and Evaluation/`. Screenshots or an optional recorded video support a fallback but do not replace evidence of the working system.

## 5. Timed run sheet (15 minutes total)

| Time | Presenter | Step | Action | Expected result | Requirement/Test case ID |
|---|---|---|---|---|---|
| 0:00–0:30 (0:30) | Presenter / Administrator operator | Orient the panel | State the pilot scope, deployed components, roles, and that this is a pilot/prototype demonstration, not a production rollout. | Panel understands the live environment and the scope being demonstrated. | — |
| 0:30–1:15 (0:45) | Presenter / Administrator operator | Administrator sign-in | Sign in to the Railway System Administrator portal. Complete the initial password change only if the demo Admin account requires it. | Admin reaches the protected Users, Audit Logs, and account pages; any required first-use password change completes before access. | SRS-ND-AUTH-FR-001, SRS-ND-AUTH-FR-002; ST-AUTH-001 |
| 1:15–2:30 (1:15) | Presenter / Administrator operator | Create Driver and vehicle | Use the guided Users flow to create a test Driver and a Multicab vehicle; review and submit. | Driver and vehicle are linked, and the new account is marked for its initial password change. | SRS-ND-ADMIN-FR-001, SRS-ND-ADMIN-FR-002; ST-USER-001 |
| 2:30–3:15 (0:45) | Presenter / Administrator operator | Suspend/reactivate | Suspend and then reactivate the separate test Driver account. | Status changes persist; reactivation restores access. | SRS-ND-ADMIN-FR-003; ST-USER-005 |
| 3:15–4:00 (0:45) | Presenter / Administrator operator | Review audit record | Open Audit Logs and locate the account/vehicle action just performed. | A recorded administrative action is visible with its available actor, action, target, and time details. | SRS-ND-AUD-FR-001, SRS-ND-ADMIN-FR-004; ST-OPS-002 |
| 4:00–5:00 (1:00) | Driver app operator | Driver sign-in and vehicle | Sign in to the Driver app using the newly created account, complete its mandatory first password change, and open the profile/home view. | Protected Driver functions unlock after password change; the associated vehicle is displayed. | SRS-ND-AUTH-FR-001, SRS-ND-AUTH-FR-003; ST-AUTH-001, ST-AUTH-004 |
| 5:00–5:45 (0:45) | Driver app operator | Start a route trip | Select an active route and start an outgoing trip with a fresh GPS fix inside the terminal geofence. | One active trip starts with its route, driver, and vehicle. The backend checks the current location against the geofence. | SRS-ND-TRIP-FR-001, SRS-ND-TRIP-FR-002, SRS-ND-TRIP-FR-003; ST-TRIP-001, ST-TRIP-002 |
| 5:45–6:30 (0:45) | Driver app operator | Show GPS tracking | Keep the trip screen foregrounded and move the device safely; show the Commuter marker update after refresh. | Fresh device fixes are sent to the API while available; the live map reflects received vehicle position. | SRS-ND-TRIP-FR-006, SRS-ND-COMM-FR-002; ST-TRIP-006, ST-COMM-001 |
| 6:30–8:00 (1:30) | Driver app operator | Pause with delay notice | Pause the trip, choose a supported reason, and submit the broadcast. Leave the trip paused for the Commuter step. | The pause and broadcast choice are saved; the trip is paused and its route-matched notice is available to Commuters. | SRS-ND-TRIP-FR-011, SRS-ND-NOTIF-FR-005; ST-TRIP-009 |
| 8:00–9:00 (1:00) | Commuter app operator | Open Commuter live map | Open the Commuter app without signing in; show the active vehicle, route information, and ETA. State that the current deployment uses the distance/speed fallback, not a trained ETA model. | Live vehicle/route data appears. An ETA is shown only if the API can calculate one from available GPS and route data; its source is described accurately. | SRS-ND-COMM-FR-001, SRS-ND-COMM-FR-002, SRS-ND-COMM-FR-009, SRS-ND-TRIP-FR-010, SRS-NFR-ACC-ETA-001; no dedicated ETA test case in STC v1.0 |
| 9:00–10:15 (1:15) | Commuter app operator | View notice and resume | Show the pause reason on the relevant vehicle/route. Have the Driver resume and wait for the Commuter refresh. | The notice appears while the broadcast is active and clears from the Commuter map after the Driver resumes and the map refreshes. | SRS-ND-COMM-FR-009, SRS-ND-NOTIF-FR-005; ST-COMM-007 |
| 10:15–11:30 (1:15) | Commuter app operator | Terminal prompt and queue | While the Commuter device is within the terminal geofence, show the route prompt, select a route, confirm joining, and show the confirmation. | The prompt is geofence-gated and the anonymous queue session is created. BUG-001 remains open; do not claim the Driver queue count is correct unless independently verified before the defense. | SRS-ND-COMM-FR-004, SRS-ND-COMM-FR-005, SRS-ND-QUEUE-FR-001, SRS-ND-QUEUE-FR-002; ST-COMM-002, ST-COMM-003 |
| 11:30–12:00 (0:30) | Driver app operator | Complete the trip | End the demo trip and show its completion state. | Trip is marked complete and becomes available in Driver Trip Logs. | SRS-ND-TRIP-FR-005, SRS-ND-DRIVER-FR-005; ST-TRIP-007 |
| 12:00–13:00 (1:00) | Presenter / Administrator operator | Demonstrate access control | Attempt to sign in to the Admin portal with the Driver test account. | Role mismatch is denied and does not grant Admin access or reveal protected Admin pages. | SRS-ND-AUTH-FR-002, SRS-ND-ADMIN-FR-006; ST-X-001 |
| 13:00–14:00 (1:00) | Presenter / Administrator operator | Show two error cases | Submit an incorrect password for the correct portal, then try a duplicate vehicle plate in the Admin flow. | Login is rejected with an error; duplicate plate is rejected with a validation/API error and no duplicate vehicle is created. | SRS-ND-AUTH-FR-002, SRS-ND-ADMIN-FR-001, SRS-ND-PROFILE-FR-006; ST-AUTH-002, ST-USER-003 |
| 14:00–15:00 (1:00) | Presenter / Administrator operator | Disclose limitations and hand off | State the ETA fallback, pilot status, known open defects, and any flow that required fallback evidence. Hand off to panel Q&A. | No unimplemented feature or unrun test is represented as complete; panel receives a clear transition to questions. | — |

**Timing check:** 0:30 + 0:45 + 1:15 + 0:45 + 0:45 + 1:00 + 0:45 + 0:45 + 1:30 + 1:00 + 1:15 + 1:15 + 0:30 + 1:00 + 1:00 = **15:00**.

## 6. Roles and responsibilities

| Role | Assignment |
|---|---|
| Presenter / Administrator operator | Assign from the project team — narrates the scope, operates the web portal, demonstrates account actions, access control, and error handling. |
| Driver app operator | Assign from the project team — signs in, starts and manages the trip, supplies real device GPS, and demonstrates pause/resume/completion. |
| Commuter app operator | Assign from the project team — opens the map, checks route/vehicle/ETA/delay information, and joins the terminal queue. |
| Timekeeper | Assign from the project team — tracks the run sheet and gives quiet time cues. |
| Screen-mirroring / contingency operator | Assign from the project team — manages display, hotspot, and screenshot/optional video fallback. This role may be combined with the timekeeper if the team has fewer members. |

## 7. Contingency plan

| Failure | Immediate action | Fallback |
|---|---|---|
| No internet | Switch to mobile data on the Driver and Commuter phones if available; confirm API health and retry once. | Use the offline screenshots in `Defense Docs/Evidence/Implemented UI Screenshots/`. No recorded demonstration video is available. State that fallback evidence does not replace evidence of a working system. |
| API unavailable | Check `/health` and avoid repeated destructive submissions. | Use offline screenshots; no recorded demonstration video is available. Identify the affected API workflow and do not claim a live success. |
| GPS not updating | Confirm permission, location services, foreground trip screen, and data; allow a fresh fix. | Use offline GPS/live-map screenshots and explain that failed pings are not queued for replay. Do not present a stale marker as live. |
| App crash | Relaunch the installed build once and return to the last safe screen. | Use offline screenshots; no recorded workflow video is available. State which live step was unavailable. |
| Projector or mirroring failure | Check cable/display selection and retry mirroring once. | Present on the physical devices to the panel; use offline screenshots if display recovery remains unavailable. |
| Commuter prompt absent | Verify the Commuter device is within the terminal geofence and has location permission/fresh GPS. | Show the existing route-prompt screenshot; no recorded flow video is available. Disclose that the live geofence condition was not met. |
| Delay notice persists after resume | Wait for the normal Commuter refresh; if the notice persists, capture it and reopen BUG-005. | Show offline evidence; no recorded pause/resume video is available. If the stale notice reappears, disclose that BUG-005 needs further investigation. |
| ETA unavailable | Check that the trip has a fresh fix and supported route geometry. | State that ETA is unavailable under the current inputs; do not invent an ETA. Explain that the current source uses distance/speed fallback when an estimate can be calculated. |

Offline screenshots are contingency aids only. They do not replace evidence that the deployed system works.

## 8. Disclosure of limitations and feedback

### Implementation and deployment status

- The manuscript describes a controlled pilot/prototype evaluation; full-scale production deployment at the Ormoc City Public Terminal was outside the approved study scope. The API, Railway portal, Supabase database, and EAS apps are deployed components, but the defense should describe the system as a pilot, not a production public service.
- No trained ETA model artifact is present at the repository’s default `ai_ml/models/eta_model.joblib` path. The backend falls back to distance/speed when the model or runtime is unavailable. Before presenting, inspect the deployed FastAPI Cloud `ETA_MODEL_PATH` configuration and confirm the ETA response source from the deployed API; if that cannot be verified, describe the shown ETA as the distance/speed fallback, not a trained-model prediction.
- GPS capture is foreground-based. The app does not guarantee tracking while backgrounded or locked, and failed GPS uploads are not buffered for automatic replay.
- The Commuter queue represents active anonymous app sessions, not a verified passenger headcount. The queue flow is geofence-gated.
- Fare information, passenger-capacity indicators, full production-scale deployment, and the removed dispatch/ticketing/incident-reporting features are outside the current implemented scope.
- The README notes that the supplied Montebello LineString endpoint differs from the configured destination coordinate. The route seed intentionally retains both supplied values; the map geometry endpoint and destination marker may therefore not coincide exactly.
- All test cases in *System Test Cases v1.0* are marked **Not Run**. Their IDs in this plan identify traceability only, not passed results.

### Open defects

The current defect log records these defects as open. BUG-003 has a visual retest pass recorded; its build and resolution details remain unrecorded:

| Defect | Logged issue | Status in defect log |
|---|---|---|
| BUG-001 | Driver passenger queue count does not update after a Commuter joins. | Open — fix and retest not recorded. |
| BUG-003 | Commuter live-map request has Expo NativeRequest type-cast / released-object errors. | Open — visual retest passed; fix/build details not recorded. |

### Stakeholder feedback (Manuscript Table 4.8)

Feedback from Commuters, Drivers, and the terminal administrator was generally positive. Respondents valued live GPS tracking and ETA information for reducing uncertainty and supporting travel planning, while some raised vehicle-tracking reliability concerns that led the team to review GPS synchronization and map updates. Suggestions included fare and passenger-capacity information; the terminal administrator recommended cooperative involvement in driver and vehicle registration/verification. The manuscript presents these suggestions as future enhancements.

## 9. Success criteria

- [ ] The Administrator creates and manages a Driver/vehicle, changes account status, and finds the action in Audit Logs.
- [ ] The Driver signs in, views the associated vehicle, starts a route trip, supplies foreground GPS, broadcasts a pause notice, resumes, and completes the trip.
- [ ] The Commuter opens the map without signing in, sees available vehicle/route information and the correctly described ETA source, sees the delay notice, and completes the geofence queue flow when the live location permits.
- [ ] A role-mismatched access attempt and two real error cases are shown without exposing credentials or secrets.
- [ ] Open defects, pilot status, unavailable capabilities, and any fallback use are disclosed honestly.
- [ ] The complete timed run sheet is rehearsed within 15 minutes; formal system test results remain separately documented.

## 10. Rehearsal log

| Date | Duration | Issues found | Fixes / follow-up |
|---|---|---|---|
|  |  |  |  |
|  |  |  |  |
|  |  |  |  |
