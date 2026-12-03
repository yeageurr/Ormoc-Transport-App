# Manuscript Revision Checklist

**Source reviewed:** `Manuscript.pdf` in this folder, dated 3 December 2026  
**Approved system scope:** Five pilot routes; Commuter and Driver mobile apps; System Administrator web portal; no dispatch-ticketing module  
**Purpose:** Give the group a direct checklist for aligning the manuscript with the approved system design and its documented evaluation results.

## Priority revisions

| Priority | Manuscript location | Required revision |
|---|---|---|
| High | Chapter 1, §1.5, pp. 8–11; Chapter 4, §4.2, p. 43 | Standardize the pilot route count to **five** everywhere: Ormoc–Albuera, Ormoc–Montebello, Ormoc–Puertobello, Ormoc–Sabang Bao, and Ormoc–Valencia. The manuscript says “four” in places while listing five routes. |
| High | Chapter 1, §1.5, pp. 8–9; Chapter 4, §4.3, around pp. 43–45 | State the application platforms consistently: Commuter mobile app, Driver mobile app, System Administrator web portal, FastAPI backend, and PostgreSQL on Supabase. Replace descriptions of a commuter web portal with the Commuter mobile app. |
| High | Chapter 1, §1.5, p. 8; Chapter 4, §§4.2–4.3 | Use three user groups throughout: commuter (anonymous, no account), driver (account), and system administrator (account). The commuter is an end user, not an authenticated system role. |
| High | Chapter 1, §1.5 and delimitation, pp. 8–11; Chapters 3–4 | Keep the product scope no-dispatch. Remove dispatcher accounts/apps, dispatch instructions, ticketing, dispatch logs, dispatch operations, and dispatch management from descriptions of the implemented product, functional requirements, diagrams, and results. Manual dispatch may remain as background describing the prior process. |
| High | Chapter 1, §1.5, p. 11; database and Commuter flow descriptions | Document the Commuter terminal queue as an anonymous, route-specific presence session. Distinguish it from numbered dispatch queues, reservations, tickets, passenger boarding confirmation, and verified passenger occupancy. |
| High | Chapter 1, delimitation, p. 10; Chapters 4–5 | Describe GPS positioning and network upload as separate operations. State the approved offline capture and synchronization behavior precisely, and align it with the application’s GPS data flow and retained records. Avoid broad claims that all GPS and trip data automatically synchronize unless the described behavior and evidence support that claim. |
| High | Chapter 1, delimitation, p. 10; password/authentication sections | Describe UniSMS as the SMS provider for OTP account-security flows. SMS is not the transport channel for GPS updates; active-trip location uploads use the system’s internet connection. |
| High | Chapters 1 and 4, ETA sections; Chapters 4–5 findings and conclusions | Describe the ETA feature consistently as GPS-based predictive arrival estimation for active trips. Document the HistGradientBoostingRegressor input data, model artifact/version, API and Commuter display flow, fallback behavior, dataset size and split, and measured MAE/RMSE/MAPE values. Keep every accuracy statement tied to the stated evaluation method and results. |
| High | Chapter 4, §§4.6–4.7, pp. 71–74; §4.11, p. 77; Chapter 5, pp. 85–88 | Reconcile the evaluation summary with its detailed counts. The manuscript reports 10/15 functional cases passed and 5 failed (66.67%), 27/32 overall passed (84.38%), and elsewhere says all requirements were satisfied. Align the summary, defect log, retest outcomes, and conclusions so they describe one final status accurately. |
| High | Chapter 4, §4.12, p. 78 | Describe the project’s backup process as a scheduled GitHub Actions workflow: PostgreSQL dump, `age` encryption, private GitHub artifact storage, and restore to a separate Supabase database for verification. Keep the reported restore duration and retention details consistent with recorded workflow evidence. |
| High | Chapter 4, database design, pp. 48–52 and Figure 4.3 | Update the database inventory, matrix, and ERD to match the 17 application tables: `accounts`, `users`, `vehicles`, `terminals`, `destinations`, `routes`, `trips`, `gps_logs`, `driver_locations`, `trip_pause_events`, `geofence_events`, `passenger_queue_entries`, `notifications`, `audit_logs`, `email_verifications`, `password_reset_otps`, and `password_change_otps`. Correct field names and relationships; describe trip direction separately from completion. |
| High | Chapters 3–5, evaluation and results sections | Make participant counts, instrument descriptions, percentages, averages, interpretations, and outcome statements consistent with the source evaluation records. Identify the relevant appendices and evidence files so each reported result can be traced to its source. |

## Additional consistency revisions

- **System Administrator scope:** Driver and vehicle account management, account status actions, audit trail, and the administrator’s own account settings. Remove claims of administrator trip monitoring, dispatch operations, or live-map administration.
- **Trip and GPS lifecycle:** A trip is one route-based one-way leg with `outgoing` or `returning` direction and a separate completion state. `gps_logs` holds trip samples; `driver_locations` holds the latest location used for the live map. Describe background and screen-off tracking according to the Driver app’s actual location service behavior.
- **Delay notices:** Use “delay notice” or “delay broadcast” consistently. The notice belongs to a paused trip and is no longer active after the driver resumes. Do not describe this as a separate incident-reporting feature.
- **Fare and passenger data:** The manuscript both says fare data is displayed and lists fare information as a future enhancement. Choose the statement that matches the system’s approved feature set and data source. Do not imply passenger-capacity or occupancy measurement.
- **Deployment description:** Present the system’s FastAPI, Supabase, mobile-app, web-portal, and GitHub Actions components consistently. Describe the deployment footprint and user access accurately throughout the manuscript.
- **Security and privacy:** Keep the privacy, encryption, authentication, authorization, and data-retention descriptions consistent with the configured system and the supporting security documentation.
- **Terminology and proofreading:** Correct “HISTGradientBoostingRegress,” “GPD synchronization,” “Date Privacy,” malformed database field names, grammar, and inconsistent labels for the System Administrator.
- **Cross-document alignment:** Use the same five-route list and no-dispatch scope in the SRS, database matrix, ERD, architecture diagram, use cases, DFD/UML diagrams, evaluation documents, user manuals, and defense slides.

## Pilot-route scope

The approved pilot scope is five Ormoc City Terminal routes: **Albuera, Montebello, Puertobello, Sabang Bao, and Valencia**. Use this list consistently in prose, tables, diagrams, and evaluation materials.

## Document status

This checklist records the revisions for the group to apply to the manuscript. The source `Manuscript.pdf` remains unchanged.
