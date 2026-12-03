# Phase 16.4-U — Safe C: storage recovery

**PARTIALLY EXECUTED — APPROVED ACTIONS ONLY**

**BLOCKED — SAFE RECOVERY INSUFFICIENT**

The owner approved actions 1, 2, 4, 5, 6, and 7. Those six actions were run. Action 3 (Empty Recycle Bin) was not run. No other cleanup was run. Docker was not pruned. No file was moved and no application installation was changed. `C:\ESD` and Temp were not deleted by hand. The ApplyX image was not built. Phase 16.4 stays open. Phase 17 stays on hold.

C: had 3.052 GB free at the pre-execution recheck and 4.562 GB free after the approved actions. D: stayed at 20.833 GB free. The 25 GB free-space target was not reached.

## Baseline before execution

| Check | Result | Exit |
| --- | --- | --- |
| C: free | 3.052 GB | 0 |
| D: free | 20.833 GB | 0 |
| Docker context | `desktop-linux` | 0 |
| `docker version` | Client and server 29.10.1 | 0 |
| `docker system df` | Images 17 / 12 active / 10.68 GB (1.398 GB reclaimable). Containers 17 / 8 running / 181.6 MB. Volumes 12 / 12 active / 475.9 MB. Build cache 35 / 2.444 GB | 0 |
| Resource counts | 17 containers, 8 running, 17 images, 12 volumes | 0 |
| `docker_data.vhdx` | 17,542,676,480 bytes (16.34 GB) | |
| `main\ext4.vhdx` | 100,663,296 bytes (0.09 GB) | |

Verified paths matched the audit, so execution continued:

| Tool | Verified value |
| --- | --- |
| pnpm store | `C:\Users\srajs\AppData\Local\pnpm\store\v11` |
| npm cache | `C:\Users\srajs\AppData\Local\npm-cache` |
| uv cache | `C:\Users\srajs\AppData\Local\uv\cache` |
| `go.exe` | `C:\Users\srajs\AppData\Local\Programs\go\bin\go.exe` |
| `GOCACHE` | `C:\Users\srajs\AppData\Local\go-build` |
| Disk Cleanup handlers | `Temporary Files` and `Windows ESD installation files` both present |

## Approved actions

Free space is the C: reading taken immediately before and after that action. Other processes were running, so a few megabytes of drift appear between actions.

| # | Action | Command | Exit | C: before | C: after | C: change | What the tool removed |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Temporary Files | Elevated `cleanmgr.exe /sagerun:6491` with `StateFlags6491=2` on Temporary Files only | 0 | 3.046 GB | 3.045 GB | 0 GB | Temp stayed 944,397,290 bytes. The handler keeps files used in the last 7 days, and the measured Temp files were newer than that |
| 2 | Windows ESD installation files | Elevated `cleanmgr.exe /sagerun:6492` with `StateFlags6492=2` on that handler only | 0 | 3.045 GB | 3.046 GB | 0 GB | `C:\ESD` stayed 4,843,499,488 bytes. The handler has no folder list and did not remove it. The folder was not deleted by hand |
| 4 | pnpm store | `pnpm store prune` | 0 | 3.041 GB | 4.000 GB | +0.959 GB | pnpm reported 23,263 files, 785 MB, and 593 packages. Store path matched. The store directory measured 828,969,530 bytes before and 12,288 bytes after |
| 5 | npm cache | `npm cache clean --force` | 0 | 4.000 GB | 4.002 GB | +0.002 GB | Cache directory 129,174,317 bytes to 127,121,868 bytes. Global packages under `AppData\Roaming\npm` were not removed. The leftover cache directory was not deleted by hand |
| 6 | uv cache | `uv cache clean` | 0 | 4.002 GB | 4.273 GB | +0.271 GB | uv reported 28,068 files (1.0 GiB). Cache directory 1,103,638,175 bytes to 0. C: rose by 0.271 GB because much of that cache was hard-linked to files that remain elsewhere |
| 7 | Go build cache | `& "$env:LOCALAPPDATA\Programs\go\bin\go.exe" clean -cache` | 0 | 4.273 GB | 4.562 GB | +0.289 GB | `go-build` 308,616,092 bytes to 228 bytes |

D: was 20.833 GB free after every action.

An earlier unelevated attempt to set the Disk Cleanup flags was denied by Windows (`Requested registry access is not allowed`). That attempt did not select a category and did not change free space. The elevated run above is the one that selected the two approved categories. Both `StateFlags6491` and `StateFlags6492` were removed after their runs.

Action 3 was not approved and was not run. Recycle Bin was not emptied.

## Final verification

| Check | Before | After |
| --- | --- | --- |
| C: free | 3.052 GB at recheck; 3.046 GB immediately before action 1 | 4.562 GB (4,898,099,200 bytes) |
| D: free | 20.833 GB | 20.833 GB (22,369,480,704 bytes) |
| Docker context | `desktop-linux` | `desktop-linux` |
| `docker version` | Client and server 29.10.1 | Client and server 29.10.1, exit 0 |
| Images | 17 total, 12 active, 10.68 GB | 17 total, 12 active, 10.68 GB |
| Containers | 17 total, 8 running, 181.6 MB | 17 total, 8 running, 181.6 MB |
| Volumes | 12 total, 12 active, 475.9 MB | 12 total, 12 active, 477.6 MB |
| Build cache | 35 items, 2.444 GB | 35 items, 2.444 GB |
| `docker_data.vhdx` | 17,542,676,480 bytes | 17,542,676,480 bytes |
| `main\ext4.vhdx` | 100,663,296 bytes | 100,663,296 bytes |

Volume usage rose by about 1.7 MB while other containers continued running. This phase did not run a Docker write, prune, or delete.

Protected resources checked after the actions:

| Resource | Before | After |
| --- | --- | --- |
| Cursor `state.vscdb` | 28,107,386,880 bytes | 28,109,176,832 bytes. Cursor was open and wrote about 1.8 MB. This phase did not open or vacuum the database |
| Devin `sessions.db` | 1,082,810,368 bytes | 1,082,810,368 bytes |
| CareerNexa `userdata-qemu.img` | 6,442,450,944 bytes | 6,442,450,944 bytes |
| Both Docker VHDX files | Unchanged, as listed above | Unchanged |

Also left untouched: `C:\xampp` and this repository, `AppData\Local\ApplyXAI`, Codex runtime data, CareerNexa backups, Android SDK, nteract environments, Playwright browsers, Windows system files, Program Files, the WSL system disk, installed applications, and the Recycle Bin.

## Stage status

| Stage | Status |
| --- | --- |
| Approved actions 1, 2, 4, 5, 6, 7 | Executed. Exits 0. Combined C: gain about 1.51 GB |
| Action 3 and every other cleanup | Not run |
| Docker resources | Unchanged counts. Both VHDX lengths unchanged |
| Free-space target | Not reached. C: has 4.562 GB free, below 25 GB |
| ApplyX image build | Not run |
| Phase 16.4 | Open |
| Phase 17 | On hold |
