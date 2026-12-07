# Entity Relationship Diagram (ERD)

**Document ID:** SRS-ND-DATA-ERD  
**Version:** 1.0  
**Review date:** 2026-11-29
**Source of truth:** SQLAlchemy models in `backend/app/models` and migrations in `backend/alembic/versions`.

> This ERD describes the current no-dispatch application schema. Field names and data types are taken from the current SQLAlchemy models. The database migration version table is infrastructure and is not shown as an application entity.

## Full database schema

```mermaid
erDiagram
    ACCOUNTS {
        INTEGER account_id PK
        VARCHAR account_code UK "VARCHAR(10), required"
        VARCHAR username UK "VARCHAR(50), required"
        VARCHAR display_name "VARCHAR(100), nullable"
        VARCHAR email UK "VARCHAR(255), nullable"
        VARCHAR password_hash "VARCHAR(255), required"
        VARCHAR password_reset_token_hash "VARCHAR(64), nullable"
        TIMESTAMPTZ password_reset_expires_at "nullable"
        account_status status "enum, required"
        account_role role "enum, required"
        TIMESTAMPTZ created_on "required, server default now"
        TIMESTAMPTZ updated_on "nullable"
        TIMESTAMPTZ last_login "required, server default now"
        BOOLEAN must_change_password "required, default true"
    }
    USERS {
        INTEGER user_id PK
        VARCHAR driver_id UK "VARCHAR(10), required"
        INTEGER account_id FK, UK "required"
        VARCHAR first_name "VARCHAR(50), required"
        VARCHAR last_name "VARCHAR(50), required"
        VARCHAR contact_number UK "VARCHAR(11), required"
        VARCHAR email UK "VARCHAR(255), nullable"
        VARCHAR license_num UK "VARCHAR(13), required"
        TIMESTAMPTZ license_expiry "required"
    }
    VEHICLES {
        INTEGER vehicle_id PK
        INTEGER owner_id FK "required"
        VARCHAR body_color "VARCHAR(7), required"
        VARCHAR body_number UK "VARCHAR(10), required"
        VARCHAR plate_number UK "VARCHAR(8), required"
        VARCHAR vehicle_type "VARCHAR(50), required"
        vehicle_condition condition "enum, required"
        vehicle_activity_status activity_status "enum"
        BOOLEAN is_registered "required"
        TIMESTAMPTZ registry_expiration "required"
        TIMESTAMPTZ created_on "required, server default now"
        TIMESTAMPTZ updated_on "nullable"
        INTEGER borrower_id FK, UK "nullable"
    }
    TERMINALS {
        INTEGER terminal_id PK
        INTEGER admin_id FK, UK "nullable"
        VARCHAR terminal_name "VARCHAR(50), required"
        NUMERIC min_latitude "NUMERIC(9,6), required"
        NUMERIC min_longitude "NUMERIC(9,6), required"
        NUMERIC max_latitude "NUMERIC(9,6), required"
        NUMERIC max_longitude "NUMERIC(9,6), required"
        TEXT address UK "required"
    }
    DESTINATIONS {
        INTEGER destination_id PK
        VARCHAR name "VARCHAR(50), required"
        NUMERIC latitude "NUMERIC(9,6), required"
        NUMERIC longitude "NUMERIC(9,6), required"
        TEXT address UK "required"
    }
    ROUTES {
        INTEGER route_id PK
        INTEGER origin_id FK "required"
        INTEGER destination_id FK "required"
        NUMERIC distance "NUMERIC(6,2), required"
        NUMERIC average_travel_duration "NUMERIC(6,2), nullable"
        JSON route_geometry "nullable"
        BOOLEAN is_active "required, default true"
    }
    TRIPS {
        INTEGER trip_id PK
        INTEGER driver_id FK "required"
        INTEGER vehicle_id FK "required"
        INTEGER route_id FK "required"
        trip_status status "enum, required"
        TIMESTAMPTZ time_departed "required"
        TIMESTAMPTZ time_arrived "nullable"
        NUMERIC trip_duration_minutes "NUMERIC(10,2), nullable"
        NUMERIC average_speed_km "NUMERIC(6,2), nullable"
        NUMERIC distance_traveled_km "NUMERIC(8,3), nullable"
        BOOLEAN is_complete "required, default false"
    }
    GPS_LOGS {
        INTEGER gps_log_id PK
        INTEGER trip_id FK "required"
        NUMERIC latitude "NUMERIC(9,6), required"
        NUMERIC longitude "NUMERIC(9,6), required"
        TIMESTAMPTZ recorded_at "required, server default now"
        NUMERIC speed_kmh "NUMERIC(6,2), required"
        NUMERIC accuracy_meters "NUMERIC(7,2), nullable"
    }
    TRIP_PAUSE_EVENTS {
        INTEGER pause_event_id PK
        INTEGER trip_id FK "required"
        TIMESTAMPTZ paused_at "required, server default now"
        TIMESTAMPTZ resumed_at "nullable"
        VARCHAR delay_reason "VARCHAR(32), nullable"
        TEXT delay_details "nullable"
        BOOLEAN broadcast_to_commuters "required, default false"
    }
    DRIVER_LOCATIONS {
        INTEGER driver_id PK, FK
        INTEGER vehicle_id FK "required"
        NUMERIC latitude "NUMERIC(9,6), required"
        NUMERIC longitude "NUMERIC(9,6), required"
        NUMERIC speed_kmh "NUMERIC(6,2), required, default 0"
        TIMESTAMPTZ recorded_at "required, server default now"
    }
    PASSENGER_QUEUE_ENTRIES {
        INTEGER passenger_queue_entry_id PK
        VARCHAR session_token UK "VARCHAR(64), required"
        INTEGER route_id FK "required"
        INTEGER terminal_id FK "required"
        BOOLEAN is_active "required, default true"
        TIMESTAMPTZ joined_at "required, server default now"
        TIMESTAMPTZ last_seen_at "required, server default now"
        TIMESTAMPTZ left_at "nullable"
    }
    NOTIFICATIONS {
        INTEGER notification_id PK
        INTEGER recipient_id FK "required"
        notification_type notification_type "enum, required"
        TEXT message "nullable"
        BOOLEAN is_read "required, default false"
        TIMESTAMPTZ created_at "required, server default now"
    }
    AUDIT_LOGS {
        INTEGER audit_id PK
        INTEGER actor_id FK "nullable"
        VARCHAR actor_type "VARCHAR(20), required, default account"
        audit_action action "enum, required"
        VARCHAR target_table "VARCHAR(50), required"
        INTEGER target_id "required"
        TEXT details "required"
        VARCHAR outcome "VARCHAR(20), required, default success"
        JSON context "nullable"
        TIMESTAMPTZ created_at "required, server default now"
    }
    EMAIL_VERIFICATIONS {
        INTEGER verification_id PK
        INTEGER account_id FK, UK "required, cascade delete"
        VARCHAR pending_email "VARCHAR(255), required"
        VARCHAR code_salt "VARCHAR(32), required"
        VARCHAR code_hash "VARCHAR(64), required"
        TIMESTAMPTZ expires_at "required"
        INTEGER attempts "required, default 0"
        TIMESTAMPTZ last_sent_at "required, server default now"
    }
    PASSWORD_RESET_OTPS {
        INTEGER reset_id PK
        INTEGER account_id FK, UK "required, cascade delete"
        VARCHAR target_email "VARCHAR(255), nullable"
        VARCHAR target_phone "VARCHAR(11), nullable"
        VARCHAR code_salt "VARCHAR(32), required"
        VARCHAR code_hash "VARCHAR(64), required"
        TIMESTAMPTZ expires_at "required"
        INTEGER attempts "required, default 0"
        INTEGER send_count "required, default 0"
        TIMESTAMPTZ last_sent_at "required, server default now"
        TIMESTAMPTZ cooldown_until "nullable"
        VARCHAR reset_token_hash "VARCHAR(64), nullable"
        TIMESTAMPTZ reset_token_expires_at "nullable"
    }
    PASSWORD_CHANGE_OTPS {
        INTEGER change_id PK
        INTEGER account_id FK, UK "required, cascade delete"
        VARCHAR code_salt "VARCHAR(32), required"
        VARCHAR code_hash "VARCHAR(64), required"
        TIMESTAMPTZ expires_at "required"
        INTEGER attempts "required, default 0"
        INTEGER send_count "required, default 0"
        TIMESTAMPTZ last_sent_at "required, server default now"
        TIMESTAMPTZ cooldown_until "nullable"
        VARCHAR verification_token_hash "VARCHAR(64), nullable"
        TIMESTAMPTZ verification_token_expires_at "nullable"
    }
    GEOFENCE_EVENTS {
        INTEGER event_id PK
        INTEGER terminal_id FK "required"
        INTEGER vehicle_id FK "required"
        geofence_event_type event_type "enum, required"
        TIMESTAMPTZ event_time "required, server default now"
    }

    ACCOUNTS ||--o| USERS : "account_id"
    ACCOUNTS o|--o| TERMINALS : "admin_id"
    USERS ||--o{ VEHICLES : "owner_id"
    USERS o|--o| VEHICLES : "borrower_id"
    USERS ||--o{ TRIPS : "driver_id"
    VEHICLES ||--o{ TRIPS : "vehicle_id"
    ROUTES ||--o{ TRIPS : "route_id"
    TRIPS ||--o{ GPS_LOGS : "trip_id"
    TRIPS ||--o{ TRIP_PAUSE_EVENTS : "trip_id"
    USERS ||--o| DRIVER_LOCATIONS : "driver_id"
    VEHICLES ||--o{ DRIVER_LOCATIONS : "vehicle_id"
    TERMINALS ||--o{ ROUTES : "origin_id"
    DESTINATIONS ||--o{ ROUTES : "destination_id"
    ROUTES ||--o{ PASSENGER_QUEUE_ENTRIES : "route_id"
    TERMINALS ||--o{ PASSENGER_QUEUE_ENTRIES : "terminal_id"
    ACCOUNTS ||--o{ NOTIFICATIONS : "recipient_id"
    ACCOUNTS o|--o{ AUDIT_LOGS : "actor_id"
    ACCOUNTS ||--o| EMAIL_VERIFICATIONS : "account_id"
    ACCOUNTS ||--o| PASSWORD_RESET_OTPS : "account_id"
    ACCOUNTS ||--o| PASSWORD_CHANGE_OTPS : "account_id"
    TERMINALS ||--o{ GEOFENCE_EVENTS : "terminal_id"
    VEHICLES ||--o{ GEOFENCE_EVENTS : "vehicle_id"
```

## Relationship notes

| Relationship | Cardinality and behavior |
|---|---|
| `accounts` → `users` | One account may have zero or one Driver profile. `users.account_id` is required and unique. Admin accounts have no Driver profile. |
| `accounts` → `terminals` | A terminal may refer to zero or one Admin account; `terminals.admin_id` is nullable and unique. |
| `users` → `vehicles` as owner | Each vehicle has one required canonical owner. `vehicles.owner_id` is not unique in the model, so a user may own multiple vehicles in the database. |
| `users` → `vehicles` as borrower | A vehicle may have no borrower or one borrower. `vehicles.borrower_id` is nullable and unique; borrowing does not replace its canonical owner. |
| `users`, `vehicles`, `routes` → `trips` | Each trip requires one Driver, one vehicle, and one route; each referenced record may be used by many trips over time. |
| `trips` → `gps_logs` | A trip may have zero or many GPS samples. Each sample belongs to exactly one trip. |
| `trips` → `trip_pause_events` | A trip may have zero or many pause/resume events. Deleting a trip cascades to its pause events. |
| `users` → `driver_locations` | Each latest-location row belongs to one Driver; `driver_id` is both the primary key and a foreign key, so there is at most one row per Driver. |
| `routes`, `terminals` → `passenger_queue_entries` | Each anonymous queue session references one route and one terminal. Route/terminal deletion cascades to those entries. |
| `accounts` → `notifications` | An account can receive many persistent notifications; each notification has one recipient. |
| `accounts` → `audit_logs` | An audit event may have no account actor or one account actor; an account may produce many audit events. |
| `accounts` → OTP tables | Each account may have at most one email-verification, password-reset OTP, and password-change OTP row because each `account_id` is unique. These rows cascade-delete with the account. |
| `terminals`, `vehicles` → `geofence_events` | Each event references one terminal and one vehicle; each terminal or vehicle may appear in many events. |

## Tables included

The diagram contains the 17 current application tables registered by the ORM: `accounts`, `users`, `vehicles`, `terminals`, `destinations`, `routes`, `trips`, `gps_logs`, `driver_locations`, `notifications`, `geofence_events`, `audit_logs`, `email_verifications`, `password_reset_otps`, `password_change_otps`, `passenger_queue_entries`, and `trip_pause_events`.

`alembic_version`, if present in a database, is Alembic's schema-version tracking table and is not an application entity. Dispatch, reservation, ticket, dispatcher, and incident tables are excluded from the current ORM model registry; historical migrations remain in source for upgrades from older schemas.
