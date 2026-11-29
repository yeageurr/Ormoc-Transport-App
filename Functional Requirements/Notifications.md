# Software Requirements Specification (SRS): Notifications

**Document ID:** SRS-ND-NOTIF  
**Version:** 1.0  
**Review date:** 2026-11-29


> This SRS specifies the current no-dispatch system. Dispatch-ticketing and reservation workflows are documented separately as historical design material.

## 1. Introduction

### 1.1 Purpose

This document specifies account-targeted in-app notifications and account-security email notices in the no-dispatch-ticketing system.

### 1.2 Scope

Notifications related to account status/security and app operation. Reservation, dispatch-ticket, and dispatcher assignment notifications are excluded.

## 2. Overall description

**Actors:** Driver and authorized account-management operator.

## 3. Specific requirements

- **SRS-ND-NOTIF-FR-001:** A Driver shall be able to retrieve account-targeted notifications and mark an owned notification as read.
- **SRS-ND-NOTIF-FR-002:** The system shall persist notifications before attempting live WebSocket delivery so reconnecting clients can retrieve them.
- **SRS-ND-NOTIF-FR-003:** The system shall send configured account-security emails for supported account/profile/password events, including event date/time and performer address when available.
- **SRS-ND-NOTIF-FR-004:** Notification delivery failure shall not silently change account, vehicle, queue, or trip state.
- **SRS-ND-NOTIF-FR-005:** When the Driver chooses to broadcast a trip-pause notice, the system shall expose its route, reason, optional details, pause time, and resume state to the Commuter live map while the notice remains active or recently resumed.

## 4. System behavior

- Driver notifications are persisted before live delivery, retrievable after reconnect, and can be marked read by their recipient.
- Account-security email notices are sent for supported account, profile, and password events. SMS OTP delivery uses UniSMS, and email delivery uses SMTP; provider credentials remain in the backend environment.
- A Driver may broadcast a trip-pause reason and optional details. The Commuter live map displays the notice for its route while active and removes it when the Driver resumes or the notice expires.
- Passenger queue updates are delivered to connected Drivers over an authenticated WebSocket, with REST refresh as a recovery path. Reservation, dispatch-ticket, and dispatcher notifications are outside the current system scope.
