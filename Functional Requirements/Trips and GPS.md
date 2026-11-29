# Software Requirements Specification (SRS): Trips and GPS

**Document ID:** SRS-ND-TRIP  
**Version:** 1.0  
**Review date:** 2026-11-29


> This SRS specifies the current no-dispatch system. Dispatch-ticketing and reservation workflows are documented separately as historical design material.

## 1. Introduction

### 1.1 Purpose

This document specifies independent route-based Driver trips, completion, location capture, and trip-path history.

### 1.2 Scope

Each trip is a one-way leg associated directly with a Driver, vehicle, route, and direction. Dispatch assignment, dispatch logs, and ticket validation are outside the intended trip-start flow.

## 2. Overall description

**Actor:** Driver. Authorized management users may access operational trip data where the API allows it.

## 3. Specific requirements

- **SRS-ND-TRIP-FR-001:** The system shall record each one-way trip independently with direction `outgoing` or `returning`; completion shall be a separate trip lifecycle field.
- **SRS-ND-TRIP-FR-002:** The Driver shall select an active route and direction before trip start. New trips shall store the Driver ID and vehicle ID directly and shall not require a dispatch ticket.
- **SRS-ND-TRIP-FR-003:** An outgoing trip shall require a fresh device GPS fix inside the configured terminal geofence; a loading vehicle status is informational and is not a trip-start prerequisite. A returning trip may start outside the terminal geofence.
- **SRS-ND-TRIP-FR-004:** The system shall reject trip start when the selected route is inactive, the vehicle is unavailable/under maintenance, or the same vehicle already has an incomplete trip.
- **SRS-ND-TRIP-FR-005:** Ending a trip shall store arrival time, duration, completion state, available speed data, and distance derived from accepted GPS samples.
- **SRS-ND-TRIP-FR-006:** During an active trip, the mobile app shall request and upload GPS samples approximately every five seconds and associate each persisted sample with the active trip.
- **SRS-ND-TRIP-FR-007:** The system shall expose ordered GPS samples to the Driver's trip-history detail view so the app can draw the traveled path.
- **SRS-ND-TRIP-FR-008:** GPS samples shall be accepted only for an active trip owned by the authenticated Driver; completed trips shall reject further samples.
- **SRS-ND-TRIP-FR-009:** The app shall not treat an old location as a new fix when the operating system cannot provide a current position.
- **SRS-ND-TRIP-FR-010:** During an active trip, the app shall display the trained AI ETA based on route-matched current location when required data is available. It shall identify distance/speed fallback as an estimate and show unavailable state when the GPS fix or route geometry is missing or stale.
- **SRS-ND-TRIP-FR-011:** A Driver may pause and resume an active trip. A pause may store one of the supported delay reasons and optional details, and may be broadcast to commuters; GPS sampling shall continue during the pause whenever the app can obtain a location fix.

## 4. System behavior

- Every trip is an independent one-way outgoing or returning leg linked directly to a Driver, vehicle, and route. Completion is stored separately. Outgoing starts require a fresh GPS fix inside the terminal geofence; returning starts may begin elsewhere.
- The Driver app captures high-accuracy location samples about every five seconds. When connectivity is unavailable, samples are kept in durable local storage and replayed with stable identifiers after reconnection. Background capture follows platform location permissions and services.
- The backend validates trip ownership, rejects samples for completed trips, and filters implausible jumps and stationary drift from distance totals. Trip history presents ordered GPS samples as the traveled route.
- Drivers may pause/resume trips, record delay reasons/details, and broadcast a notice to commuters. GPS capture continues during a pause whenever the device provides location fixes.
- Active-trip ETA uses route progress, fresh GPS, and trip context with the trained HistGradientBoostingRegressor model. A distance/speed fallback is identified as such when the model cannot return a prediction; stale or missing location/geometry produces an unavailable state.
