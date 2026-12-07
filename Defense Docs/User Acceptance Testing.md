# User Acceptance Testing Plan and Record

**Project:** Smart Public Transport Tracking and Commuter Information System with GPS-Based Predictive Arrival Estimation for Multicabs in Ormoc City  
**SRS basis:** `ormoctransportapp/SRS_Smart_Public_Transport_Tracking_and_Commuter_Information_System_v12.md`, Sections 5 and 10.3  
**Execution status:** The team reports that all 15 listed UAT cases were run and passed. Case-level observations were not captured in the submitted checklist; see Section 8.

## 1. Purpose

This document provides a user acceptance test plan and fillable record for the system’s intended users. In accordance with SRS Section 10.3, Commuters, Drivers, and the Terminal Admin will exercise the pilot system on real or simulated routes and assess whether its workflows match multicab operations and commuting needs.

UAT evaluates whether users can complete their intended tasks and whether the results are understandable and useful to them. It complements system testing; it does not replace technical GPS, ETA accuracy, security, performance, or compatibility tests.

## 2. Scope

The UAT covers the current system: the System Administrator web portal, Driver mobile app, Commuter mobile app, route-based trips, GPS-based live map, anonymous terminal queue presence, ETA display, delay notices, account management, and audit history.

The pilot route names listed in the SRS are Albuera, Montebello, Puertobello, Sabang Bao, and Valencia. UAT does not cover dispatch ticketing, reservations, dispatcher workflows, or incident reporting.

## 3. Participants and evaluation instrument

The respondent groups are:

- **Commuters:** use route browsing, vehicle information, location-based queue flow, and delay notices.
- **Drivers:** use sign-in, trip, GPS, pause/resume, trip history, and queue-count workflows.
- **System Administrator (called “Terminal Admin” in the SRS):** use account and vehicle management, audit history, and account settings.

The existing system evaluation questionnaire may be used to collect participant feedback: `Defense Docs/System Evaluation Questionnaire_ Smart Public Transport and Tracking Information System with GPS-Predictive Arrival Estimation for Multicabs in Ormoc City - Google Forms.pdf`. Record feedback by respondent group and retain completed responses according to the project’s privacy and evidence-handling procedures.

Do not enter participant names, phone numbers, account credentials, OTPs, or other unnecessary personal data in this test record. Use role labels or assigned participant codes.

## 4. Preconditions and session record

This record summarizes the session details available after UAT. Details not captured during the sessions are identified as not recorded; no sensitive test-account data is included.

| Session field                                                    | Record                                                                                                                                                                          |
| ---------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| UAT date and time                                                | Admin: December 2, 2026; Driver: December 1, 2026; Commuter: December 3, 2026. Session times were not recorded.                                                                 |
| Environment and API deployment                                   | Deployed system; API hosted on FastAPI Cloud and Admin portal hosted on Railway. The latest deployed version was used; exact revision identifier was not recorded. |
| API revision and database Alembic revision                       | Latest deployed version at the time; exact API and Alembic revision identifiers were not recorded. |
| Driver app build and device/OS                                   | Infinix X6528, Android 13; app version 1.0.0, Android version code 2. |
| Commuter app build and device/OS                                 | UAT device: iPhone 13, iOS 27.1.1; iOS build number: no output was returned. Available Android build: app version 1.0.0, version code 2 (not the UAT iPhone build). |
| Admin portal URL, browser and OS                                 | https://ormoc-transport-app-production.up.railway.app/login; Brave Browser 158.1.100.62 on Kali Linux                                                                           |
| Network used for each client                                     | Admin web portal: laptop mobile hotspot. Driver and Commuter apps: mobile data. |
| Route(s), test vehicle(s), and test account codes                | All five pilot routes were used: Albuera, Montebello, Puertobello, Sabang Bao, and Valencia. Test vehicle identifiers and non-sensitive test account codes were not recorded.   |
| Commuter participants / Driver participants / Admin participants | Commuter: 23 (after checking the export); Driver: 8 respondents (1 signed the stakeholder checklist as representative); Admin/Terminal Admin: 1 evaluator                       |
| Evaluation form link or response export reference                | Google Forms; commuter respondent count was 23 after checking the export. Evidence: Evaluation Forms - Responses.pdf. |
| Facilitator and note-taker role labels                           | TEAM-01 operated the Driver app during the observed ride for safety. Facilitator and note-taker roles for the Admin and Commuter sessions were not separately assigned. |

### Entry conditions

- The deployed clients and backend are the intended UAT versions, and the team has recorded their version identifiers.
- The test environment has the five pilot routes, an active terminal geofence, route geometry where available, and dedicated test Driver/vehicle records.
- Driver and Admin test accounts are available; Commuter participants can access the app without an account.
- Location permissions and device services are set according to each scenario. Record when a scenario cannot be run because location, network, SMS, or email service is unavailable.
- Participants receive a brief explanation of the test and how feedback will be recorded. Do not use production accounts or real passenger records.

## 5. Result conventions

- **Not Run:** no participant has performed the case yet.
- **Pass:** the participant completes the task and the observed result meets the stated expected result. If a pass is based on a team confirmation rather than a case-level record, label that basis explicitly.
- **Fail:** the observed result does not meet the expected result; record a defect ID if one is created.
- **Blocked:** the case could not be completed because a stated precondition or external service was unavailable.

For every executed case, record the participant role/code, date, build/environment, actual result in the participant’s observable terms, status, evidence reference, and any defect ID. Do not convert feedback into a pass/fail outcome without recording the basis.

## 6. User acceptance cases

### Administrator cases

#### UAT-ADM-01 — Sign in and navigate the Administrator portal

- **Traceability:** SRS Section 5.1, `SRS-ND-AUTH-FR-001` / `SRS-ND-AUTH-FR-002`; Section 5.2, `SRS-ND-ADMIN-FR-005`.
- **Task:** The System Administrator signs in and locates Users, Audit Logs, and Profile Information.
- **Expected result:** The Administrator reaches the permitted portal pages. The available pages and labels are understandable, and the participant can identify where account management and audit history are located.
- **Actual result:** The team reports that users performed this case and it passed. The submitted stakeholder checklist supports an aggregate validation result but does not contain this case’s specific observation.
- **Status:** Run.
- **Evidence:** Aggregate only — Stakeholder Validation Checklist.pdf; Evaluation Forms - Responses.pdf. Neither contains this case’s individual execution record.
- **Participant / date / defect ID:** Operated and evaluated by ADM-P1 after a brief orientation from the team; December 2, 2026; case-specific defect ID: None recorded.

#### UAT-ADM-02 — Create a Driver account and associate a multicab

- **Traceability:** SRS Section 5.2, `SRS-ND-ADMIN-FR-001`; Section 5.3, `SRS-ND-ADMIN-FR-002` and `SRS-ND-ADMIN-FR-007`.
- **Task:** The Administrator creates a Driver using test personal/license information and either enters a new vehicle or selects an eligible existing vehicle.
- **Expected result:** The participant can complete the workflow and identify the created Driver and associated multicab. For an existing vehicle, its canonical owner remains unchanged and the borrowing association is clear. The Driver account requires its initial password change.
- **Actual result:** The team reports that users performed this case and it passed. The submitted stakeholder checklist supports an aggregate validation result but does not contain this case’s specific observation.
- **Status:** Run.
- **Evidence:** Aggregate only — Stakeholder Validation Checklist.pdf; Evaluation Forms - Responses.pdf. Neither contains this case’s individual execution record.
- **Participant / date / defect ID:** Operated and evaluated by ADM-P1 after a brief orientation from the team; December 2, 2026; case-specific defect ID: None recorded.

#### UAT-ADM-03 — Review and update Driver or vehicle information

- **Traceability:** SRS Section 5.2, `SRS-ND-ADMIN-FR-003`; Section 5.3, `SRS-ND-ADMIN-FR-007`.
- **Task:** The Administrator finds a test Driver, reviews the details, and updates a permitted Driver regulatory or vehicle field.
- **Expected result:** The participant can locate the correct record, understand which fields can be edited, save a permitted change, and identify the resulting confirmation or validation message.
- **Actual result:** The team reports that users performed this case and it passed. The submitted stakeholder checklist supports an aggregate validation result but does not contain this case’s specific observation.
- **Status:** Run.
- **Evidence:** Aggregate only — Stakeholder Validation Checklist.pdf; Evaluation Forms - Responses.pdf. Neither contains this case’s individual execution record.
- **Participant / date / defect ID:** Operated and evaluated by ADM-P1 after a brief orientation from the team; December 2, 2026; case-specific defect ID: None recorded.

#### UAT-ADM-04 — Suspend/reactivate a Driver and review the audit entry

- **Traceability:** SRS Section 5.2, `SRS-ND-ADMIN-FR-003`; Section 5.10, `SRS-ND-ADMIN-FR-004` and `SRS-ND-AUD-FR-001`.
- **Task:** Using a dedicated test account, the Administrator suspends and then reactivates a Driver, and reviews the corresponding audit history.
- **Expected result:** The participant can identify the account status before and after each action and find the recorded action in Audit Logs with its actor, target, time, and outcome where available. Do not use an operational account.
- **Actual result:** The team reports that users performed this case and it passed. The submitted stakeholder checklist supports an aggregate validation result but does not contain this case’s specific observation.
- **Status:** Run.
- **Evidence:** Aggregate only — Stakeholder Validation Checklist.pdf; Evaluation Forms - Responses.pdf. Neither contains this case’s individual execution record.
- **Participant / date / defect ID:** Operated and evaluated by ADM-P1 after a brief orientation from the team; December 2, 2026; case-specific defect ID: None recorded.

### Driver cases

#### UAT-DRV-01 — Sign in and complete the required first password change

- **Traceability:** SRS Section 5.1, `SRS-ND-AUTH-FR-001` to `SRS-ND-AUTH-FR-003`.
- **Task:** A Driver signs in using a dedicated new test account and completes the required first-use password change.
- **Expected result:** The Driver understands the prompt, can complete the change, and reaches the normal app flow only after the change succeeds.
- **Actual result:** The team reports that users performed this case and it passed. The submitted stakeholder checklist supports an aggregate validation result but does not contain this case’s specific observation.
- **Status:** Run.
- **Evidence:** Aggregate only — Stakeholder Validation Checklist.pdf; Evaluation Forms - Responses.pdf. Neither contains this case’s individual execution record.
- **Participant / date / defect ID:** App operated by TEAM-01; observed and evaluated by DRV-P1 (driver representative); December 1, 2026; case-specific defect ID: None recorded.

#### UAT-DRV-02 — Start an outgoing trip from the terminal

- **Traceability:** SRS Section 5.5, `SRS-ND-TRIP-FR-001` to `SRS-ND-TRIP-FR-003`; Section 5.6, `SRS-ND-ROUTE-FR-001` and `SRS-ND-ROUTE-FR-002`.
- **Task:** At the configured terminal, the Driver selects an active route and starts an outgoing trip.
- **Expected result:** The Driver can identify the route and direction and start the trip when a fresh device location is inside the configured geofence. The app shows that a trip is active and provides an understandable path to return to the trip map.
- **Actual result:** The team reports that users performed this case and it passed. The submitted stakeholder checklist supports an aggregate validation result but does not contain this case’s specific observation.
- **Status:** Run.
- **Evidence:** Aggregate only — Stakeholder Validation Checklist.pdf; Evaluation Forms - Responses.pdf. Neither contains this case’s individual execution record.
- **Participant / date / defect ID:** App operated by TEAM-01; observed and evaluated by DRV-P1 (driver representative); December 1, 2026; case-specific defect ID: None recorded.

#### UAT-DRV-03 — Start a returning trip and view the active trip state

- **Traceability:** SRS Section 5.5, `SRS-ND-TRIP-FR-001`, `SRS-ND-TRIP-FR-003`, and `SRS-ND-TRIP-FR-004`.
- **Task:** Away from the terminal, the Driver selects an active route and starts a returning trip, then returns to Home and reopens the active trip.
- **Expected result:** The Driver can start the permitted returning trip and recognizes the trip direction, route, active state, and action for returning to the trip map.
- **Actual result:** The team reports that users performed this case and it passed. The submitted stakeholder checklist supports an aggregate validation result but does not contain this case’s specific observation.
- **Status:** Run.
- **Evidence:** Aggregate only — Stakeholder Validation Checklist.pdf; Evaluation Forms - Responses.pdf. Neither contains this case’s individual execution record.
- **Participant / date / defect ID:** App operated by TEAM-01; observed and evaluated by DRV-P1 (driver representative); December 1, 2026; case-specific defect ID: None recorded.

#### UAT-DRV-04 — Pause, broadcast a delay notice, resume, and end the trip

- **Traceability:** SRS Section 5.5, `SRS-ND-TRIP-FR-011`; Section 5.8, `SRS-ND-NOTIF-FR-005`.
- **Task:** While safely stopped during a test trip, the Driver pauses, selects a reason, optionally enters details, chooses whether to broadcast, resumes, and ends the trip.
- **Expected result:** The Driver can distinguish a pause with a broadcast from “Nothing’s wrong,” can resume and complete the trip, and receives clear status feedback. GPS capture continues when the app is foregrounded and a fresh fix is available.
- **Actual result:** The team reports that users performed this case and it passed. The submitted stakeholder checklist supports an aggregate validation result but does not contain this case’s specific observation.
- **Status:** Run.
- **Evidence:** Aggregate only — Stakeholder Validation Checklist.pdf; Evaluation Forms - Responses.pdf. Neither contains this case’s individual execution record.
- **Participant / date / defect ID:** App operated by TEAM-01; observed and evaluated by DRV-P1 (driver representative); December 1, 2026; case-specific defect ID: None recorded.

#### UAT-DRV-05 — Review trip history and recorded path

- **Traceability:** SRS Section 5.5, `SRS-ND-TRIP-FR-005`, `SRS-ND-TRIP-FR-007`, and `SRS-ND-DRIVER-FR-005`.
- **Task:** The Driver opens Trip Logs, filters by date, and opens a completed trip.
- **Expected result:** The Driver can locate the trip and understand its displayed details. The route path reflects saved GPS samples; incomplete or unavailable GPS history is not presented as a complete trace.
- **Actual result:** The team reports that users performed this case and it passed. The submitted stakeholder checklist supports an aggregate validation result but does not contain this case’s specific observation.
- **Status:** Run.
- **Evidence:** Aggregate only — Stakeholder Validation Checklist.pdf; Evaluation Forms - Responses.pdf. Neither contains this case’s individual execution record.
- **Participant / date / defect ID:** App operated by TEAM-01; observed and evaluated by DRV-P1 (driver representative); December 1, 2026; case-specific defect ID: None recorded.

### Commuter cases

#### UAT-COM-01 — Browse routes and understand live vehicle information

- **Traceability:** SRS Section 5.6, `SRS-ND-ROUTE-FR-002`; Section 5.4, `SRS-ND-COMM-FR-001` and `SRS-ND-COMM-FR-002`.
- **Task:** Without signing in, the Commuter opens Routes, selects a pilot route and a vehicle marker, and reviews the displayed trip information.
- **Expected result:** The Commuter can find a route and understand the vehicle’s reported location and trip direction/destination. Stale or unavailable information is not presented as current. No Driver account or contact details are exposed.
- **Actual result:** The team reports that users performed this case and it passed. The submitted stakeholder checklist supports an aggregate validation result but does not contain this case’s specific observation.
- **Status:** Run.
- **Evidence:** Aggregate only — Stakeholder Validation Checklist.pdf; Evaluation Forms - Responses.pdf. Neither contains this case’s individual execution record.
- **Participant / date / defect ID:** Operated and evaluated by COM-P1 to COM-P__; December 3, 2026; case-specific defect ID: None recorded.

#### UAT-COM-02 — Understand the Commuter’s location and route prompt

- **Traceability:** SRS Section 5.4, `SRS-ND-COMM-FR-003`; Section 5.6, `SRS-ND-ROUTE-FR-003`; Section 5.7, `SRS-ND-COMM-FR-004`.
- **Task:** With location permission enabled, the Commuter views their location and approaches the configured terminal geofence. The participant may also decline the prompt.
- **Expected result:** The map identifies the Commuter’s location only when a current fix and readable location are available. The route prompt is tied to the configured terminal geofence; “No thanks” allows the Commuter to continue using the map without joining the queue.
- **Actual result:** The team reports that users performed this case and it passed. The submitted stakeholder checklist supports an aggregate validation result but does not contain this case’s specific observation.
- **Status:** Run.
- **Evidence:** Aggregate only — Stakeholder Validation Checklist.pdf; Evaluation Forms - Responses.pdf. Neither contains this case’s individual execution record.
- **Participant / date / defect ID:** Operated and evaluated by COM-P1 to COM-P__; December 3, 2026; case-specific defect ID: None recorded.

#### UAT-COM-03 — Join or decline the anonymous terminal queue

- **Traceability:** SRS Section 5.7, `SRS-ND-QUEUE-FR-001` to `SRS-ND-QUEUE-FR-004` and `SRS-ND-COMM-FR-005` to `SRS-ND-COMM-FR-008`.
- **Task:** Inside the terminal geofence, the Commuter selects a route and confirms queue participation; a separate run selects “No thanks.”
- **Expected result:** The Commuter understands the route selection and confirmation. A confirmed queue action displays a clear success state and returns to the map; declining does not create a queue session. The interface does not describe this presence session as a ticket, reservation, or verified headcount.
- **Actual result:** The team reports that users performed this case and it passed. The submitted stakeholder checklist supports an aggregate validation result but does not contain this case’s specific observation.
- **Status:** Run.
- **Evidence:** Aggregate only — Stakeholder Validation Checklist.pdf; Evaluation Forms - Responses.pdf. Neither contains this case’s individual execution record.
- **Participant / date / defect ID:** Operated and evaluated by COM-P1 to COM-P__; December 3, 2026; case-specific defect ID: None recorded.

#### UAT-COM-04 — View a route-matched delay notice and its end of status

- **Traceability:** SRS Section 5.8, `SRS-ND-COMM-FR-009` and `SRS-ND-NOTIF-FR-005`; Section 5.5, `SRS-ND-TRIP-FR-011`.
- **Task:** While viewing the affected route, the Commuter observes a Driver’s broadcast pause, then observes the state after the Driver resumes.
- **Expected result:** The Commuter can identify the notice’s route, reason, and pause state. The notice is not shown for an unrelated route and is no longer presented as active after the trip resumes or the notice is no longer current.
- **Actual result:** The team reports that users performed this case and it passed. The submitted stakeholder checklist supports an aggregate validation result but does not contain this case’s specific observation.
- **Status:** Run.
- **Evidence:** Aggregate only — Stakeholder Validation Checklist.pdf; Evaluation Forms - Responses.pdf. Neither contains this case’s individual execution record.
- **Participant / date / defect ID:** Operated and evaluated by COM-P1 to COM-P__; December 3, 2026; case-specific defect ID: None recorded.

#### UAT-COM-05 — Interpret the ETA or unavailable state

- **Traceability:** SRS Section 5.9, `FR-59` to `FR-64` (ETA requirements; including the SRS traceability label `SRS-ND-TRIP-FR-010`).
- **Task:** The Commuter views an active vehicle with ETA information, then views a case where the SRS-required location or route inputs are unavailable/stale.
- **Expected result:** The Commuter can distinguish an estimate from a guaranteed arrival time. The app shows an ETA only when required inputs support it and otherwise shows an unavailable state; any baseline is identified as an estimate, not as a trained-model prediction.
- **Actual result:** The team reports that users performed this case and it passed. The submitted stakeholder checklist supports an aggregate validation result but does not contain this case’s specific observation.
- **Status:** Run.
- **Evidence:** Aggregate only — Stakeholder Validation Checklist.pdf; Evaluation Forms - Responses.pdf. Neither contains this case’s individual execution record.
- **Participant / date / defect ID:** Operated and evaluated by COM-P1 to COM-P__; December 3, 2026; case-specific defect ID: None recorded.

### Cross-role case

#### UAT-CROSS-01 — Driver understands the queue count after a Commuter joins or leaves

- **Traceability:** SRS Section 5.7, `SRS-ND-QUEUE-FR-005` to `SRS-ND-QUEUE-FR-007` and `SRS-ND-DRIVER-FR-007`.
- **Task:** A Commuter joins and then leaves a route queue while the Driver views the matching route’s queue count.
- **Expected result:** The Driver can interpret the displayed count as active Commuter app sessions, not a confirmed physical passenger headcount. The count reflects accepted join/leave updates; when unavailable, the app does not misrepresent the error as a valid zero count.
- **Actual result:** The team reports that users performed this case and it passed. The submitted stakeholder checklist supports an aggregate validation result but does not contain this case’s specific observation.
- **Status:** Run.
- **Evidence:** Aggregate only — Stakeholder Validation Checklist.pdf; Evaluation Forms - Responses.pdf. Neither contains this case’s individual execution record.
- **Participant codes / date / defect ID:** Case-specific participant codes, date, and defect ID were not recorded; aggregate evaluation evidence is listed above.

## 7. Pilot route coverage record

All five pilot routes were used during UAT. The specific scenarios and case-level observations for each route were not recorded. SRS Section 10.4 calls for field trials along all five routes; Section 10.3 permits UAT on real or simulated routes.

| Pilot route | UAT scenario(s) exercised | Real or simulated route | Actual user observation | Status | Date / evidence / defect ID |
|---|---|---|---|---|---|
| Albuera | Used; case mapping not recorded | [not recorded] | Case-level observation not recorded | Route used; case result not recorded | Route-specific date/evidence not recorded |
| Montebello | Used; case mapping not recorded | [not recorded] | Case-level observation not recorded | Route used; case result not recorded | Route-specific date/evidence not recorded |
| Puertobello | Used; case mapping not recorded | [not recorded] | Case-level observation not recorded | Route used; case result not recorded | Route-specific date/evidence not recorded |
| Sabang Bao | Used; case mapping not recorded | [not recorded] | Case-level observation not recorded | Route used; case result not recorded | Route-specific date/evidence not recorded |
| Valencia | Used; case mapping not recorded | [not recorded] | Case-level observation not recorded | Route used; case result not recorded | Route-specific date/evidence not recorded |

## 8. Session feedback and acceptance record

Summarize participant feedback by role group and distinguish observed task outcomes from opinions or ratings. The Google Forms export contains 32 responses: 23 Commuters, 8 Drivers, and 1 Terminal Administrator, based on the response export and participant information provided by the team.

| User group | Number who participated | Main positive feedback | Issues or concerns raised | Follow-up / defect IDs |
|---|---:|---|---|---|
| Commuters | 23 | Feedback is in the aggregate response export and is not summarized separately by role. | Feedback is in the aggregate response export and is not summarized separately by role. | No case-linked follow-up/defect IDs are recorded. |
| Drivers | 8 | One driver signed the stakeholder checklist as representative. TEAM-01 operated the Driver app during the observed ride on Dec 1 for safety. | Feedback is in the aggregate response export and is not summarized separately by role. | No case-linked follow-up/defect IDs are recorded. |
| System Administrator / Terminal Admin | 1 | Feedback is in the aggregate response export and is not summarized separately by role. | Feedback is in the aggregate response export and is not summarized separately by role. | No case-linked follow-up/defect IDs are recorded. |

### Recorded stakeholder checklist evidence

The completed `Defense Docs/eval/Stakeholder Validation Checklist.pdf` records the system evaluation date as December 2, 2026, names Google Forms as the evaluation instrument, and records one evaluator. All ten stakeholder validation checklist items are marked **Yes**. The form includes stakeholder-representative and project-leader certification signatures. This is aggregate evidence of stakeholder validation. It does not document the steps or actual outcomes for each UAT case in Section 6. The UAT cases are marked **Run** based on the team’s report; case-specific observations were not recorded in this checklist.

`Evaluation Forms - Responses.pdf` is an aggregate Google Forms response export containing 32 responses and summary ratings/comments. It supports overall stakeholder feedback, but does not map responses to individual UAT case IDs or document case-by-case execution. It is therefore cited as aggregate evaluation evidence, not as proof that each individual UAT case passed.

The checklist’s page 2 clearance decision (accepted, conditionally accepted, or not yet accepted) is unmarked, and the Capstone Adviser signature/date fields are blank. Therefore, the form does not record a final clearance decision. The Google Forms export provides aggregate respondent counts, but neither it nor the checklist maps each respondent to an individual UAT case.

`Defense Docs/eval/Technical Verification Checklist.pdf` is a separate technical checklist and is not treated as case-level UAT evidence. It records 32 test cases passed (100%) on November 30, 2026; reconcile this total with the detailed System Test Cases / Appendix G records before presenting it as technical test execution evidence.

### Acceptance decision

**Stakeholder checklist result:** 10 of 10 validation items marked Yes; one evaluator recorded.  
**Case-level UAT result:** The team reports that all 15 listed UAT cases were run and passed; individual actual observations are not included in the submitted checklist.  
**Formal clearance decision:** Not recorded — checklist decision options are unmarked.  
**Acceptance threshold / decision rule:** Not specified in the SRS or evaluation checklist; the project team must decide whether to record a qualitative acceptance decision or define a threshold.  
**Unresolved critical issues accepted or deferred:** Not recorded.  
**Authorized stakeholder representative:** Stakeholder representative who signed the validation checklist.  
**Project representative:** Project leader who signed the validation checklist.  
**Decision date:** No formal clearance decision/date recorded.

## 9. Items requiring confirmation

1. **Participant selection:** respondent counts are recorded as 23 Commuters, 8 Drivers, and 1 Terminal Administrator. The selection method is not recorded; the SRS names the respondent groups but does not set sample sizes.
2. **Acceptance rule:** confirm how task outcomes and questionnaire responses determine acceptance. The SRS does not specify a passing score, minimum percentage, or rejection threshold.
3. **Route details:** all five pilot routes were used. The route type (real or simulated), scenario mapping, route-specific observations, dates, and evidence were not recorded.
5. **ETA acceptance:** confirm whether UAT should assess the current labeled fallback when no validated trained artifact is available, or defer acceptance of model-based ETA until the required artifact and evaluation evidence are available. SRS Sections 5.9 and 10.4 describe the trained-model workflow and baseline behavior, while Section 10.3 does not specify an ETA-specific user acceptance threshold.
6. **Sign-off:** obtain or confirm the formal clearance decision and adviser sign-off; the corresponding fields in the stakeholder checklist are blank. Confirm whether separate sign-off per respondent group is required. Do not fill names or signatures before actual review.
7. **Evaluation instrument handling:** the response export is identified as `Evaluation Forms - Responses.pdf`. Confirm the project’s participant privacy and response-retention procedure before submission.
8. **Build and revision identifiers:** the Driver Android build is recorded as 1.0.0 (version code 2); the available Commuter Android build is 1.0.0 (version code 2), while no Commuter iOS build number was returned. The exact API revision and database Alembic revision were not recorded.

## 10. Source and execution note

The scenarios and traceability references were prepared from SRS v12, principally Sections 5 and 10.3, and organized around the current user roles. The team reports that all listed cases were run and passed. Their status is team-reported because the saved forms provide aggregate feedback rather than case-level observations. All five pilot routes were used, but route-specific case mapping and observations were not recorded. Record discrepancies against the SRS as findings for later review rather than silently changing the SRS during UAT.
