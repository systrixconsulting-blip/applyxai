# Phase 16.2-R — Owner action register

Do not send passwords, tokens, or private keys in the repository or in chat. Say where the value was stored and show a non-secret check instead.

| Resource | Why | Minimum | Owner action | Evidence | Status | Blocks |
| --- | --- | --- | --- | --- | --- | --- |
| Staging computer | Run the isolated stack | 2 vCPU, 4 GB RAM, 40 GB disk. 4 vCPU, 8 GB RAM, 80 GB SSD when every service is on one machine | Provide a machine that is not this workstation and not a CareerNexa host | SSH banner, OS name, CPU count, memory, free disk | MISSING | Phase 16.2 Stage 1 |
| SSH | Administer that machine | Key login as a dedicated sudo user who is not root | Name the host, user, and port. Confirm which existing key matches, or install a new public key. Keep the private key out of Git | Login without a password prompt. `sudo -n true` for that user | NOT TESTED | Phase 16.2 Stage 1 |
| Hostname | Public name for staging | One name this project controls, distinct from production | State the hostname and confirm it is not shared with CareerNexa | Name visible in the owner's DNS console. No record written yet | MISSING | Phase 16.2 Stage 1 |
| DNS access | Point that name at the host | Permission to edit that zone only | Authorize the later record change in writing. Do not change DNS during this readiness phase | Console user can open the zone. No record was changed now | MISSING | Phase 16.2 Stage 7 |
| PostgreSQL | Staging data | Version 16 or 18, private, one database, one non-superuser role | Create it on the staging network. Store the password in the host secret file | `SELECT version()` and a privilege list that excludes superuser. Not port 5432 or 5433 on this workstation | MISSING | Phase 16.2 Stage 3 |
| Redis | Celery broker and rate limits | Password, AOF, 256 MB, private, `noeviction` | Create a new instance. Do not reuse port 6379 on this workstation | `PING` from the staging network only | MISSING | Phase 16.2 Stage 4 |
| Upload storage | Resumes and the alert log | 10 GB, persistent, not the web root | Mount a volume the app user can write | `df` and a file that survives a container restart | MISSING | Phase 16.2 Stage 5 |
| Backup storage | Dumps and file copies | A separate disk. Encryption key stored elsewhere | Provide the disk and a restore target that starts empty | A dump restored into that empty database, with row counts | MISSING | Phase 16.2 Stage 8 |
| Secrets injection | Keep secrets out of Git | Host file mode `0600`, or a secrets manager | Create `deploy/staging.env` on the host from the example. Replace every `REPLACE_` value | `git status` does not show the file. A redacted `docker compose config` shows no live secret | MISSING | Phase 16.2 Stage 1 |
| TLS | HTTPS for the staging name | A certificate for that exact name | Choose the issuance method after the hostname exists | Certificate matches the hostname. Renewal is scheduled | MISSING | Acceptance gate |
| ClamAV | Scan uploads | Private port 3310, enough RAM for signatures | Approve it on the staging host, or explicitly defer scanning | EICAR rejected and a clean file stored. Until then, scanning stays fail-closed | MISSING | Acceptance gate |
| Alert webhook | Operator notification | An HTTPS endpoint this project controls | Provide the endpoint out of band | One authorized test event received. A local receiver does not count | MISSING | Acceptance gate |
| Firewall | Limit exposure | SSH and HTTPS only | Enable it before the stack is published | Port scan shows no public 5432, 6379, 3310, or 8000 | NOT TESTED | Phase 16.2 Stage 1 |

The OpenSSH file `new-applyxai-key.pem` on this workstation is not evidence of SSH access until a host and user are named.
