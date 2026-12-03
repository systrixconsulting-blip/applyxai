# Phase 16.1 — Owner infrastructure checklist

Nothing here was purchased. Names below are roles, not vendors.

| # | Resource | Why | Minimum | Security | Evidence that it exists |
| --- | --- | --- | --- | --- | --- |
| 1 | Staging computer | Run the staging Compose file | 2 vCPU, 4 GB RAM, 40 GB disk | No shared login with production | SSH banner and a private address |
| 2 | Hostname | Distinct from production | One name the owner controls | Not `applyxai.com` until a separate decision | DNS console showing that name |
| 3 | DNS access | Point the hostname at the host | Ability to edit that zone | Account not stored in git | A record change made by the owner |
| 4 | SSH | Administer the host | One admin key | Key stays off this repository | Login as a non-root sudo user |
| 5 | PostgreSQL | Staging data | Version 16 or 18, 1 GB | Role is not a superuser. Not port 5432 on this workstation | `SELECT version()` and a private URL |
| 6 | Redis | Broker | 256 MB, password, AOF | Not `127.0.0.1:6379` | `PING` from the staging network only |
| 7 | Disk for uploads | Resumes and the alert log | 10 GB volume | Not the web root | Mount path owned by the app user |
| 8 | Backup disk | Dumps and file copies | Separate from the database disk | Encryption key stored elsewhere | A restore into an empty database |
| 9 | TLS | HTTPS for the staging name | Certificate for that name | Do not borrow the production HSTS policy | Browser or `openssl s_client` output |
| 10 | ClamAV | Scan uploads | The `clamav` service healthy | No public port 3310 | EICAR rejected, clean file stored |
| 11 | Alert webhook | Pages an operator | HTTPS URL | Treat the URL as a secret | One authorized test event received |
| 12 | Secrets store | Keys and passwords | Access for the operator | Not the database dump | Values present in the host environment and absent from git |
