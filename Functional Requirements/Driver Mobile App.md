# Software Requirements Specification (SRS): Driver Mobile App

**Document ID:** SRS-ND-DRIVER  
**Version:** 1.0  
**Review date:** 2026-11-29


> This SRS specifies the current no-dispatch system. Dispatch-ticketing and reservation workflows are documented separately as historical design material.

## 1. Introduction

### 1.1 Purpose

This document specifies the Driver mobile application's account, trip, location, history, and passenger-queue display functions without dispatch ticketing.

### 1.2 Scope

Driver sign-in and password setup, home dashboard, route-based trip start/end, trip history and route trace, profile, notifications, and passenger queue count display.

## 2. Overall description

**Actor:** Driver using an Android mobile application.

## 3. Specific requirements

- **SRS-ND-DRIVER-FR-001:** The Driver shall be able to sign in, complete required initial password setup, recover a password by email or phone OTP, and view/update permitted profile details.
- **SRS-ND-DRIVER-FR-002:** The home screen shall display current-day completed-trip metrics, recent trips, GPS readiness, and the passenger-queue count when available.
- **SRS-ND-DRIVER-FR-003:** The Driver shall select an active route and trip direction before starting a trip. Starting a trip shall not require a dispatch ticket or dispatch ID.
- **SRS-ND-DRIVER-FR-004:** The Driver shall be able to end an active trip and review the resulting trip summary.
- **SRS-ND-DRIVER-FR-005:** Trip Logs shall list the Driver's own trips, support date filtering, and open a trip detail overlay with the recorded GPS path when samples exist.
- **SRS-ND-DRIVER-FR-006:** The app shall refresh relevant profile, trip, notification, and queue data when screens are revisited or refreshed, and communicate unavailable data without presenting it as valid zero data.
- **SRS-ND-DRIVER-FR-007:** The Driver shall be able to view in-app notifications and mark them as read.
- **SRS-ND-DRIVER-FR-008:** During an active trip, the Driver shall be able to pause and resume the trip. Before pausing, the Driver may select a delay reason, provide details for “Others,” and choose whether to broadcast a delay notice to commuters; GPS tracking shall continue during the pause when the app can obtain location fixes.

## 4. System behavior

- The Driver app supports login, initial password setup, password recovery, profile and vehicle display, Home metrics, route/direction selection, trip start/pause/resume/end, trip summaries, trip history, notifications, and passenger-presence counts. Dispatch-ticket scanning, reservations, and incident reporting are outside the current app scope.
- Active trips capture high-accuracy GPS samples at approximately five-second intervals, store samples in a durable local queue when offline, and synchronize them with idempotent retries when connectivity returns. Capture continues in the background while the operating system grants location permission and location services provide fixes.
- Pause events can record a reason and optional details and can be broadcast to commuters. GPS capture and offline synchronization continue during pauses when location fixes are available.
- The active trip screen presents the AI ETA prediction when fresh GPS and route geometry are available, and displays an unavailable state when required inputs are stale or absent. The Home location indicator reflects device permission and location-service status; an active trip opens its live map.
- Passenger counts represent active anonymous commuter app sessions for the route associated with the Driver's current operating trip, not verified passenger headcount.
