# Phase 16.4-U — Storage recovery baseline

The full record is `docs/audit/PHASE16_4_U_SAFE_STORAGE_RECOVERY.md`.

Status: **PARTIALLY EXECUTED — APPROVED ACTIONS ONLY**. **BLOCKED — SAFE RECOVERY INSUFFICIENT**.

Approved actions 1, 2, 4, 5, 6, and 7 were run. Action 3 was not run. C: went from 3.052 GB free to 4.562 GB free. D: stayed at 20.833 GB free. That is below the 25 GB target. The ApplyX image was not built. Phase 16.4 stays open and Phase 17 stays on hold.

Docker context remains `desktop-linux`. Client and server remain 29.10.1. Counts remain 17 images, 17 containers, 12 volumes, and 35 build-cache records (2.444 GB). Both VHDX files are the same length as before the cleanup.
