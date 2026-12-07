# SRS Audit — Sections 10.1–10.6 Testing

**Mode:** Audit only  
**SRS reviewed:** `Defense Docs/SRS.pdf` and editable source `ormoctransportapp/SRS_Smart_Public_Transport_Tracking_and_Commuter_Information_System_v12.md`  
**Scope:** 10.1 Unit Testing, 10.2 Integration Testing, 10.3 User Acceptance Testing, 10.4 GPS Tracking and ETA Testing, 10.5 Security Testing, and 10.6 Performance and Compatibility Testing

This report compares the stated test approach with the test files, code, and evidence in the repository. It does not modify the SRS or application code. It does not report unperformed tests as passed.

## Requirement audit

| SRS statement or requirement ID | Evidence in the repository (file path and name of the function, model, setting, or test case) | Status | Proposed change |
|---|---|---|---|
| **§10.1** — Authentication/role checks, GPS validation, geofence evaluation, trip rules, GPS ownership, trip metrics, queue expiry, ETA inputs, and account validation are unit-tested; backend tests exist for authentication, geofence, and trips. | No backend test files or test directory were found. `backend/requirements.txt` has no test-runner dependency; the Driver and Commuter `package.json` files expose no test script, and `web_ui/web/package.json` has build/lint scripts but no test script. `System Test Cases/System Test Cases.md` describes end-to-end cases, all Not Run; these are not unit tests. | Mismatch | Remove the statement that backend unit tests exist, or add and run the unit tests before claiming them. Distinguish planned system tests from executed unit tests. |
| **§10.2** — Integration scenarios include trip-to-live-map visibility, delay notice appearing/clearing, queue count updates, and new Driver initial password setup. | `System Test Cases/System Test Cases.md` includes related end-to-end cases ST-TRIP-002, ST-COMM-001, ST-TRIP-009, ST-COMM-005, ST-USER-001, and ST-AUTH-004, but does not define a separate integration-test suite or link these paired steps as one integration case. Every case is Not Run. | Mismatch | Describe these as related planned system tests, or add dedicated integration cases that exercise the cross-module flows together. Keep results Not Run until executed. |
| **§10.3** — UAT is conducted with commuters, drivers, and the Terminal Admin using the pilot system. | `Defense Docs/System Evaluation Questionnaire_ Smart Public Transport and Tracking Information System with GPS-Predictive Arrival Estimation for Multicabs in Ormoc City.pdf` contains a 32-response summary and identifies Commuter, Driver, and Terminal Administrator respondent types. `System Test Cases/System Test Cases.md` describes separate system tests and marks them Not Run. | Match | No source-based change indicated for the existence of stakeholder evaluation. Keep UAT survey evidence distinct from system-test execution evidence. |
| **§10.4** — Field trials on five routes verify GPS accuracy/update frequency, stale-fix behavior, route geometry, and geofence boundaries on target devices. | `Defense Docs/System_Demonstration_Plan.md` lists the five pilot routes and target devices, but explicitly states its linked System Test Cases remain Not Run. `System Test Cases/System Test Cases.md` contains ST-TRIP-006, ST-COMM-001, and ST-COMM-002, all Not Run. No completed field-trial results/log are present in the reviewed evidence. | Cannot verify | Record the field-trial date, route/device, observed result, and evidence for each required check before reporting these confirmations as completed. **[to confirm]** |
| **§10.4 / NFR-ACC-03** — ETA model uses at least 30 completed trips and 200 GPS snapshots, holds out complete trips for validation, reports MAE/RMSE/MAPE, and compares held-out error with the distance/speed baseline before enabling the trained artifact. | `ai_ml/src/export_training_data.py` (`collect_rows`) exports completed trips with arrival times; `ai_ml/src/train_model.py` (`MIN_TRIPS`, `MIN_SNAPSHOTS`, `GroupShuffleSplit`, `train`) enforces the 30-trip/200-snapshot minimum and groups validation by trip. It computes MAE and median absolute error only; it does not compute RMSE/MAPE or evaluate the distance/speed baseline. `ai_ml/README.md` states no trained model artifact exists. | Mismatch | Keep the implemented sample thresholds and grouped split. Either change the metric/comparison statement to match the trainer or implement RMSE, MAPE, and baseline comparison before claiming those checks. **[to confirm]** |
| **§10.5 / NFR-SEC-01–12** — Security testing covers role boundaries, login responses, initial-password enforcement, signed-in password change, OTP/cooldowns, email attempt cap, token/secrets, Admin-only endpoints, Driver scoping, and privacy protections. | `System Test Cases/System Test Cases.md` includes ST-AUTH-001–008, ST-USER-007, ST-X-001, and ST-X-004. These cover role access, initial password, password recovery, cooldowns, email verification, ownership, and provider failure, but do not include a dedicated signed-in password-change OTP case or explicitly assert the five-wrong-code email cap and comprehensive token/log privacy checks. All are Not Run. | Mismatch | Add explicit cases for signed-in Driver password change by SMS OTP, the email verification attempt cap, and token/secret privacy; retain Not Run status until executed. **[to confirm]** |
| **§10.6 / NFR-PERF-01–06, NFR-AVL-01, NFR-CMP-01–04** — Measure responsiveness at 25 concurrent sessions, GPS/WebSocket/polling under peak load, availability, physical Android/iOS compatibility, Admin browser support, build configuration, and deployed email/SMS delivery. | `System Test Cases/System Test Cases.md` §6 says numeric load, response-time, and availability targets are not specified, although the SRS §6 specifies targets; it contains no quantitative load/performance cases and all cases are Not Run. `Defense Docs/System_Demonstration_Plan.md` lists an Android device, an iPhone, and one desktop/browser setup, but it is a demonstration plan, not compatibility or load-test results. No browser matrix or deployed provider-delivery test results were found. | Mismatch | Align the test plan with the measurable SRS targets, or revise the targets through team review. Add explicit performance, availability, browser-matrix, build-configuration, and deployed email/SMS test procedures; record outcomes only after execution. **[to confirm]** |

## Statements present in code or evidence but not fully reflected in the SRS test sections

- The ETA trainer's actual current evaluation procedure uses held-out trip groups and reports MAE plus median absolute error; the present SRS method lists MAE, RMSE, and MAPE. See `ai_ml/src/train_model.py` and `ai_ml/README.md`.
- The stakeholder evaluation questionnaire has a separate response summary, while the system test-case suite remains explicitly Not Run. These are different forms of evaluation evidence.
- The system test-case document includes test scenarios for foreground network interruption, delay broadcast/resume, commuter queue, and Admin account actions, but these remain plans rather than observed results.

## Requirements with no implementation or with an implementation mismatch

- **§10.1:** no automated unit-test suite was found for the listed backend components.
- **§10.4 / NFR-ACC-03:** the training utility does not compute RMSE or MAPE and does not compare its held-out result against the distance/speed baseline; no trained artifact is present in `ai_ml/models/`.
- **§10.5 / NFR-SEC-01–12:** the planned security suite lacks explicit signed-in password-change OTP, email attempt-cap, and comprehensive token/log privacy cases.
- **§10.6 / NFR-PERF-01–06, NFR-AVL-01, NFR-CMP-01–04:** the documented system test plan lacks the quantitative load/performance/availability procedures and full compatibility matrix required by the SRS; its statement that numeric targets are not specified conflicts with SRS §6.

## Requirements with no test evidence

- **§10.1:** all listed component-level unit behaviors; no unit-test execution evidence was found.
- **§10.2:** all four listed integration flows; corresponding system cases exist but are Not Run.
- **§10.3:** the questionnaire records stakeholder responses, but the repository does not contain a completed run record demonstrating each UAT scenario in §10.3. The 32-response survey does not establish every scenario was exercised.
- **§10.4:** route/device field-trial checks; ETA error metrics; comparison against the fallback; and confirmation that the conditions for enabling a trained model were met. No model artifact or completed metrics output is present.
- **§10.5:** each security case in the system test suite is Not Run; the additional cases identified above are not documented.
- **§10.6:** quantitative performance, peak/concurrent workload, availability, browser compatibility, release build configuration, and deployed email/SMS delivery outcomes.

## Audit totals and limits

- **Section covered:** SRS §10.1–§10.6.
- **Mismatch rows:** 5.
- **Rows containing `[to confirm]`:** 4.
- The editable v12 Markdown SRS source was found; the selected section is also present in `Defense Docs/SRS.pdf`.
- No tests, training jobs, migrations, database connections, or application changes were performed. No `.env` files were opened.
