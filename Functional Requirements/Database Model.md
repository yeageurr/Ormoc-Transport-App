# Software Requirements Specification (SRS): Database Model

**Document ID:** SRS-ND-DATA  
**Version:** 1.0  
**Review date:** 2026-11-29
**Source of truth:** SQLAlchemy models and Alembic migrations under `backend/app/models` and `backend/alembic/versions`.


> This SRS specifies the current no-dispatch system. Dispatch-ticketing and reservation workflows are documented separately as historical design material.

## 1. Introduction

### 1.1 Purpose

This document specifies the current no-dispatch relational data model and its role in the system.

For visual relationships, see [Entity Relationship Diagram](Entity%20Relationship%20Diagram.md). For the complete current field list, types, nullability, keys, and field purposes, see the [Database Matrix](Database%20Matrix.md).

### 1.2 Scope

The core model includes accounts, Driver profiles, vehicles, terminals, destinations, routes, route-based trips, latest Driver locations, GPS trip samples, anonymous commuter queue entries, notifications, and audit events. This is a requirements summary, not a replacement for ORM or migration source.

## 2. Entity catalog

| Entity/table | No-dispatch purpose |
|---|---|
| `accounts` | Login identity, password hash, role/status, and initial-password state. |
| `users` | Driver identity, contact details, license data, and account relationship. |
| `vehicles` | Canonical vehicle owner, optional borrower, plate/body/color/type, condition, registration, and activity state. |
| `terminals` | Terminal identity and geofence bounds. |
| `destinations` | Route destination names and geographic coordinates. |
| `routes` | Terminal-to-destination route, distance, optional average duration, geometry, and active state. |
| `trips` | One-way route trip with Driver, vehicle, route, direction, timestamps, measurements, and completion state. |
| `trip_pause_events` | Pause/resume timestamps for a trip; GPS tracking continues during a pause. |
| `driver_locations` | Latest known foreground location for a Driver/vehicle. |
| `gps_logs` | Ordered location samples linked to a trip. |
| `geofence_events` | Driver geofence enter/exit records used by terminal-readiness and queue workflows. |
| `passenger_queue_entries` | Anonymous route/terminal session with active and presence timestamps. |
| `notifications` | Account-targeted message, read state, and timestamp. |
| `audit_logs` | Actor, action, target, contextual data, and timestamp. |
| `email_verifications`, `password_reset_otps` | Hashed OTP/reset data, expiration, and verification state. |

## 3. Data integrity requirements

- **SRS-ND-DATA-FR-001:** A Driver profile shall reference one account; identifiers and unique contact/vehicle fields shall retain their applicable unique constraints.
- **SRS-ND-DATA-FR-002:** A route-based trip shall store direct Driver, vehicle, route, direction, start time, and completion state; a new trip shall not require a dispatch record or ticket.
- **SRS-ND-DATA-FR-003:** A passenger queue entry shall reference one route and terminal and shall use an opaque session token without commuter personal data.
- **SRS-ND-DATA-FR-004:** GPS samples shall reference the trip for which they were captured and retain capture time and coordinates.
- **SRS-ND-DATA-FR-005:** Account roles and status shall be enforced by application authorization and corresponding schema constraints.
- **SRS-ND-DATA-FR-006:** A scheduled GitHub Actions workflow shall create a complete PostgreSQL dump containing the current schema and data, encrypt the dump with age, and publish the encrypted dump.age artifact to the private backup repository each day at 02:00 Asia/Manila time.
- **SRS-ND-DATA-FR-007:** A separate GPS cleanup/archive workflow shall select GPS pings at least 16 days old, create a dump artifact containing those pings, and publish the artifact for archival and recovery.
- **SRS-ND-DATA-FR-008:** Authorized operators shall be able to decrypt and restore a database dump into a PostgreSQL/Supabase database. The restore procedure shall preserve the schema and data represented by the selected dump.

## 4. Current schema, migrations, and data protection

- The current model includes account, Driver, vehicle, terminal, destination, route, direct-trip, GPS, passenger-queue, notification, audit, verification, and trip-pause entities. vehicles.borrower_id distinguishes the canonical owner from a current borrower.
- Current account roles are admin and driver. Dispatch, ticket, reservation, dispatcher, and incident entities are outside the current model; historical migrations preserve the upgrade path from earlier schemas.
- Migration 4e9f2b7c1d63 removes dispatch-ticketing and incident schema and makes trips route-owned. Migration 5a8d2c4f7b91 adds delay-notice data to trip pause events. Migration c9d1e3f5a7b2 adds SMS verification records for authenticated Driver password changes.
- The current Alembic source head is c9d1e3f5a7b2. Schema changes are applied through Alembic migrations. Daily full database backups and age-encrypted GPS archive artifacts are generated by GitHub Actions.
- GPS samples support durable client-side buffering, retry, and synchronization; commuter queue entries remain anonymous route/terminal presence records.

## 5. Model behavior

- The schema supports route-based one-way trips, trip pause and delay-notice history, anonymous commuter queue sessions, password recovery and password-change OTPs, audit history, and account-targeted notifications.
- Trip GPS samples are linked to the trip for which they were captured. Password OTP records are linked to an account and cascade on account deletion.
