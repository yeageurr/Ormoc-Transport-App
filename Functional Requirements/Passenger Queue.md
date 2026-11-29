# Software Requirements Specification (SRS): Passenger Queue

**Document ID:** SRS-ND-QUEUE  
**Version:** 1.0  
**Review date:** 2026-11-29


> This SRS specifies the current no-dispatch system. Dispatch-ticketing and reservation workflows are documented separately as historical design material.

## 1. Introduction

### 1.1 Purpose

This document specifies how commuters join a route-specific passenger queue at the terminal and how the Driver app reads its active count.

### 1.2 Scope

This is an anonymous passenger-presence count, not a numbered Driver reservation, dispatcher approval queue, or QR ticket.

## 2. Overall description

**Actors:** Commuter and Driver.

## 3. Specific requirements

- **SRS-ND-QUEUE-FR-001:** A Commuter shall be able to join a selected active route's passenger queue only while inside that route origin's terminal geofence.
- **SRS-ND-QUEUE-FR-002:** The system shall issue an opaque session token and associate it with route, terminal, active state, join time, last-seen time, and optional leave time. It shall not require an account or personal identity.
- **SRS-ND-QUEUE-FR-003:** The Commuter app shall refresh presence approximately every 30 seconds while queued and foregrounded. A heartbeat outside the geofence shall deactivate the entry.
- **SRS-ND-QUEUE-FR-004:** The active count shall exclude inactive entries and entries whose last heartbeat is older than two minutes.
- **SRS-ND-QUEUE-FR-005:** The Driver app shall display the active commuter count associated with the Driver's current operating route. The backend shall push count changes to the Driver over an authenticated real-time channel; the app shall refresh from the count API on screen focus and periodically as a recovery fallback.
- **SRS-ND-QUEUE-FR-006:** The queue count shall be presented as unavailable when the request fails, rather than falsely presenting an unavailable result as zero.
- **SRS-ND-QUEUE-FR-007:** The count shall represent app sessions/passengers, not an inferred number of people travelling together.

## 4. System behavior

- Anonymous queue APIs issue an opaque session token and validate the terminal geofence for route-specific queue join and heartbeat operations. Foreground commuter heartbeats refresh presence about every 30 seconds; entries older than two minutes are excluded from the authoritative count.
- Leaving the geofence deactivates the queue entry. Count changes are published to connected Driver accounts over an authenticated WebSocket and Driver Home refreshes the count over REST as a recovery path.
- The backend associates the Driver's displayed count with the route of the Driver's current operating trip. The value represents active app sessions, not verified passenger headcount.
