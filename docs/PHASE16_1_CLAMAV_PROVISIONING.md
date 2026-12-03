# Phase 16.1 — ClamAV provisioning

**Not operational.** No daemon was started and no EICAR scan was executed.

The staging Compose service uses `clamav/clamav:1.4` on the internal network. It has no host port. The API sets `CLAMAV_HOST=clamav` and `CLAMAV_PORT=3310`. Freshclam runs inside that official image when the container starts. The health check is `clamdcheck`, with a three-minute start period because the first signature load is slow.

Application behavior already implemented:

- Empty `CLAMAV_HOST` skips scanning. The diagnostic stays `malware_scanning_operational: false`.
- A configured host that refuses the connection raises `SCAN_UNAVAILABLE` and the upload is not saved.
- A response containing `FOUND` raises `MALWARE_DETECTED`.
- `CLAMAV_SCAN_TIMEOUT_SEC` defaults to 30.

When a daemon is actually running, the operator test is the EICAR string from eicar.org, submitted through the resume upload as a file that must be rejected. A clean text resume must be stored. This phase did not perform that test.

Resource limits are the Compose memory of the host, not a cgroup setting in the file. Add a `mem_limit` when the staging host size is known.
