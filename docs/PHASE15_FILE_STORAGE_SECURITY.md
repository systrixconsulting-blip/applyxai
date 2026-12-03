# Phase 15 — File storage security

Resume download is `GET /api/resumes/{resume_id}/download`. The handler loads the resume through `resume_service.get_resume` for the authenticated user and returns the file with `nosniff` and `Cache-Control: private, no-store`. A missing file is `404`. Another candidate does not pass `get_resume` for a resume they do not own.

ClamAV settings exist (`CLAMAV_HOST`, `CLAMAV_PORT`, `CLAMAV_SCAN_TIMEOUT_SEC`). The host is empty in the local configuration. The admin diagnostic reports `malware_scanning_operational: false`. This phase does not claim malware protection.

A disposable 64-byte file was copied to a backup path, the source was removed, and the backup was copied back. The SHA-256 hashes matched. That file was not a user resume and was deleted afterward. User resume bytes in `storage/` were not copied or overwritten.

Private storage, authorization on download, and size and type checks remain the existing resume service behavior. Backup encryption of the file volume is an operator requirement and is not implemented as an application feature. See the backup document for the database restore that was actually performed.
