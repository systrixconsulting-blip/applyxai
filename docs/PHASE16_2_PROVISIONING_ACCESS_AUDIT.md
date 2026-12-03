# Phase 16.2 — Provisioning access audit

Stage 0 only. No host was contacted. No container was started. No DNS record was changed. `docker-compose.yml` was not started. The HTTP Nginx file was not published.

Checked on this workstation: `deploy/staging.env` is absent. Environment variables `STAGING_HOST`, `STAGING_SSH_HOST`, `STAGING_HOSTNAME`, `APPLYXAI_STAGING_HOST`, `DEPLOY_HOST`, and `SSH_HOST` are unset. There is no SSH client config. Docker CLI is installed and the engine pipe `dockerDesktopLinuxEngine` is absent (`docker version` exit 1).

`%USERPROFILE%\.ssh\new-applyxai-key.pem` is an OpenSSH private key file. No host, user, or port is recorded for it, so it was not used. `%USERPROFILE%\.ssh\careernex.pem` belongs to a different project and was not read or used. `known_hosts` contains older addresses. None is identified in this repository as the ApplyX AI staging host, so none was contacted.

| Resource | Status | Evidence |
| --- | --- | --- |
| Staging host address | MISSING | No address in the environment, Compose files, or an SSH config |
| SSH access | NOT TESTED | A private key file exists and has no configured target |
| Staging hostname | MISSING | `deploy/staging.env.example` uses `staging.example.invalid` |
| DNS access | MISSING | No DNS account or zone is configured here |
| PostgreSQL staging credentials | MISSING | `deploy/staging.env` does not exist |
| Redis staging credentials | MISSING | Same file. Developer Redis on port 6379 was not used |
| Secure secrets storage | MISSING | No secrets manager and no filled staging env file |
| Backup storage | MISSING | No separate backup volume is mounted |
| TLS certificate capability | MISSING | No hostname and no certificate client configuration |
| ClamAV availability | MISSING | No daemon on this machine. The Compose service was not started |
| Alert webhook | MISSING | `ALERT_WEBHOOK_URL` is empty in the example and unset as a staging secret |

## Stop

Stages 1 through 12 were not executed. The staging computer, verified SSH access, and hostname are unavailable.

## Owner actions required before deployment

1. Provide the staging host address, the SSH user, and the key that matches that host. Keep the key out of Git.
2. Provide the staging hostname and confirm it is controlled by this project, separate from CareerNexa and from production `applyxai.com`.
3. Authorize the DNS change for that hostname only.
4. Create `deploy/staging.env` from `deploy/staging.env.example` on the host, with new staging passwords and signing secrets. Do not send those values in chat.
5. Confirm a private PostgreSQL 16 or 18 role, a separate Redis with a password, upload disk, and a backup disk that does not hold the encryption keys.
6. Confirm how the TLS certificate for that hostname will be issued.
7. Confirm ClamAV can run on that host, or accept scanning as blocked.
8. Supply an HTTPS alert webhook, or accept external alerting as blocked.
9. Start the Docker engine only on the staging host. Do not use `docker-compose.yml` as the staging stack, and do not publish `scripts/nginx/staging.prepared.conf` on a public interface.

Deployment waits for those items.
