# Backup, Recovery, and Maintenance Procedures

**Project:** Smart Public Transport Tracking and Commuter Information System with GPS-Based Predictive Arrival Estimation for Multicabs in Ormoc City  
**System scope:** Supabase PostgreSQL; FastAPI Cloud API; Railway System Administrator portal; Expo EAS Driver and Commuter apps; five pilot routes: Albuera, Montebello, Puertobello, Sabang Bao, and Valencia.

## 1. Purpose, scope, and audience

This document describes operational backup, recovery, and maintenance procedures for the project. It is for the System Operator, Developer / Release Owner, Escalation Contact, and the people assigned to those roles.

The production API base URL is `https://backend-058249b5.fastapicloud.dev`. The web portal is deployed through Railway, the Driver and Commuter mobile apps are built and distributed through Expo Application Services (EAS), and PostgreSQL is hosted by Supabase. The scheduled database backup and GPS archive workflow sources are maintained in a separate private GitHub repository; reviewed copies are included in this folder for reference.

## 2. Data and configuration covered

| Item | Coverage and purpose |
|---|---|
| Supabase PostgreSQL database | The full backup workflow creates a database dump containing schema and data and retains each GitHub Actions artifact for 14 days. This includes operational and reference data such as accounts, driver and vehicle records, trips, routes, destinations, terminals, and terminal geofence configuration. |
| GPS archive | A separate workflow runs on the 1st and 15th of each month, selects GPS samples belonging to completed trips with no new samples for at least 16 days, exports those samples with their trip associations to CSV, verifies the export, encrypts it with `age`, and uploads the artifact. Each GitHub Actions artifact is retained for 90 days. The trip summaries remain in the live database. The decrypted CSV is for retained records and analysis; archived pings are not imported back into the live database. |
| ETA model artifact | The ETA training code uses `HistGradientBoostingRegressor`, but no trained model artifact is deployed. The current API uses the distance/speed fallback. No model artifact is therefore part of the current backup scope. If a trained artifact is introduced later, document its storage, matching inference dependencies, backup, and restore with that release before deployment. |
| Configuration and secrets | Maintain an inventory of variable names and their provider locations, never values. Store secret values only in the relevant provider’s protected configuration (FastAPI Cloud, Railway, EAS, or GitHub Actions as applicable). Relevant names include `DATABASE_URL`, `SECRET_KEY`, `ALLOWED_ORIGINS`, `WEB_APP_URL`, `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL`, `SMTP_USE_TLS`, `UNISMS_SECRET_KEY`, `UNISMS_SENDER_ID`, `MAPBOX_DIRECTIONS_ACCESS_TOKEN`, `ETA_MODEL_PATH`, `OSRM_API_URL`, `VITE_API_BASE_URL`, `VITE_MAPBOX_ACCESS_TOKEN`, `EXPO_PUBLIC_API_URL`, and `EXPO_PUBLIC_MAPBOX_ACCESS_TOKEN`. EAS and Railway also have service-level configuration. Never place secret values in this document, screenshots, Git, or client-visible `VITE_*` and `EXPO_PUBLIC_*` variables. |

## 3. Backup procedures

### 3.1 Scheduled full database backup

The private-repository GitHub Actions workflow runs daily at **02:00 Asia/Manila** and also supports a manual trigger. It connects to Supabase PostgreSQL using a protected session-pooler connection string, creates a custom-format PostgreSQL dump, encrypts it with `age`, and uploads a `.dump.age` artifact named `db-backup`. GitHub Actions retains each artifact for **14 days**. The reviewed workflow is `db-backup.yml` in this folder.

### 3.2 GPS archive and cleanup

The GPS cleanup workflow (`gps_cleanup.yml` in this folder) runs automatically at **03:00 Asia/Manila on the 1st and 15th of each month**. Manual runs accept `idle_days` (default `16`) and `dry_run` (default `true`). Scheduled runs perform the verified cleanup; a manual run defaults to export-and-verify only, with no deletion.

The workflow: 

1. Selects completed trips with no new GPS samples for at least 16 days.
2. Exports the GPS samples for exactly that selected trip set, retaining their trip associations.
3. Verifies that exported records/counts match the selection; the documented control is to stop cleanup on a mismatch.
4. Encrypts the GPS CSV archive with `age` and uploads the artifact named `gps-archive`. GitHub Actions retains each artifact for **90 days**.
5. The documented cleanup design deletes GPS samples only for the same verified trip set and retains the trip-summary records.

Operational rule: do not delete source GPS rows unless selection, export, verification, encryption, and upload have all succeeded. Review and retry a failed workflow. The separate private repository contains the workflow implementation; its failure handling cannot be verified from this application repository.

### 3.3 Pre-migration or manual backup

Before a production Alembic migration, follow the Deployment Guide and create a fresh encrypted full-database artifact by manually running the backup workflow in the separate private repository. The manual trigger has been exercised successfully multiple times. Open the workflow run, confirm it completed successfully, and verify the encrypted artifact is attached before applying the migration. If the run fails or the artifact is absent, postpone the migration and contact the System Operator; do not treat an older artifact as a current pre-migration backup.

For migration commands and release order, see the [Deployment Guide](../Deployment%20and%20Installation%20Guides/Deployment%20Guide.md). For workstation preparation, see the [Installation Guide](../Deployment%20and%20Installation%20Guides/Installation%20Guide.md).

### 3.4 Encryption-key custody and retention

The backup workflow uses the age public key stored in the private GitHub repository’s workflow secrets to encrypt dump files. The matching age private key is held in `key.txt` in that private repository. Repository access is currently restricted to one account. For deployment or stakeholder handover, grant the System Operator the required collaborator access. Do not reproduce key contents in this guide, evidence PDFs, or application repository files.

The private key and encrypted artifacts are protected by the private repository’s access controls; anyone granted repository access can access both and decrypt the backups. Keep the collaborator list limited to people who need recovery access. A compromise of the repository or an account with access could expose both key and artifacts. For stronger separation, move the private key to a separately access-controlled secret store or offline recovery location and keep only the public encryption key available to the workflow. Record the designated deployment/handover operator and access grant in project handover records.

The workflow files set the project’s GitHub Actions artifact retention to **14 days** for `db-backup` and **90 days** for `gps-archive`. After each period, GitHub Actions expires the artifact. The 90-day period is the intended GPS archive retention; after expiration, the archived GPS export is no longer available from that workflow artifact.

## 4. Backup verification and failed runs

After the scheduled backup window, the System Operator:

1. Open the separate private backup repository and select **Actions**.
2. Open the most recent full database backup workflow run. Confirm the run completed successfully and review each step for errors.
3. Confirm an encrypted `dump.age` artifact is attached to that successful run and can be downloaded by an authorized operator.
4. Record the run date, run identifier, artifact filename, and verification result in Section 8.
5. Periodically validate recoverability by restoring a copy to a separate test Supabase database, following Section 5. A successful workflow status alone does not prove that the dump can be restored.

If a run fails or the artifact is absent, the System Operator inspects the failed step’s logs in GitHub Actions without copying secrets into reports, notifies the Developer / Release Owner when workflow configuration needs correction, and reruns the workflow if supported. Confirm a successful artifact before declaring backup coverage restored. Repository access is managed through the private repository’s collaborator controls and assigned during handover.

For the GPS workflow, verify success, the encrypted archive artifact, and the export-to-selection check before accepting cleanup. The evidence folder contains workflow screenshots in [GPS Cleanup Workflow Evidence.pdf](../Evidence/Backup%20and%20Recovery/GPS%20Cleanup%20Workflow%20Evidence.pdf).

## 5. Database restore procedure

### 5.1 Restore to a separate test database

Use a separate Supabase project for drills. Do not test a restore by overwriting the production database. The backup workflow uses `pg_dump -Fc`, so restore it with `pg_restore`.

1. In the private backup repository, download the encrypted `db-backup` artifact from a successful workflow run. Record its run identifier and date. GitHub downloads the artifact as a ZIP archive containing the `.dump.age` file.
2. In the local backup repository folder, extract the downloaded artifact ZIP. Replace the placeholder with its actual downloaded ZIP filename:

   ```bash
   unzip <downloaded_artifact.zip> -d .
   ```

3. Decrypt the `.dump.age` file with the private key file `key.txt`. Replace the date with the one in the downloaded filename:

   ```bash
   age -d -i key.txt -o backup_YYYY-MM-DD.dump backup_YYYY-MM-DD.dump.age
   ```

4. Ensure the target Supabase database is empty so the restored schema and data can be checked as a complete restore. Use the target project’s database session-pooler connection string in place of `NEW_PROJECT_POOLER_URL`; do not put the actual connection string in this document or evidence.
5. Restore with PostgreSQL 17’s `pg_restore`:

   ```bash
   docker run --rm -v "$PWD":/backup postgres:17 \
     pg_restore --no-owner --no-privileges \
     -d "NEW_PROJECT_POOLER_URL" /backup/backup_YYYY-MM-DD.dump
   ```

   A notice such as `schema public already exists` may be normal. Errors indicating missing tables or data are not.
6. From `backend/`, point `DATABASE_URL` in the controlled environment to the test database and run:

   ```bash
   python -m alembic current
   ```

   Confirm that the reported revision matches the expected application schema revision. This command reads the migration state; it does not apply migrations.
7. Verify the five pilot routes—Albuera, Montebello, Puertobello, Sabang Bao, and Valencia—and the terminal reference/geofence configuration using an authorized database inspection or the deployed application’s route data. Compare restored table row counts (`COUNT(*)`) with the source or a recorded baseline.
8. Record the restore date, operator, target (identify it as a test database without exposing its URL), result, and any differences in Section 8. Remove temporary plaintext dump files and test credentials using the project’s approved secure-handling procedure.

Figure 5 in the existing Backup and Restore Process and Evidence PDF shows the database before restore with no tables and after restore with the application tables present, supporting successful restoration. The restore date is recorded as approximately **2026-12-02**, inferred from the date the evidence file was uploaded to Google Drive; the restore screenshot does not show an execution timestamp. The duration and detailed row-count comparison are not visible in the evidence.

### 5.2 Production recovery

Use production restore only after approval by the project’s authorized decision-maker, with the Escalation Contact coordinating the decision and the System Operator coordinating the recovery. First preserve the current state where possible, identify the target artifact, and restore through the controlled method verified in Section 5.1. Validate migration revision, route/terminal reference data, accounts, and representative trip data before reconnecting applications. The Developer / Release Owner coordinates API and web release versions with the restored schema. Record the incident, selected artifact, approval, validation, and service recovery time.

The accepted Recovery Time Objective (RTO) is **no more than 4 hours** from a recovery event to validated service recovery, to limit disruption during the project’s peak usage period (approximately 05:00–07:00 through 21:00–22:00). The prior restore was reported to complete in under one minute; this is an observed restore duration, not a timed end-to-end recovery drill. The drill shall record elapsed time for each step to verify the target:

1. Fetch the selected backup artifact.
2. Decrypt the artifact.
3. Restore it to a test database.
4. Run `python -m alembic current` against the test database.
5. Verify Albuera, Montebello, Puertobello, Sabang Bao, and Valencia.
6. Record the elapsed time for each step and the total time to validated service recovery.

The Recovery Point Objective (RPO) is **up to 24 hours, matching the scheduled daily backup**. This target depends on backups completing successfully on schedule; a missed or delayed backup can increase the actual recovery window.

### 5.3 GPS archive recovery

Retrieve the encrypted `gps-archive` artifact from the private repository and decrypt it with the authorized age private key to obtain the CSV. The CSV preserves GPS ping fields and trip associations for retained records and analysis. It is not imported back into the live database; therefore, this archive procedure does not restore deleted pings to operational trip history. Archived pings are not automatically included in the live ETA training-data exporter; any use for analysis or future model work must follow a controlled process.

## 6. Recovery scenarios and rollback

| Scenario | Recovery action |
|---|---|
| Railway Admin web deployment fails | Use Railway deployment history to redeploy the previous successful web deployment. Confirm its API URL and CORS compatibility. |
| FastAPI Cloud API release fails | Redeploy the previous compatible API revision through FastAPI Cloud. Confirm that it is compatible with the current database schema. Apply a forward migration for schema correction; do not use a database migration downgrade as a routine release rollback. |
| Database data loss or corruption | Restore the selected encrypted full-database backup to a controlled target, validate it, then coordinate application reconnection. Use forward migrations for schema changes; use a restore when data recovery is required. |
| Driver or Commuter mobile release problem | Publish an EAS Update only for compatible JavaScript/assets. Native-module, permission, configuration, or runtime changes require a new EAS build. Follow the matching channel and app’s EAS profile. |
| Credential or token compromise | Revoke and rotate the affected database, API signing, SMTP, UniSMS, or Mapbox credentials at their provider. Update the consuming FastAPI Cloud, Railway, and EAS configurations; redeploy/rebuild clients when their bundled public configuration changes. Review access and logs for unauthorized use. |

Follow the [Deployment Guide’s release order and rollback instructions](../Deployment%20and%20Installation%20Guides/Deployment%20Guide.md). The [Installation Guide](../Deployment%20and%20Installation%20Guides/Installation%20Guide.md) covers workstation setup and client installation.

## 7. Maintenance procedures

| When | Procedure |
|---|---|
| Daily, after the scheduled backup window | Review the full-database GitHub Actions run and confirm a successful encrypted artifact is available. Review the GPS archive run if it is scheduled for that day. Record failures and follow Section 4. |
| Before each production migration | Confirm a fresh encrypted backup, review the migration and its data impact, then follow the Deployment Guide’s Alembic procedure. After migration, use `python -m alembic current` and perform the release checks in the Deployment Guide. |
| After each web/API/mobile release | Review Railway and FastAPI Cloud deployment results; verify mobile build/update channels; perform the deployment guide’s post-release validation for sign-in, API access, live map, trip logging, and ETA/delay behavior. |
| Monthly | Review backup and GPS archive retention, Supabase storage and database capacity, API and deployment logs, dependency/runtime updates, and expiry of domains, signing certificates, Mapbox tokens, SMTP credentials, and UniSMS credentials. |
| If a trained ETA artifact is introduced in a future release | The current deployment has no trained artifact and uses the distance/speed fallback. Before enabling a trained artifact, document its protected storage, matching inference dependencies, backup/restore steps, validation, and rollback as part of that release. |
| Whenever a secret is rotated | Update only the services that consume the variable, redeploy or rebuild as required, and verify the affected integration without exposing the secret in logs or evidence. |

## 8. Backup, restore, and archive evidence record

Existing evidence files show successful backup workflow execution, an encrypted backup artifact, a restore comparison, and GPS archive workflow/artifact steps. The included run-history evidence shows the following successful scheduled database-backup runs. It does not show a restore-drill date or restore duration.

| Operation/date | Artifact or workflow run | Verification result | Restore/test date | Performed by | Outcome and notes |
|---|---|---|---|---|---|
| Database backup — 2026-12-04, 03:10 PHT | DB Backup #12; artifact name `db-backup` | Scheduled run succeeded; duration 47 seconds | — | GitHub Actions scheduled run | Date shown as “Today” in the included run-history evidence; artifact filename not visible there. |
| Database backup — 2026-12-02, 22:43 GMT+8 | DB Backup #11; artifact name `db-backup` | Scheduled run succeeded; duration 49 seconds | — | GitHub Actions scheduled run | Included run-history evidence. |
| Database backup — 2026-12-01, 16:08 GMT+8 | DB Backup #10; artifact name `db-backup` | Scheduled run succeeded; duration 58 seconds | — | GitHub Actions scheduled run | Included run-history evidence. |
| Database restore drill — approximately 2026-12-02 | Source backup run/artifact: not shown | Figure 5 shows no tables before restore and application tables after restore | Approximately 2026-12-02; inferred from Google Drive evidence upload date | System Operator | Successful restore; reported completion in under one minute. Exact run time and detailed row counts are not shown. |
| GPS archive — 2026-11-28 | GPS Cleanup #2; artifact `gps-archive` | Select/export/verify step succeeded; exact selected trip and ping counts are not shown in the evidence | 2026-11-28 (manual workflow run) | GitHub actor `yeageurr` | Run succeeded in 21 seconds and produced one artifact. The evidence shows the encrypted CSV archive and its decrypted CSV. The delete step was skipped for this manual dry run. |

Evidence references:

- [Backup and Restore Process and Evidence.pdf](Backup%20and%20Restore%20Process%20and%20Evidence.pdf)
- [GPS Cleanup Workflow Evidence.pdf](../Evidence/Backup%20and%20Recovery/GPS%20Cleanup%20Workflow%20Evidence.pdf)

## 9. Roles, responsibilities, and escalation

| Role | Responsibility |
|---|---|
| System Operator | Monitors database backup and GPS archive workflow runs, verifies encrypted artifacts, performs authorized restore procedures and drills, rotates credentials, reviews relevant service and workflow logs, and records operational outcomes. |
| Developer / Release Owner | Deploys the FastAPI API and Railway web portal, creates and releases Driver and Commuter EAS builds and updates, applies Alembic migrations, handles application rollbacks and release recovery, and validates that deployed versions are compatible with the database schema. |
| Escalation Contact | Coordinates response when the System Operator and Developer / Release Owner are unavailable or when an incident exceeds their authority; helps identify the appropriate project decision-maker and records escalation and resolution. |

### 9.1 Escalation procedure

1. The person identifying an incident sends an initial report to the role responsible for the affected area: the System Operator for backup, database, or recovery issues; the Developer / Release Owner for API, web, mobile, migration, or release issues. Use the project group chat first. Include: what failed, when it started, what has been tried, and the current user or service impact. Do not include passwords, tokens, private keys, or database connection strings. Treat a complete service outage, data loss or corruption, or suspected credential compromise as a critical incident; other incidents use the noncritical response window.
2. If the responsible role does not acknowledge a critical incident within **15 minutes**, or another incident within **30 minutes**, contact the other primary role through the shared project email and post an update in the project group chat. Include the same incident details and any new findings.
3. If the other primary role does not acknowledge within the same applicable **15-minute** (critical) or **30-minute** (other) response window, escalate to the Escalation Contact through the shared project email and project group chat. If both primary roles are unavailable, or the incident is beyond their authority, escalate immediately without waiting for a response.
4. Keep the project group chat updated with acknowledgment, actions taken, service impact, recovery status, and resolution. Record the incident and related workflow/deployment run identifiers in the operational record without copying secrets.

Maintain the shared channels in the Contact Register. These response windows are internal escalation thresholds and do not constitute an uptime or service-availability guarantee.

## 10. Related documents and implementation references

- [Deployment Guide](../Deployment%20and%20Installation%20Guides/Deployment%20Guide.md) — environment configuration, Alembic migrations, release order, post-deployment checks, and rollback.
- [Installation Guide](../Deployment%20and%20Installation%20Guides/Installation%20Guide.md) — developer workstation setup and app installation.
- [System Architecture](../../System%20Architecture.md) — database, application, and backup workflow boundaries.
- Workflow source: separate private GitHub repository. Reviewed copies of `db-backup.yml` and `gps_cleanup.yml` are included in this folder; repository identifier is intentionally not recorded here.

## 11. Contact Register

| Role | Name | Contact Method | Backup Person |
|---|---|---|---|
| System Operator | Rafael Malinao | Project group chat; shared project email | Trisha Mae Manawatao |
| Developer / Release Owner | Anthony Domasig | Project group chat; shared project email | |
| Escalation Contact | Engr. Joseph Jaymel Morpos | Project group chat; shared project email | |

This register must be updated at handover and whenever a role changes. The procedures above remain valid regardless of who holds the role.
