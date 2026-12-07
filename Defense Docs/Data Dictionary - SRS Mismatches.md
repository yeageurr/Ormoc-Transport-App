# Data Dictionary — SRS Mismatches

**SRS source reviewed:** `ormoctransportapp/SRS_Smart_Public_Transport_Tracking_and_Commuter_Information_System_v12.md` (Section 9.1 and Appendix F). The PDF at `Defense Docs/SRS.pdf` does not contain Appendix F; its body ends at Section 10.7.5. No SRS content was changed.

| ID | SRS section | What the SRS says | What the database/code shows | Evidence (file and line) | Suggested change | Type |
|---|---|---|---|---|---|---|
| DD-001 | Appendix F, `trips` | `trip_duration_minutes` is `NUMERIC(6,2)`. | The current SQLAlchemy model declares `Numeric(10, 2)`. Migration `b7e2c9a4d1f6` alters the column from `NUMERIC(6,2)` to `NUMERIC(10,2)`. | `ormoctransportapp/SRS_Smart_Public_Transport_Tracking_and_Commuter_Information_System_v12.md:3390`; `backend/app/models/trip.py:31`; `backend/alembic/versions/b7e2c9a4d1f6_expand_trip_duration_range.py:18-24` | Change the Appendix F type to `NUMERIC(10,2)`. | Wrong |
| DD-002 | Appendix F, `vehicles` | `activity_status` is described as “Not null by typed model”. | The ORM column metadata marks it nullable because the `mapped_column` does not specify `nullable=False`; the initial migration creates the column with `nullable=False`. Thus model metadata and migration-defined schema disagree. | `ormoctransportapp/SRS_Smart_Public_Transport_Tracking_and_Commuter_Information_System_v12.md:3291-3292`; `backend/app/models/vehicle.py:28-31`; `backend/alembic/versions/968c3e45e794_initial_schema.py:114` | Describe the migrated database column as NOT NULL, and avoid attributing this to typed-model inference. Resolve the ORM/migration mismatch separately in a code change if intended. | Unclear |
| DD-003 | Appendix F, `password_change_otps` | The matrix groups actual fields into conceptual rows such as “Account reference”, “OTP hash and salt”, “Attempts”, and “Verification token hash and expiry”, rather than listing every database column. | The table has 11 separate columns: `change_id`, `account_id`, `code_salt`, `code_hash`, `expires_at`, `attempts`, `send_count`, `last_sent_at`, `cooldown_until`, `verification_token_hash`, and `verification_token_expires_at`. | `ormoctransportapp/SRS_Smart_Public_Transport_Tracking_and_Commuter_Information_System_v12.md:3583-3604`; `backend/app/models/password_change_otp.py:10-25`; `backend/alembic/versions/c9d1e3f5a7b2_add_driver_password_change_otp.py:18-35` | Replace the grouped rows with one row per actual column and include each column’s type, nullability, key/default, and purpose. | Wrong |


## Checked items that match

- Section 9.1’s count of 17 application tables matches the current ORM registry (`backend/app/models/__init__.py`). The repository migration history has one head, `c9d1e3f5a7b2`; the live database version was not checked.
- Appendix F’s `gps_logs.accuracy_meters` entry matches the nullable `NUMERIC(7,2)` model column and its migration (`backend/app/models/gps_log.py:20`; `backend/alembic/versions/9c2d4f6a8b10_add_gps_accuracy.py:18-23`).
- The SRS’s relationship summary and the model foreign keys were compared. No additional mismatch was identified in the relationships enumerated in Section 9.1.

## Tables and fields not represented accurately in the SRS

- **Grouped rather than field-level:** `password_change_otps` exists in the SRS matrix, but the listed conceptual row labels do not provide the actual column-by-column field inventory. The 11 actual field names are listed in DD-003.
- **Type mismatch:** `trips.trip_duration_minutes` is `NUMERIC(10,2)` in the current model and migration head, not `NUMERIC(6,2)` as in Appendix F.
- **Model/migration nullability difference:** `vehicles.activity_status` is NOT NULL in the migration-defined schema, but nullable in current ORM metadata. Appendix F’s final not-null status matches the migration; its explanation (“by typed model”) does not match ORM metadata.
- **No other current ORM application table was absent from the Section 9.1 inventory or Appendix F table headings.** The list contains all 17 current model tables. Historical-only dispatch, ticket, incident, and dispatcher-profile entities are not current application models.

## Verification limits

- No database connection was made. The deployed/live schema and its current Alembic version are **[to confirm]**.
- Migration files were checked statically. `python -m alembic heads` reports `c9d1e3f5a7b2` as the sole repository migration head; this does not establish the version applied to a live database.
- `Defense Docs/SRS.pdf` is an earlier/incomplete PDF without Appendix F in its body. The editable v12 Markdown source was used for the matrix comparison. The separate SRS PDF should be reconciled when the team revises it.
