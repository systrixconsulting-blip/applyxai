# Phase 16.4-W — Alternative storage and build environment

**ANALYSIS COMPLETE — NO CHANGES MADE**

**BLOCKED — OWNER DECISION REQUIRED**

No partition was resized. No file was moved or deleted. Docker settings and both VHDX files were left as they are. Cursor, the Android SDK, CareerNexa, and other project data were not modified. Nothing was installed, uninstalled, provisioned, built, or pushed. Phase 16.4 stays open. Phase 17 stays on hold.

## Recommended path

Validate the staging image on a separate computer that has its own Docker engine and at least 30 GB free on the drive that holds Docker's data. Copy only the ApplyX AI repository. Do not repartition this SSD, and do not move the shared Docker disk.

Evidence for that choice:

- This machine has one internal SSD. Unallocated space is 1.08 MB, and D: begins immediately after C:, so C: cannot grow without moving D:.
- No external disk is connected.
- The staging image export already failed with no space left on the device while C: was nearly full. C: now has 4.548 GB free. The shared Docker data disk is 16.34 GB and holds other projects' containers.
- Phase 16.4-V found no supported WSL 2 disk relocation that is safe for those other projects.
- A hosted staging computer, hostname, and SSH target are still missing from Phase 16.2-R. This phase did not create them.

The owner has to choose the separate computer or an approved new disk. This report does not provision either one.

## Baseline

| Check | Result |
| --- | --- |
| C: | BOOTCAMP, NTFS, Healthy, 222.14 GB, 4.548 GB free |
| D: | New Volume, NTFS, Healthy, 104.72 GB, 20.833 GB free |
| Docker engine | WSL 2. `settings-store.json` has `EngineTypeWindows=wsl2`. The only WSL distribution is `docker-desktop` |
| Docker data disk | `docker_data.vhdx`, 17,542,676,480 bytes (16.34 GB), on C: |
| Docker system disk | `main\ext4.vhdx`, 100,663,296 bytes (0.09 GB), on C: |
| Shared use | Eight containers from other projects were running during Phase 16.4-V |
| ApplyX staging image | Not built. Tag `applyxai-staging-api:phase16.4` was never created |

## Stage 1 — Windows partition feasibility

Read-only `Get-Disk`, `Get-Partition`, and `Get-Volume` were used. `Get-PartitionSupportedSize` was denied without an administrator token, so Windows did not report a shrink minimum. The partition map is enough to answer the layout question. No partition command that writes was run.

One physical disk is present: Apple APPLE SSD AP0512, SSD, SCSI, GPT, Healthy, 465.92 GB. Allocated size equals the disk size. The gap after the last partition is 1,134,592 bytes (1.08 MB).

| Order | Partition | Start | Size | Role |
| --- | --- | --- | --- | --- |
| 1 | EFI System | 0 GB | 0.293 GB | System partition. No drive letter |
| 2 | GPT type `7C3457EF-0000-11AA-AA11-00306543ECAC` | 0.293 GB | 129.454 GB | Apple APFS partition. No drive letter |
| 3 | Microsoft basic data | 129.747 GB | 9.312 GB | No drive letter. Sits immediately before C: |
| 4 | C: BOOTCAMP | 139.061 GB | 222.136 GB | Boot volume |
| 5 | D: New Volume | 361.196 GB | 104.723 GB | Last partition |

C: cannot be extended from the space that exists today. Windows extends a volume only into unallocated space immediately after that volume. The next region after C: is D:, not unallocated space. The 1.08 MB at the end of the disk is after D:, so it is not adjacent to C:.

Shrinking D: from its end would create unallocated space after D:. That space would still not touch C:. Giving it to C: requires moving the D: partition. The unlabeled 9.312 GB partition before C: is also not unallocated space. Using it would mean deleting or moving a partition on a Boot Camp disk that also holds macOS APFS. That was not done.

## Stage 2 — External storage

`Win32_DiskDrive` lists one disk, the internal Apple SSD, interface SCSI, media type fixed. `Get-Disk` reports the same disk, bus type SCSI, and no USB disk. The connected USB devices are host controllers and Apple composite devices, not a mass-storage volume.

| Question | Result |
| --- | --- |
| External drive present | No |
| Capacity, free space, filesystem, connection | None to report |
| Suitable for the WSL 2 Docker data disk | No drive is available. A removable disk is a poor place for the live Docker VHDX because disconnect, sleep, or a slow link interrupts every container on this engine |
| Suitable for a copy of staging artifacts | No drive is connected. A later approved external SSD could hold a repository copy or an exported image file. It was not connected or formatted |

## Stage 3 — Dedicated storage

| Source | Could a new volume be created now? | Capacity |
| --- | --- | --- |
| Additional physical SSD | No device is installed. Adding one is new hardware and was not done | Not present |
| Existing unallocated capacity | No. 1.08 MB cannot hold an image build | 1.08 MB |
| Approved external SSD | None is connected | Not present |

The build needs a drive with at least 30 GB free that is not this shared C: Docker disk. That is the estimate in Stage 4. D: has 20.833 GB free and already holds other project folders, so it is not that drive.

## Stage 4 — Docker build requirements

The image was not built. Sizes below are from the files and from the earlier failed build, not from a new image ID.

`backend/Dockerfile.staging` uses `python:3.12-slim`, installs `build-essential` and `libpq-dev`, then installs `requirements.txt` (25 lines) and `backend/requirements.txt` (42 lines) with `pip install --no-cache-dir`. The compiler packages stay in the image. The dependency set includes FastAPI, Celery, Playwright's Python package, PyMuPDF, ONNX Runtime OCR, NumPy, Pillow, and the LangChain packages. `COPY backend` sends the backend tree, measured at 10,744,297 bytes. `.dockerignore` excludes `.git`, virtual environments, `node_modules`, `frontend/dist`, `storage`, `.env`, `deploy/secrets`, `deploy/staging.env`, PEM files, and database files. The build context is small. Context size is not the constraint.

The first build in Phase 16.4 failed on a requirements path. The Dockerfile was corrected. The retry completed pip and then failed while exporting:

`failed to create temp dir: mkdir /var/lib/desktop-containerd/daemon/tmpmounts/...: input/output error`

The next attempt stopped with `ENOSPC: no space left on device`. No image ID or image size was produced. After that failure, C: had about 4.52 GB free. It now has 4.548 GB free. Another export on this disk is expected to fail the same way.

`docker-compose.staging.yml` is not part of the image build. It later pulls `alpine:3.20`, `postgres:16.11-alpine`, `redis:7.4.2-alpine`, `clamav/clamav:1.4`, and `nginx:1.27.4-alpine`, and it creates four named volumes: `staging-pg`, `staging-redis`, `staging-storage`, and `staging-runtime`. ClamAV has no volume, so a later runtime would write its database into the container layer. Those pulls and volumes were not started. They need space beyond the application image.

| Requirement | Estimate | Basis |
| --- | --- | --- |
| Image build | At least 25 GB free on the Docker data drive, 30 GB preferred | The export already failed below 5 GB free. The existing data disk is 16.34 GB and already holds other projects. The final image size is unknown because export did not finish. The compiler toolchain and ONNX, PDF, and numeric libraries make a multi-gigabyte image plausible |
| Container runtime | Add the five public images and four volumes on top of the application image. ClamAV's database is the large runtime writer | Not pulled. Do not start the stack until the image build has passed and a separate engine has the free space |
| Logs and temporary files | 2 GB beyond the image and volume data | BuildKit export and container logs were the failure point on this host |
| Safe reserve | 10 GB free after the build | Keeps the data disk from filling during a later container start |

A clean engine can meet this with 30 GB free. This engine cannot: C: has 4.548 GB free, and the data disk is shared.

## Stage 5 — Alternative build environments

Nothing was provisioned. Costs are not known because no provider, region, or machine was selected. Phase 16.2-R remains **BLOCKED — INFRASTRUCTURE NOT PROVIDED**: there is no staging computer, host address, hostname, or verified SSH target.

| Environment | Minimum for this image build | Security | What must be copied | Cost | Risk | Can it test the current staging files? |
| --- | --- | --- | --- | --- | --- | --- |
| Separate Windows machine | Docker Desktop, WSL 2, 2 CPUs, 4 GB RAM, 30 GB free on the Docker drive. 8 GB RAM is safer if the later Compose stack is run | Its own Docker data disk. Do not copy this machine's Docker VHDX, Cursor state, CareerNexa emulator, or secrets. Context stays a local desktop context | The ApplyX repository only. `.dockerignore` already excludes secrets and `.env` | No quote. Only an existing machine, if the owner has one | A shared family or office PC can repeat this disk conflict | Yes. The same `backend/Dockerfile.staging` and tag command can run there |
| Dedicated Linux machine | Docker Engine, linux/amd64, 2 CPUs, 4 GB RAM, 30 GB free. 8 GB RAM if ClamAV and Compose are added later | Non-root Docker use or a dedicated user. No production DNS change. Secrets stay out of the build context | The repository only | No quote | Must be linux/amd64 to match the intended image. An ARM host would not validate this image without emulation | Yes. The Dockerfile is a Linux image |
| Cloud staging host | Same as the Linux row, plus the nine Phase 16.2 gates before any hosted deployment | No public HTTP until TLS and the hostname exist. Do not use CareerNexa keys | The repository only, after the host exists | Not incurred. Unknown until a provider and size are chosen | Creating an account or a VM would be a new charge and was not done | Yes, for the image build, once a host exists. Hosted deployment stays blocked |
| Disposable VM on this PC | A virtual disk of at least 30 GB | Isolated from the shared Docker engine | The repository only | Local only, but the disk does not fit | C: has 4.548 GB free and D: has 20.833 GB free. A 30 GB virtual disk does not fit on either volume with a reserve | No, not on this computer |

## Stage 6 — Decision

| Stage | Result |
| --- | --- |
| Partition inspection | C: cannot be extended. D: would have to be moved. Not done |
| External drives | None connected |
| Dedicated volume | No unallocated or external capacity |
| Image build on this Docker engine | Still blocked. Prior export failed with no space left |
| Separate build machine | Feasible only after the owner supplies one with 30 GB free and its own Docker data |
| ApplyX image | Not built |
| Phase 16.4 | Open |
| Phase 17 | On hold |
