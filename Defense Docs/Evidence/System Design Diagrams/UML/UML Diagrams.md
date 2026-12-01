# UML Diagrams for the Capstone Defense

This document contains UML diagram source for the current no-dispatch system. The PlantUML blocks can be rendered with a PlantUML editor or extension and exported as SVG/PNG for the manuscript or slides.

## Scope represented

The system has three user roles:

- **System Administrator:** uses the web portal to manage Driver accounts and vehicles, review audit logs, and manage their own account.
- **Driver:** uses the mobile app to manage permitted profile details, operate route-based trips, send optional delay notices, and view trip history and passenger queue count.
- **Commuter:** uses the public mobile app without registration to view routes and vehicles, read delay notices, and optionally join the terminal queue.

The diagrams intentionally exclude dispatcher/ticketing roles, dispatch tickets, reservations, QR ticketing, incident reporting, passenger booking, and fare/payment features because these are outside the current system scope.

## 1. Use-case diagram

This diagram summarizes the services available to each role. Save the block as `use-cases.puml` if you want to render it separately.

```plantuml
@startuml
left to right direction
skinparam packageStyle rectangle
skinparam shadowing false

actor "System Administrator" as Admin
actor Driver
actor Commuter

rectangle "Ormoc Transport Tracking and Commuter Information System" {
  usecase "Sign in / sign out" as UCAuth
  usecase "Recover password" as UCRecover
  usecase "Manage own account\n(password and email)" as UCAdminAccount
  usecase "Create Driver account\nand vehicle" as UCCreateDriver
  usecase "Assign eligible existing\nvehicle to Driver" as UCBorrow
  usecase "Edit permitted Driver /\nvehicle regulatory details" as UCAdminEdit
  usecase "Suspend / reactivate /\ndisable Driver account" as UCStatus
  usecase "Review audit logs" as UCAudit

  usecase "View and edit own\npermitted profile details" as UCProfile
  usecase "Change password\nwith SMS verification" as UCChangePass
  usecase "Start route trip\n(outgoing / returning)" as UCStart
  usecase "Pause / resume trip" as UCPause
  usecase "Broadcast optional\ndelay notice" as UCBroadcast
  usecase "End trip and view\ntrip summary" as UCEnd
  usecase "View own trip logs\nand GPS path" as UCTripHistory
  usecase "View route queue count" as UCQueueCount

  usecase "Browse routes and\nlive vehicle map" as UCMap
  usecase "View vehicle and\ndelay notice details" as UCVehicleDetail
  usecase "Join anonymous terminal\npresence queue" as UCJoinQueue
}

Admin -- UCAuth
Admin -- UCRecover
Admin -- UCAdminAccount
Admin -- UCCreateDriver
Admin -- UCBorrow
Admin -- UCAdminEdit
Admin -- UCStatus
Admin -- UCAudit

Driver -- UCAuth
Driver -- UCRecover
Driver -- UCProfile
Driver -- UCChangePass
Driver -- UCStart
Driver -- UCPause
Driver -- UCBroadcast
Driver -- UCEnd
Driver -- UCTripHistory
Driver -- UCQueueCount

Commuter -- UCMap
Commuter -- UCVehicleDetail
Commuter -- UCJoinQueue

UCBorrow ..> UCCreateDriver : <<extend>>\nwhen using existing vehicle
UCBroadcast ..> UCPause : <<extend>>\nwhen Driver opts to notify
UCChangePass ..> UCAuth : <<include>>\nactive authenticated session
UCJoinQueue ..> UCMap : <<extend>>\ninside terminal geofence
@enduml
```

## 2. Sequence diagram: Driver GPS and Commuter live map

This separates trip-history pings from the latest vehicle location used by the live map. Location capture is foreground-only in the current Driver app. Failed trip-ping uploads are not currently buffered for later replay.

```plantuml
@startuml
autonumber
actor Driver
participant "Driver Mobile App" as DriverApp
participant "FastAPI" as API
database "PostgreSQL" as DB
actor Commuter
participant "Commuter Mobile App" as CommuterApp

Driver -> DriverApp: Start trip / open active trip screen
DriverApp -> DriverApp: Obtain foreground GPS fix
loop While trip screen is active (about every 5 seconds)
  DriverApp -> API: POST trip GPS ping
  API -> DB: Validate active trip ownership
  alt Ping accepted
    API -> DB: Insert gps_logs sample
    DB --> API: Commit result
    API --> DriverApp: Success
  else Request or network fails
    API --> DriverApp: Error / no response
    note over DriverApp,DB: Current client does not queue failed pings for replay.
  end
end

DriverApp -> API: POST latest foreground location
API -> DB: Upsert driver_locations
DB --> API: Commit result
API --> DriverApp: Success

Commuter -> CommuterApp: Open live map
loop Periodic refresh (about every 10 seconds)
  CommuterApp -> API: GET public live vehicles
  API -> DB: Read latest vehicle locations and trip context
  DB --> API: Vehicle map data
  API --> CommuterApp: Public vehicle positions and route data
  CommuterApp --> Commuter: Render / refresh map markers
end
@enduml
```

## 3. Sequence diagram: trip pause, delay notice, and resume

```plantuml
@startuml
autonumber
actor Driver
participant "Driver Mobile App" as DriverApp
participant "FastAPI" as API
database "PostgreSQL" as DB
actor Commuter
participant "Commuter Mobile App" as CommuterApp

Driver -> DriverApp: Select Pause
DriverApp --> Driver: Show reason and broadcast choices
Driver -> DriverApp: Select reason / optional details / broadcast choice
DriverApp -> API: POST pause event
API -> DB: Store pause time, reason, details, broadcast flag
DB --> API: Commit pause event
API --> DriverApp: Pause result

opt Driver chose to broadcast
  loop Periodic Commuter refresh
    CommuterApp -> API: GET active delay notices
    API -> DB: Read current broadcast notices
    DB --> API: Route-matched notice
    API --> CommuterApp: Notice details
    CommuterApp --> Commuter: Show notice on matching route
  end
end

Driver -> DriverApp: Select Resume Trip
DriverApp -> API: POST resume event
API -> DB: Set resumed time on pause event
DB --> API: Commit
API --> DriverApp: Resume result
CommuterApp -> API: Next GET active delay notices
API -> DB: Exclude resumed notice from active results
DB --> API: Current active notices
API --> CommuterApp: Notice removed from active feed
CommuterApp --> Commuter: Refresh route information
@enduml
```

## 4. Sequence diagram: Commuter terminal queue and Driver count

The queue is an anonymous app-presence count, not a reservation or verified passenger headcount. The backend validates the terminal geofence when a session is created or refreshed.

```plantuml
@startuml
autonumber
actor Commuter
participant "Commuter Mobile App" as CommuterApp
participant "FastAPI" as API
database "PostgreSQL" as DB
participant "WebSocket Manager" as WS
actor Driver
participant "Driver Mobile App" as DriverApp

Commuter -> CommuterApp: Enter terminal area / choose route
CommuterApp -> API: POST queue join with route, terminal location
API -> API: Validate coordinates against terminal geofence
alt Inside geofence
  API -> DB: Create or reactivate anonymous queue session
  DB --> API: Session token and active state
  API -> DB: Count active, fresh sessions for route
  DB --> API: Current count
  API -> WS: Push route count to connected Driver
  WS --> DriverApp: passenger_queue_count event
  API --> CommuterApp: Queue joined
  loop While Commuter remains queued
    CommuterApp -> API: POST periodic heartbeat
    API -> API: Validate current geofence location
    API -> DB: Refresh last_seen_at or deactivate outside session
    DB --> API: Updated queue state
    API -> DB: Recount active sessions
    DB --> API: Current count
    API -> WS: Push changed count when connected
    WS --> DriverApp: passenger_queue_count event
  end
else Outside geofence
  API --> CommuterApp: Reject queue join / refresh
end

DriverApp -> API: REST refresh queue count when needed
API -> DB: Count active, fresh sessions for Driver route
DB --> API: Current count
API --> DriverApp: Count response
@enduml
```

## 5. Sequence diagram: Administrator creates Driver and vehicle

The Administrator can create a new Multicab or select an eligible existing vehicle. Existing vehicle selection creates a borrower assignment while preserving the canonical owner.

```plantuml
@startuml
autonumber
actor "System Administrator" as Admin
participant "Admin Web Portal" as Web
participant "FastAPI" as API
database "PostgreSQL" as DB

Admin -> Web: Open Users / Add New Driver
Web --> Admin: Show Driver and vehicle form
Admin -> Web: Enter Driver details and choose vehicle option
alt Create a new Multicab
  Web -> API: Submit Driver, account, and new vehicle data
  API -> API: Validate fields, role, uniqueness, vehicle type
  API -> DB: Begin transaction
  API -> DB: Create account and Driver profile
  API -> DB: Create vehicle linked to Driver
else Select an existing eligible vehicle
  Web -> API: Submit Driver data and selected vehicle ID
  API -> API: Validate fields, role, uniqueness, eligibility
  API -> DB: Begin transaction
  API -> DB: Create account and Driver profile
  API -> DB: Assign Driver as vehicle borrower
end
API -> DB: Commit account, Driver, and vehicle transaction
DB --> API: Persisted Driver and vehicle result
API -> DB: Record audit event(s)
DB --> API: Audit record result
API --> Web: Created account and vehicle summary
Web --> Admin: Show success / account setup details
@enduml
```

## Notes for rendering and submission

1. Copy one PlantUML block at a time into a `.puml` file or a PlantUML editor.
2. Render it as SVG or high-resolution PNG. Prefer SVG for documents that support it; use PNG if the editor or submission system requires raster images.
3. Add figure numbers and captions in the manuscript, such as **Figure X. Use-case diagram of the current system**.
4. Verify every rendered diagram against the current code before submission. In particular, the GPS sequence reflects foreground capture and immediate uploads; it must not be presented as background tracking or offline replay.
5. These UML diagrams complement the System Architecture diagram and ERD; they do not replace them.
