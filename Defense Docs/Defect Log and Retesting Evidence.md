# Defect Log and Retesting Evidence

**Project:** Ormoc Transport App  
**Baseline:** `main` branch, no-dispatch system  
**Purpose:** Record observed software defects, their evidence, fixes, and retest results. This document records one defect reported during actual app use. Retesting has not yet been performed.

## Defect Log

| Field | Details |
|---|---|
| Defect ID | BUG-002 |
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
- These two screenshots were supplied in the project conversation. Their image files have not been added to this repository, so embed or copy them into the evidence folder before submitting a standalone PDF of this document.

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

## Evidence handling notes

- Keep the original screenshots unedited; crop or annotate only separate copies if needed for presentation.
- Before final submission, place the images in a project evidence folder and add their relative paths above.
- Record the device models, Android versions, app build numbers, backend revision, route/terminal, and approximate time on any retest. Do not include passwords, OTPs, tokens, or private account details.
- Do not mark the defect closed until the fix is retested and the updated Driver count is evidenced.
