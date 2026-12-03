# Phase 16.4-Y — Release artifact retention

**ANALYSIS COMPLETE — NO CHANGES MADE**

No file was deleted, moved, compressed, overwritten, or archived. Docker resources and other projects were not modified. Phase 16.4 stays open. Phase 17 stays on hold.

Current product version is `1.2.22`, from `VERSION`, `desktop/package.json`, and `desktop/src/productVersion.ts`. `desktop/package-lock.json` still says `1.2.21`. There is no `latest.yml` update manifest in `dist`. An older version was not treated as obsolete only because its number is lower.

## Baseline

| Check | Result |
| --- | --- |
| C: free | 5,156,356,096 bytes (4.802 GB) |
| D: free | 22,369,480,704 bytes (20.833 GB) |
| Branch | `socialapp` |
| HEAD | `d2f6d08` Ship campus portal, desktop app, outreach, and production close-out. |
| Git short status | 320 lines |
| Repository | `C:\xampp\htdocs\applyxainew` |

`electron-builder` writes to `dist` and names the installer `ApplyXAI-Desktop-Setup-v${version}.exe`. `scripts/build_desktop.ps1` then copies that file to `dist\ApplyXAI-Desktop-Setup.exe`, copies `dist\agent-worker-v<version>.exe` to `dist\agent-worker.exe` and `desktop\resources\`, and makes `dist\ApplyXAI-Desktop-Windows.zip` from the stable setup file. The dev launcher `dist\ApplyXAI-Launch.bat` starts `dist\win-unpacked\ApplyXAI.exe`.

## Inventory

Timestamps are last-write times. Sizes are bytes.

| Path | Bytes | Version | Last write | Referenced by current metadata | Only copy found | Checksum |
| --- | --- | --- | --- | --- | --- | --- |
| `dist\ApplyXAI-Desktop-Setup-v1.2.22.exe` | 246,122,825 | 1.2.22 | 2026-10-30 18:32:19 | Yes. Versioned artifact name | Yes, apart from its stable alias | SHA-256 `0D9FB1F0…DD714C` |
| `dist\ApplyXAI-Desktop-Setup.exe` | 246,122,825 | 1.2.22 alias | 2026-10-30 18:32:19 | Yes. Build script and `scripts/upload_agent.ps1` | No | Same hash as the versioned 1.2.22 installer |
| `dist\ApplyXAI-Desktop-Setup-v1.2.22.exe.blockmap` | 247,631 | 1.2.22 | 2026-10-30 18:32:22 | Paired with that installer | Yes | Not a duplicate |
| `dist\ApplyXAI-Desktop-Windows.zip` | 246,128,472 | 1.2.22 zip | 2026-10-30 18:32:32 | Yes. Build script and upload script | The zip is unique. Its only entry is `ApplyXAI-Desktop-Setup.exe`, uncompressed length 246,122,825 | Entry length matches the installer. The zip bytes were not hashed |
| `dist\win-unpacked` | 475,849,017 | Packaged 2026-10-30 | 2026-10-30 18:31:43 | Yes. Launcher and the next build | Yes for this unpacked tree | Bundled workers hash to the October cache, not the December worker |
| `dist\ApplyXAI-Launch.bat` | 295 | Launcher | 2026-10-30 18:32:22 | Yes | Yes | Not applicable |
| `dist\builder-debug.yml` | 7,197 | Build record | 2026-10-30 18:32:22 | Build record | Yes at `dist` root | Not a duplicate |
| `dist\upload-chunks.log` | 97,544 | Upload record | 2026-11-03 12:55:06 | Operational record | Yes | Not a duplicate |
| `dist\upload-url.txt` | 1,696 | Upload record | 2026-10-31 00:37:56 | Operational record | Yes | Contents were not printed |
| `dist\agent-worker-v1.2.22.exe` | 78,345,225 | 1.2.22 | 2026-12-01 21:14:57 | Yes. Next build input | No | SHA-256 `22EE57AC…528290` |
| `dist\agent-worker.exe` | 78,345,225 | 1.2.22 alias | 2026-12-01 21:14:57 | Yes. `electron-builder.yml` extra resource | No | Same hash as the versioned 1.2.22 worker and `desktop\resources\agent-worker-v1.2.22.exe` |
| `dist\agent-worker-v1.2.14.exe` | 66,727,430 | 1.2.14 | 2026-10-19 02:41:20 | No current extra-resource version | No | Same hash as `desktop\resources\agent-worker-v1.2.14.exe` |
| `dist\.build-cache\agent-worker-v1.2.22.exe` | 75,639,518 | October 1.2.22 worker | 2026-10-30 18:31:04 | Build script calls this directory a developer cache | No | SHA-256 `88C8E0AF…7F9EC2`, same as `dist\win-unpacked\resources\agent-worker-v1.2.22.exe` |
| `dist\.build-cache\agent-worker.exe` | 75,639,518 | Same October worker | 2026-10-30 18:31:04 | Same cache | No | Same hash as the cache's versioned 1.2.22 file |
| `dist\.build-cache\agent-worker-v1.2.16.exe` through `v1.2.21.exe` | 66,729,867 to 66,756,224 | 1.2.16–1.2.21 | 2026-10-23 to 2026-10-24 | Not the current extra-resource version | No | Each matches the same filename under `desktop\resources` |
| `dist\desktop-build` | 16,476,944 | Incomplete output | 2026-10-19 02:28:10 | Fallback directory name only | The directory is unique and has no `ApplyXAI.exe` | Not a release |
| `dist\desktop-build-v1214\ApplyXAI-Desktop-Setup-v1.2.14.exe` | 221,398,836 | 1.2.14 | 2026-10-19 02:42:49 | No | No | Same hash as `dist\ApplyXAI-Desktop-Setup-v1.2.14.exe` |
| `dist\desktop-build-v1214\ApplyXAI-Desktop-Setup-v1.2.14.exe.blockmap` | 221,890 | 1.2.14 | 2026-10-19 02:42:51 | Paired blockmap | Yes. The root 1.2.14 installer has no blockmap | Not hashed |
| `dist\desktop-build-v1214\win-unpacked` | 437,939,021 | Unpacked 1.2.14 tree | 2026-10-19 02:42:18 | No | Yes for that tree | Not compared byte for byte with the current unpacked app |
| `dist\desktop-build-v1215\ApplyXAI-Desktop-Setup-v1.2.15.exe` | 155,533,003 | 1.2.15 | 2026-10-19 02:51:24 | No | No | Same hash as `dist\ApplyXAI-Desktop-Setup-v1.2.15.exe` |
| `dist\desktop-build-v1215\ApplyXAI-Desktop-Setup-v1.2.15.exe.blockmap` | 160,884 | 1.2.15 | 2026-10-19 02:51:27 | Paired blockmap | Yes. The root 1.2.15 installer has no blockmap | Not hashed |
| `dist\desktop-build-v1215\ApplyXAI-Desktop-Setup-v1.2.14.exe` | 221,398,972 | Different 1.2.14 bytes | 2026-10-19 02:50:31 | No | Yes | Size differs from the root 1.2.14 installer |
| `dist\desktop-build-v1215\ApplyXAI-Desktop-Setup-v1.2.14.exe.blockmap` | 221,966 | That variant | 2026-10-19 02:50:35 | Paired blockmap | Yes | Not hashed |
| `dist\desktop-build-v1215\win-unpacked` | 371,211,981 | Unpacked tree | 2026-10-19 02:50:53 | No | Yes for that tree | Not proven identical to another tree |
| `dist\ApplyXAI-Desktop-Setup-v1.2.13.exe` | 221,394,818 | 1.2.13 | 2026-10-19 02:27:44 | No | Yes in the locations checked | No blockmap beside it |
| `dist\ApplyXAI-Desktop-Setup-v1.2.14.exe` | 221,398,836 | 1.2.14 | 2026-10-19 02:42:49 | No | No. Duplicate is inside `desktop-build-v1214` | SHA-256 `55A10506…2253D6` |
| `dist\ApplyXAI-Desktop-Setup-v1.2.15.exe` | 155,533,003 | 1.2.15 | 2026-10-19 02:51:24 | No | No. Duplicate is inside `desktop-build-v1215` | SHA-256 `718D51EB…A0D2AD` |
| `dist\ApplyXAI-Desktop-Setup-v1.2.16.exe` | 221,402,828 | 1.2.16 | 2026-10-23 09:21:34 | No | No | SHA-256 `F69B5067…9972A4`, same as `D:\ApplyXAI-Desktop-Setup-v1.2.16.exe` |
| `dist\ApplyXAI-Desktop-Setup-v1.2.16.exe.blockmap` through `v1.2.21.exe.blockmap` | 221,034 to 222,732 | 1.2.16–1.2.21 | Same time as each installer | Paired with that installer | Yes for each blockmap | Not hashed |
| `dist\ApplyXAI-Desktop-Setup-v1.2.17.exe` | 221,411,096 | 1.2.17 | 2026-10-23 09:52:05 | No | Yes | Not a verified duplicate |
| `dist\ApplyXAI-Desktop-Setup-v1.2.18.exe` | 221,413,899 | 1.2.18 | 2026-10-23 11:42:51 | No | Yes | Not a verified duplicate |
| `dist\ApplyXAI-Desktop-Setup-v1.2.19.exe` | 221,439,888 | 1.2.19 | 2026-10-24 00:25:03 | No | Yes | Not a verified duplicate |
| `dist\ApplyXAI-Desktop-Setup-v1.2.20.exe` | 221,454,688 | 1.2.20 | 2026-10-24 01:01:13 | No | Yes | Not a verified duplicate |
| `dist\ApplyXAI-Desktop-Setup-v1.2.21.exe` | 221,458,732 | 1.2.21 | 2026-10-24 01:25:36 | No | Yes | Not a verified duplicate |

The December 1.2.22 worker is not the worker inside the October installer. `dist\win-unpacked\resources\agent-worker.exe` hashes to the October cache file, 75,639,518 bytes. `dist\agent-worker.exe` hashes to the December file, 78,345,225 bytes.

`desktop\resources` also holds worker builds from 1.2.3 through 1.2.13 and 1.2.5 through 1.2.12 that were not found under `dist`. Those files were not classified for deletion. The current builder reads `desktop\resources\agent-worker-v1.2.22.exe` only.

D: also has other setup files whose sizes do not match the current `dist` installers. They were not hashed, and they were not classified as copies.

## Classification

| Class | Artifacts |
| --- | --- |
| CURRENT | Versioned 1.2.22 installer and its blockmap. December `dist\agent-worker-v1.2.22.exe`. `dist\win-unpacked`. `dist\ApplyXAI-Launch.bat` |
| RETAIN | Root installers 1.2.13, 1.2.14, 1.2.15, 1.2.17, 1.2.18, 1.2.19, 1.2.20, and 1.2.21, with their blockmaps where present. The distinct 1.2.14 installer and blockmap inside `desktop-build-v1215`. Blockmaps that exist only inside `desktop-build-v1214` and `desktop-build-v1215`. Both historical `win-unpacked` trees. `builder-debug.yml`, `upload-chunks.log`, and `upload-url.txt` |
| ARCHIVE CANDIDATE | None with an approved archive location. D: is already in use and has 20.833 GB free. It was not selected as an archive |
| DELETE CANDIDATE | Verified duplicates and one incomplete directory, listed below. Not removed |
| UNKNOWN | None of the inspected `dist` artifacts lacked enough evidence for one of the classes above |

## Active environment

| Path | Measured in Phase 16.4-X | Running use | Removal |
| --- | --- | --- | --- |
| `venv` | 404,635,456 bytes | PID 9320: `venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload --port 8010` | Not removed. Recreating it later requires reinstalling dependencies and would recover about 386 MB only after that reinstall |
| `frontend\node_modules` | 472,527,200 bytes | PID 7564: Vite from `frontend\node_modules\vite\bin\vite.js` | Not removed. Recreating it later requires `npm ci` and would recover about 451 MB only after that reinstall |

Together they are about 877 MB. They are required by the processes running now.

## Owner decisions

Nothing below was done. Approving an item in a later phase is the only authorization to remove it.

| Decision | Path | Bytes | Consequence if removed |
| --- | --- | --- | --- |
| A | `dist\ApplyXAI-Desktop-Setup.exe` | 246,122,825 | Byte-identical to the versioned 1.2.22 installer. The upload script and the next build expect this stable name. Restore it with a copy before using those scripts |
| B | `dist\ApplyXAI-Desktop-Windows.zip` | 246,128,472 | Zip of that same installer. `Compress-Archive` can recreate it from the installer. The upload script also names this zip |
| C | `dist\agent-worker.exe` | 78,345,225 | Byte-identical to `dist\agent-worker-v1.2.22.exe` and the 1.2.22 resource file. `electron-builder.yml` reads this stable path. The build script recreates it from the versioned worker |
| D | `dist\.build-cache\agent-worker.exe` | 75,639,518 | Byte-identical to the cache's versioned October 1.2.22 worker |
| E | `dist\.build-cache\agent-worker-v1.2.22.exe` | 75,639,518 | Byte-identical to the worker inside `dist\win-unpacked`. This is the October worker, not the December worker |
| F | `dist\.build-cache\agent-worker-v1.2.16.exe` through `v1.2.21.exe` | 400,457,672 | Each matches `desktop\resources` of the same name. The current builder version is 1.2.22, so these are not the file it reads. The resources copies remain |
| G | `dist\agent-worker-v1.2.14.exe` | 66,727,430 | Same hash as `desktop\resources\agent-worker-v1.2.14.exe` |
| H | `dist\desktop-build-v1214\ApplyXAI-Desktop-Setup-v1.2.14.exe` | 221,398,836 | Same hash as the root 1.2.14 installer. Keep that folder's blockmap. It is the only 1.2.14 blockmap |
| I | `dist\desktop-build-v1215\ApplyXAI-Desktop-Setup-v1.2.15.exe` | 155,533,003 | Same hash as the root 1.2.15 installer. Keep that folder's 1.2.15 blockmap and its different 1.2.14 installer |
| J | `dist\desktop-build` | 16,476,944 | Incomplete output. No `ApplyXAI.exe`. The launcher uses `dist\win-unpacked` |
| K | `dist\ApplyXAI-Desktop-Setup-v1.2.16.exe` | 221,402,828 | Same hash as `D:\ApplyXAI-Desktop-Setup-v1.2.16.exe`. D: is not a managed archive. Keep the `dist` blockmap |

Approving A through J removes 1,582,469,443 bytes (1.47 GB). Adding K removes 1,803,872,271 bytes (1.68 GB). C: would remain near 6.3 GB or 6.5 GB free. That does not reach 25 GB.

Do not approve removal of the versioned 1.2.22 installer, the December versioned worker, `dist\win-unpacked`, the launcher, the unique historical installers, the only blockmaps, or the distinct 1.2.14 bytes inside `desktop-build-v1215`.

## Stage status

| Stage | Result |
| --- | --- |
| Inventory and hashes | Done |
| Retention classes | Done |
| `venv` and `frontend\node_modules` | In use. Not removed |
| Cleanup | Not started. Waiting for the owner to approve items by letter |
| 25 GB free | Not available |
| Phase 16.4 | Open |
| Phase 17 | On hold |
