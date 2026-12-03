# Phase 16.4-T — C: drive storage analysis

No files were deleted or moved. Docker resources were not changed. Free space was not recovered. Phase 16.4 stays open. Phase 17 stays on hold.

## Baseline

| Drive | Capacity | Free at start | Free after this read-only scan |
| --- | --- | --- | --- |
| C: BOOTCAMP, NTFS, Healthy | 222.14 GB | 3.09 GB | 3.07 GB |
| D: New Volume, NTFS, Healthy | 104.72 GB | 20.83 GB | 20.83 GB |

Docker context is `desktop-linux`. `docker version` exited 0: client and server 29.10.1, linux/amd64. No Docker cleanup command was run.

| Docker file | Size |
| --- | --- |
| `C:\Users\srajs\AppData\Local\Docker\wsl\disk\docker_data.vhdx` | 16.34 GB |
| `C:\Users\srajs\AppData\Local\Docker\wsl\main\ext4.vhdx` | 0.09 GB |

## Largest folders

Requested locations, measured with read-only `robocopy /L`. `C:\Windows\Temp` returned access denied. `C:\Users\srajs\Desktop` and `C:\Users\srajs\Pictures` are not the active folders. Windows points Desktop, Documents, and Pictures at OneDrive.

| Path | Size |
| --- | --- |
| `C:\Users\srajs\AppData` | 104.43 GB |
| `C:\Users\srajs\AppData\Local` | 68.06 GB |
| `C:\Users\srajs\AppData\Roaming` | 36.35 GB |
| `C:\Windows` | 22.47 GB |
| `C:\Program Files` | 22.00 GB |
| `C:\xampp` | 12.22 GB |
| `C:\Users\srajs\.android` | 9.36 GB |
| `C:\Program Files (x86)` | 9.24 GB |
| `C:\ProgramData` | 5.87 GB |
| `C:\Users\srajs\Documents` | 3.21 GB, almost all `Documents\Codex` |
| `C:\Users\srajs\AppData\Local\Temp` | 0.88 GB |
| `C:\Users\srajs\OneDrive` | 0.09 GB |
| `C:\Users\srajs\OneDrive\Desktop` | 0.02 GB |
| `C:\Users\srajs\OneDrive\Documents` | 0.04 GB |
| `C:\Users\srajs\OneDrive\Pictures` | 0.02 GB |
| `C:\Users\srajs\Downloads` | under 1 MB |
| `C:\Users\srajs\Videos` | under 1 MB |

Largest children inside those trees:

| Path | Size | Class |
| --- | --- | --- |
| `AppData\Roaming\Cursor\User` | 27.17 GB | C. Almost entirely one database |
| `AppData\Local\Docker` | 16.44 GB | E |
| `AppData\Local\.android` is under the profile; `\.android\avd` | 9.35 GB | Other-project emulator data. Do not touch |
| `AppData\Local\Android\Sdk` | 7.37 GB | C. Android SDK |
| `AppData\Local\Programs` | 7.87 GB | Installed apps. Do not uninstall automatically |
| `AppData\Local\nteract\envs` | 6.30 GB | G |
| `AppData\Local\pnpm\store` | 5.46 GB | C. Package store |
| `AppData\Local\ms-playwright` | 3.28 GB | C. Browser binaries used by tests |
| `\.gradle` | 2.86 GB | C |
| `AppData\Local\Google` | 2.22 GB | C |
| `AppData\Local\rattler` | 2.63 GB | C |
| `AppData\Roaming\Devin` | 2.06 GB | C |
| `AppData\Local\ApplyXAI` | 1.59 GB | D |
| `\.rustup` | 1.58 GB | C |
| `go` | 1.47 GB | C |
| `\.cursor` | 1.66 GB | C. Editor extensions |
| `\.codex` | 1.87 GB | C |
| `AppData\Roaming\npm` | 1.25 GB | C |
| `\.cache` | 1.08 GB | C |
| `AppData\Local\uv` | 1.03 GB | C |
| `AppData\Local\CareerNexa-backups` | 1.17 GB | Other project. Do not touch |
| `AppData\Roaming\undetected_chromedriver` | 1.17 GB | C |

`AppData\Local\Programs` includes Docker Desktop 3.21 GB, Cursor 1.96 GB, and Devin 1.16 GB. Those are application installs, not loose files.

## Largest files

The scan walked readable files on C: and skipped reparse points. Inaccessible directories were skipped. Sizes are the file length. Purpose comes from the path only. Contents were not opened.

| GB | Modified | Path | Purpose |
| --- | --- | --- | --- |
| 26.17 | 2026-12-03 | `C:\Users\srajs\AppData\Roaming\Cursor\User\globalStorage\state.vscdb` | Cursor global state database |
| 16.34 | 2026-12-03 | `C:\Users\srajs\AppData\Local\Docker\wsl\disk\docker_data.vhdx` | Docker data disk |
| 13.34 | 2026-12-03 | `C:\pagefile.sys` | Windows page file |
| 6.00 | 2026-11-16 | `C:\Users\srajs\.android\avd\careernexa_r2.avd\userdata-qemu.img` | CareerNexa emulator disk |
| 3.83 | 2026-11-09 | `C:\ESD\Windows\sources\install.esd` | Windows setup image |
| 3.01 | 2026-11-16 | `C:\Users\srajs\AppData\Local\Android\Sdk\system-images\android-30\google_apis\x86_64\system.img` | Android system image |
| 2.00 | 2026-11-25 | `C:\Users\srajs\.android\avd\careernexa_r2.avd\snapshots\default_boot\ram.img` | CareerNexa emulator snapshot |
| 1.27 | 2026-11-28 | `C:\Users\srajs\.android\avd\careernexa_r2.avd\userdata-qemu.img.qcow2` | CareerNexa emulator overlay |
| 1.01 | 2026-10-26 | `C:\Users\srajs\AppData\Roaming\Devin\cli\sessions.db` | Devin session database |
| 0.76 | 2026-11-28 | `C:\Users\srajs\AppData\Local\Programs\DockerDesktop\resources\wsl\docker-wsl-cli.iso` | Docker Desktop install file |
| 0.71 | 2026-06-25 | `C:\Program Files\WSL\system.vhd` | WSL system disk |
| 0.62 | 2026-09-10 | `C:\Users\srajs\edb_pem_server.exe` | Installer in the user profile |
| 0.60 | 2026-11-28 | `C:\Users\srajs\AppData\Local\Programs\DockerDesktop\resources\docker-desktop.iso` | Docker Desktop install file |
| 0.56 | 2026-12-03 | `C:\Users\srajs\AppData\Local\Temp\DockerDesktopUpdates\Docker Desktop Installer (247714).exe` | Downloaded installer in Temp |
| 0.50 | 2026-12-02 | `C:\Program Files (x86)\Google\GoogleUpdater\crx_cache\...` | Chrome update cache |
| 0.43 | 2026-11-09 | `C:\ESD\Windows\sources\boot.wim` | Windows setup image |
| 0.40 | 2026-11-13 | `C:\Users\srajs\AppData\Local\KiloDesktop\packages\KiloDesktop-0.1.16-full.nupkg` | App package |
| 0.39 | 2026-12-02 | `C:\Users\srajs\.cursor\extensions\anthropic.claude-code-2.1.334-win32-x64\...\claude.exe` | Editor extension binary |
| 0.39 | 2026-11-24 | `C:\Users\srajs\.codex\packages\app-server-daemon\releases\0.172.0-x86_64-pc-windows-msvc\bin\codex.exe` | Codex release binary |
| 0.39 | 2026-12-01 | `C:\Users\srajs\.cursor\extensions\anthropic.claude-code-2.1.333-win32-x64\...\claude.exe` | Older editor extension binary |
| 0.38 | 2026-11-25 | `C:\Users\srajs\AppData\Local\OpenAI\Codex\bin\05cc0fd428644ef6\codex.exe` | Codex binary |
| 0.37 | 2026-11-17 | `C:\Users\srajs\AppData\Local\KiloDesktop\app-0.1.16\resources\app.asar` | App package |
| 0.36 | 2026-11-25 | Edge `msedge.dll` in four directories under Program Files (x86) | Browser binaries |
| 0.36 | 2026-11-29 | Codex `0.169.0` `codex.exe` | Older Codex release |
| 0.36 | 2026-11-14 | `AppData\Roaming\npm\node_modules\@openai\codex\...\codex.exe` | npm Codex package |
| 0.35 | 2026-09-10 | `C:\Users\srajs\postgresql_18.exe` and `postgresql_18.exe-20261007192138` | Two copies of an installer |
| 0.34 | 2026-11-07 | `C:\Users\srajs\.codex\plugins\.plugin-appserver\codex.exe` | Codex plugin binary |
| 0.34 | 2026-10-29 | `C:\Windows\Installer\37408fb.msi` | Windows installer cache |
| 0.32 | 2026-10-08 | `C:\Users\srajs\AppData\Local\termius-updater\installer.exe` | Updater installer |
| 0.30 | 2026-12-02 | Playwright `chromium-1255\chrome.dll` | Test browser |
| 0.29 | 2026-11-22 | Chrome `158.0.8127.89\chrome.dll` | Browser binary |
| 0.29 | 2026-11-12 | Chrome `158.0.8127.37\chrome.dll` | Older Chrome binary |
| 0.28 | 2026-11-16 | `C:\Program Files\ClamAV\clamav_rust.lib` | Installed application file |
| 0.28 | 2026-10-30 | Playwright `chromium-1248\chrome.dll` | Older test browser |
| 0.28 | 2026-10-12 | Playwright `chromium-1243\chrome.dll` | Older test browser |
| 0.28 | 2026-09-09 | Older npm Codex `codex.exe` | Package binary |
| 0.27 | 2026-10-19 | Playwright `chromium-1228\chrome.dll` | Older test browser |
| 0.25 | 2026-11-13 | Another Claude extension `claude.exe` | Editor extension |
| 0.25 | 2026-11-17 | `KiloDesktop\...\kilo.exe` | App binary |
| 0.25 | 2026-10-26 | `AppData\Roaming\Devin\Cache\Cache_Data\data_3` | Devin cache file |
| 0.23 | 2026-11-17 | `KiloDesktop\kilo-desktop.exe` | App binary |
| 0.23 | 2026-11-28 | `Programs\DockerDesktop\frontend\Docker Desktop.exe` | Docker Desktop program |
| 0.23 | 2026-10-30 | Three ApplyX desktop build outputs under `C:\xampp\htdocs\applyxainew\dist` | Project build artifacts |
| 0.23 | 2026-11-25 | Edge `msedge_renderer.dll` | Browser binary |

Personal video, download, and picture folders are not the consumers. OneDrive is 0.09 GB.

## Classification

A. Personal files that could move to D:. The active Desktop, Pictures, Videos, and Downloads folders are tiny. The user-profile installer files `edb_pem_server.exe` (0.62 GB) and the two `postgresql_18.exe` copies (0.35 GB each) can be moved after approval. D: can hold those. It cannot hold the 26.17 GB Cursor database: D: has 20.83 GB free.

B. Temporary files for Windows tools. `AppData\Local\Temp` is 0.88 GB, including the Docker Desktop installer download. `C:\ESD\Windows` holds `install.esd` and `boot.wim`, about 4.26 GB together. Use Storage settings or Disk Cleanup. Do not delete them by hand. Recycle Bin was not measured and was not emptied.

C. Application caches. pnpm store 5.46 GB, Playwright browsers 3.28 GB, Gradle 2.86 GB, rattler 2.63 GB, npm 1.25 GB, user `.cache` 1.08 GB, chromedriver 1.17 GB, uv 1.03 GB, Go build cache 0.29 GB. These can be recreated by their tools. They were not cleaned.

D. Preserve. `C:\xampp` 12.22 GB, including the ApplyX repository and its `dist` installers. `AppData\Local\ApplyXAI` 1.59 GB. `Documents\Codex` 3.21 GB.

E. Preserve. Both Docker VHDX files and `AppData\Local\Docker`.

F. Do not delete by hand. `C:\Windows`, both Program Files trees, `C:\pagefile.sys`, `C:\Windows\Installer`, WSL `system.vhd`, and installed browser binaries.

G. Owner review before any action. `nteract\envs` 6.30 GB. Android SDK 7.37 GB. Cursor `state.vscdb` 26.17 GB. Devin `sessions.db` 1.01 GB. CareerNexa emulator files and `CareerNexa-backups` stay untouched because they belong to another project.

## Proposed actions, not performed

Reaching 25 GB free means freeing about 22 GB from the current 3.07 GB. Reaching 30 GB free means freeing about 27 GB.

1. Approve Windows Storage temporary files and Disk Cleanup, including Windows ESD if it is listed. Visible candidates are Temp 0.88 GB and `C:\ESD` about 4.26 GB. This alone does not reach 25 GB free.
2. Approve package-store cleanup for pnpm, npm, Gradle, uv, rattler, `.cache`, Go build cache, and chromedriver. Combined about 15.8 GB. Playwright's 3.28 GB is separate because ApplyX tests download those browsers again if they are removed.
3. Leave the Cursor database in place. It is the one file large enough to finish the gap, and deleting it would discard Cursor state. D: does not have room to receive it.
4. Leave Docker, the page file, CareerNexa emulator data, `C:\xampp`, and installed Program Files alone.

If items 1 and 2 are both approved, the estimated recovery is about 20 to 24 GB, depending on what Disk Cleanup actually offers. That can reach the low end of the 25 GB gate only if the estimates hold. It does not reliably produce 30 GB free. No item here was executed.

## Commands

| Command | Exit |
| --- | --- |
| `Get-PSDrive` and `Get-Volume` | 0 |
| `docker context show` and `docker version` | 0 |
| Read-only `robocopy /L` of the requested folders | 0 for the job wrapper. `C:\Windows\Temp` was access denied |
| Child-folder measurement | Process exit 8, which is a robocopy status for skipped or extra files. The byte totals were written |
| Largest-file walk | 0 |
| Closing `Get-PSDrive` | 0 |

## Files changed

`docs/audit/PHASE16_4_T_C_DRIVE_STORAGE_ANALYSIS.md` only.
