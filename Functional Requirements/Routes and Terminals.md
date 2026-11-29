# Software Requirements Specification (SRS): Routes and Terminals

**Document ID:** SRS-ND-ROUTE  
**Version:** 1.0  
**Review date:** 2026-11-29


> This SRS specifies the current no-dispatch system. Dispatch-ticketing and reservation workflows are documented separately as historical design material.

## 1. Introduction

### 1.1 Purpose

This document specifies route catalog, terminal location, route geometry, and geofence data used by Driver and Commuter functions.

### 1.2 Scope

Routes connect a terminal origin to a destination and support route selection, trip records, maps, and passenger queue participation. Queue-number prefixes and dispatch assignments are outside this system's scope.

## 2. Overall description

**Actors:** Driver, Commuter, and authorized account-management operator.

## 3. Specific requirements

- **SRS-ND-ROUTE-FR-001:** Each active route shall identify its terminal origin, destination, distance, optional average travel duration, and optional map geometry.
- **SRS-ND-ROUTE-FR-002:** The system shall provide active public route information to the Commuter app and authenticated route choices to the Driver app.
- **SRS-ND-ROUTE-FR-003:** A terminal shall provide configured geographic bounds for geofence checks and public queue prompting.
- **SRS-ND-ROUTE-FR-004:** Route and terminal identifiers shall remain stable foreign-key references for trip and passenger queue data.
- **SRS-ND-ROUTE-FR-005:** Route geometry generation or updates shall be restricted to authorized management access.

## 4. System behavior

- Terminal, destination, and route records provide active public route information, authenticated Driver route choices, route geometry, and rectangular terminal bounds used for outgoing-trip validation and commuter queue prompts.
- Outgoing trip start validates a fresh device location against the terminal geofence. Returning trips may start outside the terminal boundary. Route and geofence information is used consistently by trip, map, queue, and ETA features.
- Route and geometry management is restricted to Admin authorization. New trips reference routes directly.
- Queue-number prefixes, dispatch assignments, dispatch-specific route operations, reservations, and ticketing are outside the current product scope.
