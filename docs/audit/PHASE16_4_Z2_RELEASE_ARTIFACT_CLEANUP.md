# Phase 16.4-Z2 — Release artifact cleanup

**EXECUTED 2026-12-03 — Owner approved D–J. A, B, C kept.**

Owner approved candidate letters D–J. Items D, E, F (six workers), G, H, I, and J were deleted after size and SHA-256 re-verification against the table above. A (`dist\ApplyXAI-Desktop-Setup.exe`), B (`dist\ApplyXAI-Desktop-Windows.zip`), and C (`dist\agent-worker.exe`) were not touched. Candidate K and every file outside the D–J list stayed. Docker resources and other projects were not touched. Total removed: 1,011,872,921 bytes (0.94 GB). Phase 16.4 stays open. Phase 17 stays on hold.

The requested analysis file `docs/audit/PHASE16_4_Y_RELEASE_ARTIFACT_RETENTION_ANALYSIS.md` is not in the repository. Verification used `docs/audit/PHASE16_4_Y_RELEASE_ARTIFACT_RETENTION.md`.

## Baseline

| Check | Result |
| --- | --- |
| Repository | `C:\xampp\htdocs\applyxainew` |
| `VERSION` | `1.2.22` |
| C: free | 5,137,141,760 bytes (4.784 GB) |
| D: free | 22,369,480,704 bytes (20.833 GB) |

The versioned installer and the December worker are still present:

| Retained file | Bytes | SHA-256 |
| --- | --- | --- |
| `dist\ApplyXAI-Desktop-Setup-v1.2.22.exe` | 246,122,825 | `0D9FB1F089B474913D91C7149BB19506FEEB524493FDFBEC374925FC3FDD714C` |
| `dist\agent-worker-v1.2.22.exe` | 78,345,225 | `22EE57AC5A6ED53E5BCEB30A482979646DB470188DC639E229038F231A528290` |
| `dist\win-unpacked\ApplyXAI.exe` | 188,867,584 | Not a deletion target |
| `dist\ApplyXAI-Launch.bat` | 295 | Not a deletion target |

## Verification

Every compared pair matched. Hashes were recomputed in this phase.

| ID | Candidate | Bytes | SHA-256 | Retained copy |
| --- | --- | --- | --- | --- |
| A | `dist\ApplyXAI-Desktop-Setup.exe` | 246,122,825 | `0D9FB1F0…DD714C` | Same hash as the versioned 1.2.22 installer |
| B | `dist\ApplyXAI-Desktop-Windows.zip` | 246,128,472 | Not hashed. Its only entry is `ApplyXAI-Desktop-Setup.exe`, uncompressed length 246,122,825 | The installer above. The zip can be recreated with `Compress-Archive` |
| C | `dist\agent-worker.exe` | 78,345,225 | `22EE57AC…528290` | Same hash as `dist\agent-worker-v1.2.22.exe` and `desktop\resources\agent-worker-v1.2.22.exe` |
| D | `dist\.build-cache\agent-worker.exe` | 75,639,518 | `88C8E0AF…7F9EC2` | Same hash as E |
| E | `dist\.build-cache\agent-worker-v1.2.22.exe` | 75,639,518 | `88C8E0AF…7F9EC2` | Same hash as `dist\win-unpacked\resources\agent-worker-v1.2.22.exe` |
| F | `dist\.build-cache\agent-worker-v1.2.16.exe` | 66,729,867 | `23F89DA6…1E0B96` | `desktop\resources\agent-worker-v1.2.16.exe` |
| F | `dist\.build-cache\agent-worker-v1.2.17.exe` | 66,733,292 | `0B7D62B9…3910DF` | `desktop\resources\agent-worker-v1.2.17.exe` |
| F | `dist\.build-cache\agent-worker-v1.2.18.exe` | 66,735,297 | `978860E3…57FA1A` | `desktop\resources\agent-worker-v1.2.18.exe` |
| F | `dist\.build-cache\agent-worker-v1.2.19.exe` | 66,749,623 | `AA43E1E7…151E29` | `desktop\resources\agent-worker-v1.2.19.exe` |
| F | `dist\.build-cache\agent-worker-v1.2.20.exe` | 66,753,369 | `D6D630CF…CAAEB2` | `desktop\resources\agent-worker-v1.2.20.exe` |
| F | `dist\.build-cache\agent-worker-v1.2.21.exe` | 66,756,224 | `4BB651A3…D3C8E` | `desktop\resources\agent-worker-v1.2.21.exe` |
| G | `dist\agent-worker-v1.2.14.exe` | 66,727,430 | `1D176BAB…E59EE0` | `desktop\resources\agent-worker-v1.2.14.exe` |
| H | `dist\desktop-build-v1214\ApplyXAI-Desktop-Setup-v1.2.14.exe` | 221,398,836 | `55A10506…2253D6` | `dist\ApplyXAI-Desktop-Setup-v1.2.14.exe`. The blockmap in that folder, 221,890 bytes, stays |
| I | `dist\desktop-build-v1215\ApplyXAI-Desktop-Setup-v1.2.15.exe` | 155,533,003 | `718D51EB…A0D2AD` | `dist\ApplyXAI-Desktop-Setup-v1.2.15.exe`. The 1.2.15 blockmap and the different 1.2.14 installer, 221,398,972 bytes, stay |
| J | `dist\desktop-build` | 16,476,944, from Phase 16.4-Y | Not a release hash | No `ApplyXAI.exe`. The folder is an incomplete output. The live launcher uses `dist\win-unpacked` |

F totals 400,457,672 bytes.

## Items that will not be deleted without a separate instruction

A and C match their retained files, but removing them hits a stop condition:

- `scripts/upload_desktop_chunks.ps1` reads `dist\ApplyXAI-Desktop-Setup.exe`.
- `scripts/upload_agent.ps1` names `ApplyXAI-Desktop-Setup.exe` and `ApplyXAI-Desktop-Windows.zip`.
- `scripts/build_desktop.ps1` verifies `dist\agent-worker.exe` and copies the stable installer name.
- `desktop/electron-builder.yml` copies `../dist/agent-worker.exe` into the package.

A and C stay. B is also named by `scripts/upload_agent.ps1`. It can be recreated from the installer, so it is waiting for an explicit yes rather than being included in a blanket A–J approval.

## Waiting for approval

No deletion has been run. Reply with the letters to remove. A and C will stay unless a later message says to remove those stable names and accept that the upload and build scripts need the files copied back first.

| ID | Path | Bytes | Proposed action |
| --- | --- | --- | --- |
| A | `dist\ApplyXAI-Desktop-Setup.exe` | 246,122,825 | Keep |
| B | `dist\ApplyXAI-Desktop-Windows.zip` | 246,128,472 | Delete only if you approve B by itself |
| C | `dist\agent-worker.exe` | 78,345,225 | Keep |
| D | `dist\.build-cache\agent-worker.exe` | 75,639,518 | Ready |
| E | `dist\.build-cache\agent-worker-v1.2.22.exe` | 75,639,518 | Ready |
| F | Six cache workers, 1.2.16 through 1.2.21 | 400,457,672 | Ready |
| G | `dist\agent-worker-v1.2.14.exe` | 66,727,430 | Ready |
| H | `desktop-build-v1214` 1.2.14 installer only | 221,398,836 | Ready. Blockmap stays |
| I | `desktop-build-v1215` 1.2.15 installer only | 155,533,003 | Ready. Blockmap and the other 1.2.14 installer stay |
| J | `dist\desktop-build` | 16,476,944 | Ready |

D through J, without A, B, and C, are 1,011,872,921 bytes (0.94 GB). Adding B raises that to 1,258,001,393 bytes (1.17 GB). C: would remain near 6 GB free. That does not reach 25 GB.

Candidate K and every file outside this list stay.

## Execution record

Executed on this workstation (D:/xampp/htdocs/applyxainew) on 2026-12-03 after owner selected D-J. Hashes recomputed pre-delete; all 11 files matched the Verification table exactly.

| ID | Deleted | Bytes |
| --- | --- | --- |
| D | dist/.build-cache/agent-worker.exe | 75,639,518 |
| E | dist/.build-cache/agent-worker-v1.2.22.exe | 75,639,518 |
| F | dist/.build-cache/agent-worker-v1.2.16.exe through v1.2.21.exe (6 files) | 400,457,672 |
| G | dist/agent-worker-v1.2.14.exe | 66,727,430 |
| H | dist/desktop-build-v1214/ApplyXAI-Desktop-Setup-v1.2.14.exe | 221,398,836 |
| I | dist/desktop-build-v1215/ApplyXAI-Desktop-Setup-v1.2.15.exe | 155,533,003 |
| J | dist/desktop-build (folder, 8 files) | 16,476,944 |

Kept and re-verified present after deletion: A (dist/ApplyXAI-Desktop-Setup.exe, 246,122,825), B (dist/ApplyXAI-Desktop-Windows.zip, 246,128,472), C (dist/agent-worker.exe, 78,345,225), retained v1.2.22 installer and worker, dist/win-unpacked/ApplyXAI.exe, and the v1214/v1215 blockmaps. Nothing else was removed.
