# Phase 16.3 — Network security validation

Static Compose rendering shows:

| Service | Host ports | Extra capabilities |
| --- | --- | --- |
| Postgres, Redis, ClamAV, API, worker | None | API and worker drop `ALL`. The others do not, because that change is untested on those images |
| Nginx | `127.0.0.1:8088` to container port 80 | None dropped |

No service sets `privileged: true`. Each sets `no-new-privileges:true`. Health checks call `pg_isready`, `redis-cli` inside the Redis container, `clamdcheck`, `http://127.0.0.1:8000/api/health`, or the worker module. None uses a published host port.

The network is not marked `internal: true`. That flag would block outbound SMTP and payment calls from the API. Isolation here means unpublished ports, not a network with no route.

`scripts/nginx/staging.prepared.conf` is unchanged: HTTP, `client_max_body_size 8m`, proxy read timeout 60s, no HSTS. It was not installed on a public interface. `scripts/nginx/applyxai-security-headers.conf` was not edited.

`docker-compose.yml` was not started and still contains the development port publishes. A host port scan was **NOT RUN**.
