# Backup, Security, and Cleanup Workflow Reviewer

## Security

- Passwords are stored as bcrypt hashes, and signed access tokens authenticate requests.
- Role-based access control limits administrators and drivers to authorized endpoints. Wrong-role sign-ins are rejected without disclosing account-role details.
- Database credentials and provider keys are configured in backend environment settings.
- Backup dumps are encrypted with a public key before upload. The private key is kept separately for authorized restoration.
- **If asked why backups are encrypted:** Encryption protects database copies stored outside Supabase.

## Backup and recovery

- A GitHub Actions workflow runs a database dump daily at **2:00 AM Philippine time**.
- The workflow encrypts the dump and stores the artifact in a separate private GitHub repository.
- Recovery was checked by restoring a dump to a test Supabase database and comparing it with the source database.
- The stated worst-case data loss is **up to 24 hours**, matching the daily backup schedule.

## GPS cleanup

- The cleanup workflow selects completed trips with no new GPS pings for at least **16 days**.
- It exports those trips' pings, verifies the exported counts, encrypts and uploads the archive, then deletes only pings tied to that same verified trip list.
- If a step fails, deletion does not proceed. Trip summaries remain; only eligible raw GPS pings are removed.
- Trips left open are automatically closed after **24 hours**.
- **If asked why deletion is trip-based:** The verified trip list limits deletion to the exact pings that were exported and checked.

## Before presenting

The presentation still shows `X min` for restore time and `DD / MM / YY` for the last restore test. Replace these with the measured duration and confirmed test date, or remove the placeholders.
