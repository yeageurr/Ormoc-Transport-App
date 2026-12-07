# Defect Log and Retesting Evidence

**Project:** Ormoc Transport App  
**Baseline:** `main` branch, no-dispatch system  
**Purpose:** Record observed software defects, their evidence, fixes, and retest results. The listed defects were reported or observed during actual app use; retesting status is recorded per defect.

## Defect Log

This Markdown narrative contains the detailed entries for BUG-001 and BUG-002. The complete BUG-001–BUG-005 register is maintained in the CSV and PDF under `Defense Docs/Evidence/Testing and Evaluation/Defect Log/`.

| Field | Details |
|---|---|
| Defect ID | BUG-001 |
| Title | Driver passenger queue count does not update after a commuter joins the terminal queue |
| Module | Commuter passenger queue / Driver Home |
| Date observed | Not recorded; reported as an issue encountered earlier |
| Reported by | Project team member |
| Environment | Android Driver and Commuter apps; device models, app build numbers, API deployment, and network details were not recorded |
| Severity | Major — the Driver cannot rely on the displayed queue count when deciding whether passengers are waiting |
| Status | Open — fix and retest not recorded |
| Logs available | No logs provided; screenshots show the conflicting app states |

### Preconditions

- Driver is signed in and viewing the Driver Home screen.
- Commuter is at the terminal and has location access needed for the queue flow.
- Both apps are connected to the same backend environment and relevant route/terminal.

### Steps to reproduce

1. Open the Driver app and note the **Passengers on queue** count.
2. In the Commuter app, join the passenger queue for the terminal.
3. Complete the queue flow until the Commuter app confirms that the passenger joined.
4. Check the Driver Home screen for an updated count.

### Expected result

After the commuter's queue session is accepted and active, the Driver app should show the corresponding updated passenger queue count for the relevant route/terminal within the system's normal refresh interval.

### Actual result

The Commuter app showed a successful queue confirmation, while the Driver Home screen continued to show **0** under **Passengers on queue**.

### Evidence

- **Evidence A — Driver Home:** screenshot shows “Passengers on queue” = 0.
- **Evidence B — Commuter confirmation:** screenshot shows “Hooray! You are now in the passengers’ queue.”
- The two screenshots were supplied in the project conversation but are not present in the repository evidence folder.

### Suspected area (not confirmed)

The mismatch may involve queue-session persistence, route/terminal matching, the Driver queue-count request, or real-time update delivery/refresh. These are investigation leads only; no root cause has been established from the screenshots alone.

### Resolution and retesting record

| Item | Record |
|---|---|
| Fix/reference | Pending |
| Retest date and tester | Pending |
| Retest environment/build | Pending |
| Retest steps | Repeat the reproduction steps above with both apps connected to the same test backend and route/terminal. |
| Retest result | Not run |
| Retest evidence | Pending — capture both the successful Commuter queue confirmation and the updated Driver count after the fix. |

## Defect BUG-002 — Commuter live-map API request blocked

| Field | Details |
|---|---|
| Defect ID | BUG-002 |
| Title | Commuter live map cannot fetch data because the request targets `127.0.0.1` over cleartext HTTP |
| Module | Commuter Mobile App / live map / API configuration |
| Date observed | Not recorded; reported with screenshot |
| Reported by | Project team member |
| Environment | Android Commuter app on a physical device; device model, Android version, app build, and backend deployment were not recorded |
| Severity | Major — the map screen opens, but live backend data requests fail |
| Status | Open — configuration fix and retest not recorded |
| Logs available | Screenshot includes the Android network-security error text |

### Preconditions

- Install and open the Commuter app on an Android device.
- Open the live map screen with network access enabled.

### Steps to reproduce

1. Launch the Commuter app and open the live map.
2. Allow the map and location display to load.
3. Observe the live-data request error shown over the map.
4. Tap **Retry** and observe whether the request succeeds.

### Expected result

The app requests live map data from the configured reachable backend over an allowed network connection. Routes and live vehicle data load, or a retryable service error is shown without exposing an unusable loopback address.

### Actual result

The map and commuter location are visible, but a fetch error appears: `CLEARTEXT communication to 127.0.0.1 not permitted by network security policy`. Retrying does not resolve an incorrectly configured endpoint.

### Evidence

- **Evidence C — Commuter live map fetch failure:** screenshot supplied in the project conversation shows the map, current location, and the cleartext request error mentioning `127.0.0.1`.
- The screenshot is saved at `Defense Docs/Evidence/Testing and Evaluation/Defect Log/Screenshots/BUG-002.jpg`.

### Suspected area (not confirmed)

The app may have been built with an API base URL set to `http://127.0.0.1` or another loopback address. On a physical phone, `127.0.0.1` refers to the phone itself, and Android blocks cleartext HTTP requests under the app's network security policy. Confirm the installed build's `EXPO_PUBLIC_API_URL` and the backend URL before assigning a confirmed root cause.

### Resolution and retesting record

| Item | Record |
|---|---|
| Fix/reference | Pending — configure the Commuter app with the intended reachable backend URL and publish/install an updated app build or OTA update as appropriate. |
| Retest date and tester | Pending |
| Retest environment/build | Pending — record Android device/OS, app build or update, and backend deployment. |
| Retest steps | Reopen the live map on the same device, verify the request targets the configured backend, and confirm routes/live data load; tap Retry only if a transient error occurs. |
| Retest result | Not run |
| Retest evidence | Pending — capture the successful live map without the network-security error and verify the API response in logs if available. |

## Evidence handling notes

- Keep the original screenshots unedited; crop or annotate only separate copies if needed for presentation.
- Before final submission, place the images in a project evidence folder and add their relative paths above.
- Record the device models, Android versions, app build numbers, backend revision, route/terminal, and approximate time on any retest. Do not include passwords, OTPs, tokens, or private account details.
- Do not mark the defect closed until the fix is retested and the updated Driver count is evidenced.
- Do not mark BUG-002 closed until a device build using the corrected backend URL successfully loads live map data and the error no longer appears.
