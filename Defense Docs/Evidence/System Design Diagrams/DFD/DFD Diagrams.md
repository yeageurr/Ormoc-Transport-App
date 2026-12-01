# Data Flow Diagrams (DFDs)

These diagrams describe how data moves through the current no-dispatch system. They complement the UML diagrams, ERD, and system architecture diagram.

## DFD notation

- **External entity:** a user-facing application outside the backend process.
- **Process:** a backend function that validates, transforms, or serves data.
- **Data store:** persistent PostgreSQL data used by the system.
- **Arrow:** data sent between an entity, process, or store. Arrow labels name the data being exchanged.

Processes are numbered within each diagram. Data stores use `D` identifiers. Keep the same numbering if you redraw these diagrams in another tool.

## 1. Context diagram (Level 0)

This view treats the entire system as one process and shows its external users/apps and exchanged information.

```mermaid
flowchart LR
  Admin["External Entity: System Administrator\nAdmin Web Portal"]
  Driver["External Entity: Driver\nDriver Mobile App"]
  Commuter["External Entity: Commuter\nCommuter Mobile App"]
  System(("0. Ormoc Transport Tracking and\nCommuter Information System"))

  Admin -->|Sign-in, account and vehicle changes, audit queries| System
  System -->|Session result, Driver and vehicle records, audit results| Admin

  Driver -->|Sign-in, profile changes, trip actions, GPS samples, queue-count request| System
  System -->|Session result, route data, trip results, trip history, queue count, notifications| Driver

  Commuter -->|Route and map requests, queue join and heartbeat with location| System
  System -->|Routes, live vehicle positions, delay notices, queue status| Commuter
```

## 2. GPS recording and Commuter live map (Level 1)

Trip GPS history and the latest vehicle position are separate data flows and data stores. Trip GPS is uploaded during foreground trip-screen use; the Commuter app periodically requests live vehicle data from the backend.

```mermaid
flowchart LR
  DriverApp["External Entity: Driver Mobile App"]
  CommuterApp["External Entity: Commuter Mobile App"]
  P21(("2.1 Validate and save\ntrip GPS sample"))
  P22(("2.2 Update latest\nDriver location"))
  P23(("2.3 Build public\nlive vehicle response"))
  D21[("D2.1 trips")]
  D22[("D2.2 gps_logs")]
  D23[("D2.3 driver_locations")]
  D24[("D2.4 routes, destinations, vehicles")]

  DriverApp -->|Trip ID, coordinates, speed, accuracy| P21
  D21 -->|Trip owner and completion state| P21
  P21 -->|Accepted sample for active owned trip| D22
  P21 -->|Accepted or rejected result| DriverApp

  DriverApp -->|Coordinates and speed| P22
  P22 -->|Latest foreground location and timestamp| D23
  P22 -->|Update result| DriverApp

  CommuterApp -->|Periodic live-vehicle request| P23
  D23 -->|Latest recorded vehicle locations| P23
  D24 -->|Vehicle, route, destination and trip context| P23
  P23 -->|Public vehicle positions and route context| CommuterApp
```

**Operational limit:** The Driver app currently uploads each trip GPS sample immediately. Failed uploads are not kept in a durable local queue for later replay. Foreground capture is not a guarantee of tracking when the phone is locked, the app is backgrounded, or the operating system stops it.

## 3. Trip lifecycle and delay notice (Level 1)

```mermaid
flowchart LR
  DriverApp["External Entity: Driver Mobile App"]
  CommuterApp["External Entity: Commuter Mobile App"]
  P31(("3.1 Validate and record\ntrip start, pause, resume, end"))
  P32(("3.2 Publish active\nroute delay notice"))
  D31[("D3.1 trips")]
  D32[("D3.2 trip_pause_events")]
  D33[("D3.3 users, vehicles, routes, terminals")]

  DriverApp -->|Route, direction and fresh outgoing location| P31
  D33 -->|Driver, vehicle, route and terminal geofence data| P31
  D31 -->|Existing active-trip state| P31
  P31 -->|Trip state and timestamps| D31
  P31 -->|Pause, resume, reason, details and broadcast choice| D32
  P31 -->|Trip action result and current trip state| DriverApp

  CommuterApp -->|Periodic active-notice request| P32
  D32 -->|Broadcast choice, reason, details and pause/resume state| P32
  D31 -->|Route and trip state| P32
  P32 -->|Current route-matched delay notices| CommuterApp
```

The backend exposes a delay notice only when the Driver opted to broadcast it. Resuming the trip makes that notice inactive in the Commuter feed.

## 4. Anonymous Commuter queue and Driver count (Level 1)

The queue is a presence session for a route at the terminal. It is not a reservation, ticket, or verified count of people physically in a vehicle.

```mermaid
flowchart LR
  CommuterApp["External Entity: Commuter Mobile App"]
  DriverApp["External Entity: Driver Mobile App"]
  P41(("4.1 Validate geofence and\ncreate/update queue session"))
  P42(("4.2 Calculate active\nroute queue count"))
  P43(("4.3 Push count change\nto connected Driver"))
  D41[("D4.1 terminals")]
  D42[("D4.2 routes")]
  D43[("D4.3 passenger_queue_entries")]
  D44[("D4.4 trips")]
  W["Process-memory WebSocket connections"]

  CommuterApp -->|Route, coordinates, session token, heartbeat| P41
  D41 -->|Terminal boundary| P41
  D42 -->|Route-to-terminal relationship| P41
  P41 -->|Create or refresh session / deactivate when outside| D43
  P41 -->|Join or heartbeat result| CommuterApp

  D43 -->|Active non-stale sessions| P42
  D44 -->|Driver's current-day route| P42
  DriverApp -->|REST count refresh| P42
  P42 -->|Current route count| DriverApp
  P42 -->|Count-change event| P43
  P43 -->|Best-effort WebSocket event| W
  W -->|passenger_queue_count event| DriverApp
```

**Delivery note:** WebSocket count delivery is best-effort and process-local. The Driver app can request the count through REST to refresh from persisted queue state.

## 5. Administrator account and audit flows (Level 1)

```mermaid
flowchart LR
  AdminWeb["External Entity: Admin Web Portal"]
  P51(("5.1 Authenticate and\nauthorize Administrator"))
  P52(("5.2 Create or update\nDriver and vehicle records"))
  P53(("5.3 Record supported\naudit action"))
  P54(("5.4 Retrieve audit\nrecords for review"))
  D51[("D5.1 accounts")]
  D52[("D5.2 users")]
  D53[("D5.3 vehicles")]
  D54[("D5.4 audit_logs")]

  AdminWeb -->|Credentials| P51
  D51 -->|Account role, status and password hash| P51
  P51 -->|Session result| AdminWeb

  AdminWeb -->|Driver details, vehicle details or selected vehicle ID| P52
  D51 -->|Account identity and uniqueness checks| P52
  D52 -->|Driver profile and vehicle ownership relationships| P52
  D53 -->|Vehicle eligibility and uniqueness checks| P52
  P52 -->|Create/update Driver profile and vehicle assignment| D51
  P52 -->|Create/update Driver profile| D52
  P52 -->|Create/update vehicle or borrower relationship| D53
  P52 -->|Operation result| AdminWeb

  P52 -->|Actor, action, target, outcome and context| P53
  P53 -->|Audit record| D54
  AdminWeb -->|Audit filters and detail request| P54
  D54 -->|Matching audit records| P54
  P54 -->|Audit results| AdminWeb
```

## 6. Notes for the defense version

- These are logical data-flow diagrams. They do not show every field, validation rule, or database query.
- Keep flows labeled with the data exchanged, not only verbs such as “send” or “process.”
- Do not draw a direct flow from an external entity to a data store; the backend process validates and handles the request.
- Keep the system scope aligned with the current no-dispatch implementation. Do not add dispatcher, ticketing, reservation, QR, or incident-reporting processes.
- Before using an exported diagram, review it against the actual API and the corresponding UML and architecture diagrams.
