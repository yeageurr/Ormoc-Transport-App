# Software Requirements Specification (SRS): Commuter Mobile App

**Document ID:** SRS-ND-COMM  
**Version:** 1.0  
**Review date:** 2026-11-29


> This SRS specifies the current no-dispatch system. Dispatch-ticketing and reservation workflows are documented separately as historical design material.

## 1. Introduction

### 1.1 Purpose

This document specifies public route discovery, live vehicle visibility, and anonymous terminal passenger-queue participation for commuters.

### 1.2 Scope

The Commuter app does not require a Driver or staff account. It has no reservation approval, dispatch ticket, QR ticket, or payment flow.

## 2. Overall description

**Actor:** Commuter using the public mobile app.

## 3. Specific requirements

- **SRS-ND-COMM-FR-001:** The app shall display public active routes and available route geometry.
- **SRS-ND-COMM-FR-002:** The app shall show live on-route vehicle positions and public vehicle details, without exposing Driver contact or account data.
- **SRS-ND-COMM-FR-003:** The app shall display the Commuter's current human-readable location where device GPS and reverse geocoding are available.
- **SRS-ND-COMM-FR-004:** The app shall show a route prompt only when the device is within the configured terminal geofence. The Commuter may dismiss the prompt for the current terminal visit.
- **SRS-ND-COMM-FR-005:** After route selection and confirmation, the app shall submit a queue entry, show processing and success states, and return to the live map.
- **SRS-ND-COMM-FR-006:** While the Commuter remains within the geofence, the app shall send periodic presence heartbeats. Leaving the geofence shall deactivate the queue entry; stale entries shall not contribute to the active count.
- **SRS-ND-COMM-FR-007:** The app shall identify nearby approaching vehicles in the map UI when current location and sufficiently fresh vehicle positions support that determination.
- **SRS-ND-COMM-FR-008:** Anonymous queue entries shall not contain commuter account or personal identity data; each app queue session currently represents one passenger.
- **SRS-ND-COMM-FR-009:** The live map shall display a route-matched driver delay notice when the driver broadcasts a pause reason, and cease displaying it after the notice is resumed or otherwise no longer active/recent.

## 4. System behavior

- The Commuter app provides the entrance flow, public active-route discovery, live vehicle map and details, device location with human-readable place labels, and a route prompt when the device enters the terminal geofence.
- A commuter may select a route, join its anonymous passenger-presence queue, view confirmation, or dismiss the prompt. Foreground heartbeats refresh presence; leaving the terminal geofence deactivates the queue session and stale sessions are excluded from the count.
- The map displays route-matched vehicle delay notices while active and removes them when the notice is resumed or no longer current. Live vehicles and notices refresh from the public API.
- Nearby-vehicle cues use fresh vehicle positions and the commuter's current device location. Each anonymous app session represents one queue entry; it is not a verified count of people traveling together.
- The Commuter app does not use account login, payment, reservations, dispatch tickets, or QR tickets. ETA information is supplied for active trips by the ETA prediction service.
