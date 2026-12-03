# Phase 16.4-Z1 — Complete C: drive audit

**ANALYSIS COMPLETE — NO CHANGES MADE**

No file was deleted, moved, or archived. No application was uninstalled. Docker, partitions, environment variables, and global caches were not changed. Phase 16.4 stays open. Phase 17 stays on hold.

This pass measured the top-level directories, installed applications, and Git repositories. It did not follow reparse points. A full ranking of every directory on C: was not repeated inside `C:\Windows`; Phase 16.4-T already walked the readable files there. The sizes below are from this phase unless a row says otherwise.

## 1. Storage baseline

| Check | Result |
| --- | --- |
| Disk | One disk, Apple APPLE SSD AP0512, SCSI, GPT, 500,277,792,768 bytes. Unallocated space is 2,097,152 bytes |
| Partition order | EFI 300 MB, Apple APFS 129.45 GB, unlabeled basic-data 9.31 GB, C: 222.14 GB, D: 104.72 GB |
| C: free at start | 5,148,200,960 bytes (4.795 GB). Used 233,368,231,936 bytes |
| D: free | 22,369,480,704 bytes (20.833 GB) |
| `pagefile.sys` | 14,324,156,416 bytes |
| `swapfile.sys` | 16,777,216 bytes |
| Running processes | 124 services running. Notable processes include Cursor (16), Docker Desktop, `vmmem`, PostgreSQL 18, Redis, AnyDesk, Chrome, and the ApplyX API and Vite processes |
| Installed applications | 186 unique uninstall display names |
| Docker | Context `desktop-linux`. Client and server 29.10.1. 17 images, 17 containers, 8 running, 12 volumes. `docker_data.vhdx` is 17,542,676,480 bytes |
| ApplyX AI | `C:\xampp\htdocs\applyxainew`, branch `socialapp`, HEAD `d2f6d08` (2026-10-30), 117 modified and 203 untracked paths, remote `https://github.com/infinixitsolution/applyxai.git` |

C: still cannot be extended. D: begins immediately after C:.

Junctions were not followed. `C:\Documents and Settings` is the normal profile junction. `C:\rn` is a mount-point reparse point. `C:\workspace` contains 291 bytes.

## 2. Largest directories

Measured with read-only `robocopy /L /XJ`. `C:\PerfLogs` could not be measured. `C:\Windows` was not re-walked; Phase 16.4-T measured it at 22.47 GB.

| Bytes | Files | Path |
| --- | --- | --- |
| 139,545,335,245 | 1,560,376 | `C:\Users` |
| 23,607,557,354 | 90,082 | `C:\Program Files` |
| 14,324,156,416 | 1 | `C:\pagefile.sys` |
| 12,843,659,723 | 121,056 | `C:\xampp` |
| 9,924,379,146 | 25,513 | `C:\Program Files (x86)` |
| 6,303,006,762 | 4,929 | `C:\ProgramData` |
| 4,843,499,488 | 906 | `C:\ESD` |
| 1,041,880,235 | 53,568 | `C:\Projects` |
| 303,555,730 | 901 | `C:\temp` |
| 71,125,100 | 3,787 | `C:\rn-src` |

Inside `C:\xampp\htdocs`:

| Bytes | Path | Git |
| --- | --- | --- |
| 9,930,089,379 | `applyxainew` | Yes. This repository. Uncommitted work |
| 854,274,225 | `applyxaipro` | No `.git`. Its containers are running |
| 341,359,224 | `loanzy` | No `.git` |
| 55,249,134 | `socialapp` | No `.git` |
| 11,748,880 | `dashboard` | No `.git` |
| 10,584,570 | `mailer` | No `.git` |
| 426,972 | `mailerpro` | No `.git` |

The largest individual files remeasured today:

| Bytes | Last write | Path |
| --- | --- | --- |
| 28,130,656,256 | 2026-12-03 | `AppData\Roaming\Cursor\User\globalStorage\state.vscdb` |
| 17,542,676,480 | 2026-12-03 | `AppData\Local\Docker\wsl\disk\docker_data.vhdx` |
| 14,324,156,416 | 2026-12-03 | `C:\pagefile.sys` |
| 6,442,450,944 | 2026-11-16 | `\.android\avd\careernexa_r2.avd\userdata-qemu.img` |
| 4,107,789,272 | 2026-11-09 | `C:\ESD\Windows\sources\install.esd` |
| 3,232,759,808 | 2026-11-16 | Android SDK `system.img` for android-30 |
| 1,082,810,368 | 2026-10-26 | `AppData\Roaming\Devin\cli\sessions.db` |

Phase 16.4-T remains the source for the longer file list. Those files were not hashed again except the ApplyX release duplicates already recorded in Phase 16.4-Y.

## 3. Installed applications

The uninstall registry is the inventory. `EstimatedSize` is the registry value in KB and can overlap when an SDK is registered as many components. Component rows are not extra copies of the parent SDK.

| Class | Applications |
| --- | --- |
| A. Windows or hardware essential | Microsoft Edge, Edge WebView2, Boot Camp Services, AMD Settings and AMD Software, Intel Management Engine, Visual C++ runtimes, .NET Framework, OneDrive |
| B. Active development dependency | Docker Desktop 4.101.0, Git 2.56.0.4, Node.js 24.19.0, Python 3.12.10, PostgreSQL 18, Redis on Windows, XAMPP 8.0.30, Microsoft OpenJDK 17, WSL 3.0.5.0, Cursor (registered as Grok Build 3.32.25), Devin 3.10.48 |
| C. Active business or daily application | Google Chrome, AnyDesk, Zoom Workplace, Canon G3010 printer and scanner tools, ApplyXAI desktop 1.2.18 |
| E. Duplicate or older version | Two Windows SDKs, 10.0.26100.9457 and 10.0.28000.2705, each registered at about 2.3 GB before their child components. ApplyXAI 1.2.18 is installed while the repository version is 1.2.22. Visual C++ 2008 has two x64 redistributables |
| F. Owner review | Kilo 0.1.16, Sublime Text, Caddy, FFmpeg, Ngrok, Poppler, Rustup, ClamAV 1.5.5, Python documentation and test-suite packages |

No application was classified as safe to remove from inactivity alone. Cursor, Docker, PostgreSQL, Redis, and the ApplyX Vite process were running during this audit. Devin was not in the process list at the sample time, but its session database is protected.

Documented removal, if the owner later approves one item, is that application's own uninstaller or Windows Settings. An SDK should be removed with the Windows SDK or Visual Studio installer so shared components are not broken by hand.

## 4. Repository inventory

The search walked `C:\xampp`, `C:\Projects`, `C:\workspace`, `C:\rn-src`, and `C:\Users\srajs`. It skipped `node_modules`, virtual environments, and reparse points. It did not walk `C:\Windows`, `C:\Program Files`, or `C:\ProgramData`. Conda test fixtures and editor plugin caches that happen to contain `.git` are not projects.

| Path | Size | Branch and HEAD | Changes | Remote | Class |
| --- | --- | --- | --- | --- | --- |
| `C:\xampp\htdocs\applyxainew` | 9.25 GB | `socialapp`, `d2f6d08`, 2026-10-30 | 117 modified, 203 untracked. `.env` and the SQLite database are present | `infinixitsolution/applyxai` | A. Active. Not deletable |
| `C:\Users\srajs\trypost` | 77,020,797 | `main`, `8272aaa4`, 2026-10-25 | 1 modified, 1 untracked | `trypostit/trypost` | A. Active. Docker containers are running. Not deletable |
| `C:\Projects\coworker` | Inside the 1.04 GB `C:\Projects` tree | `scode-studio-rebrand`, `0dbf4f4`, 2026-10-02 | 4 modified | `leonjackman/coworker` | F. Uncommitted work. Not deletable |
| `C:\Users\srajs\espoofer` | 8,745,566 | `master`, `60e5ed0`, 2022-05-13 | 1 modified | `chenjj/espoofer` | F. Uncommitted work. Not deletable |
| `Documents\Codex\...\postiz-app` | Not separately measured | `main`, `a5affe62`, 2026-10-24 | Clean. `.env` exists | `gitroomhq/postiz-app` | E. Codex checkout of a project whose container is running. Not deletable |
| `CareerNexa-backups\milestone9_23_clone` | 12,353,052 | `master`, `c97ec17`, 2026-11-27 | Clean | Local path `C:\xampp\htdocs\CareerNexa`, which is not present | E. Backup clone. Not deletable |
| `AppData\Local\OpenJarvis\src` | 438,541,890 | `main`, `b94a9b2`, 2026-10-15 | Clean | `open-jarvis/OpenJarvis` | F. Third-party checkout. No evidence it is abandoned |

`applyxaipro`, `loanzy`, `socialapp`, `mailer`, and `mailerpro` have no `.git` directory. Absence of Git is not evidence that they are abandoned. Applyxaipro is in use by Docker. Loanzy is a named active project.

No pair of repositories was proven to be the same checkout. The Postiz Codex tree and the running Postiz container are related, but the container data is in Docker, not in that folder. The CareerNexa clone is a backup, not a second working tree of a folder that still exists at the remote path.

## 5. Development environments

| Tool | Where it is | In use |
| --- | --- | --- |
| ApplyX `venv` | `C:\xampp\htdocs\applyxainew\venv`, 404,635,456 bytes in Phase 16.4-X | Yes. Uvicorn is running from it |
| ApplyX frontend | `frontend\node_modules`, 472,527,200 bytes in Phase 16.4-X | Yes. Vite is running from it |
| System Python 3.12 | `AppData\Local\Programs\Python\Python312` and the Python installer | A second Uvicorn process was also started from this interpreter |
| Node.js 24.19.0 | `C:\Program Files\nodejs` | `npm run dev` is running |
| PostgreSQL 18 and Redis | Program Files and the Windows services | Both services are running. Do not treat them as unused |
| XAMPP | `C:\xampp`, 12.84 GB including the sites above | Hosts the repositories |
| Docker Desktop and WSL | Data disk on C:. Only the `docker-desktop` distribution is registered | Shared by Applyxaipro, Trypost, Postiz, and Leadgine |
| Android SDK and CareerNexa emulator | SDK 7.37 GB and `.android` 9.36 GB in Phase 16.4-T | Protected. The emulator image is another project's data |
| Gradle user home | `C:\Users\srajs\.gradle`, 2.86 GB in Phase 16.4-V | No Gradle process was seen. Not proven unused |
| Playwright browsers | `AppData\Local\ms-playwright`, 3.28 GB in Phase 16.4-V | Shared test browsers. Not removed |
| nteract environments | 6.30 GB in Phase 16.4-T | Protected shared environments |
| Cursor, Devin, Codex | State database 26.19 GB, Devin sessions 1.01 GB | Protected editor and agent state |
| React Native source | `C:\rn-src`, 71,125,100 bytes | A source tree, not an installed application. `C:\rn` was not followed |

Two Windows SDKs are installed. Their registry sizes overlap with many child components, so those rows must not be added together.

## 6. Duplicates and protected data

Phase 16.4-Y already hashed the ApplyX desktop duplicates. The verified duplicate set, items A through J, is 1,582,469,443 bytes. Item K, the 1.2.16 installer, also matches a file on D:. None of those files were removed.

Protected and not candidates:

- ApplyX source, `.env`, `storage\applyxai.db`, resumes, profile photos, migrations, and audit reports.
- Applyxaipro, Trypost, Postiz, Leadgine, Loanzy, and CareerNexa emulator data and backups.
- Both Docker VHDX files and the running containers.
- Cursor `state.vscdb` and Devin `sessions.db`.
- `pagefile.sys`, Windows, Program Files runtimes, and the Apple APFS partition.
- Release installers that do not have a hashed replacement.

`C:\ESD` is 4.84 GB. Disk Cleanup's ESD handler already ran in Phase 16.4-U and removed nothing. It is not a verified disposable file. `C:\temp` is 304 MB and was not classified by age or folder name.

## 7. Recovery estimates

These are separate decisions. Approving one line does not approve another.

| Estimate | What it includes | Bytes | C: free afterward, approximately |
| --- | --- | --- | --- |
| Conservative | Phase 16.4-Y duplicate artifacts A through J only. Each copy has a hashed original that stays | 1,582,469,443 | 6.3 GB |
| Moderate | Conservative, plus uninstalling ApplyXAI 1.2.18 after the owner accepts the kept 1.2.22 installer, plus removing `OpenJarvis\src` if the owner confirms it is unused | About 2.46 GB | About 7.2 GB |
| Aggressive | Moderate, plus one Windows SDK only after the owner identifies which SDK no project uses. The other SDK and its shared runtime components stay | About 4.7 GB if one 2.3 GB SDK entry is real and not already counted inside Program Files | About 9.5 GB |

None of these reaches 25 GB free.

Further space exists only in shared trees that this audit does not recommend removing: the Android SDK, CareerNexa emulator files, nteract environments, Playwright browsers, Gradle caches, the Docker data disk, and the Cursor database. Adding those figures together would cross 25 GB on paper and would also damage active tools and other projects. Each would still be its own decision. They are not an aggressive recommendation.

## 8. Decisions required

| Item | Identity | Size | Consequence | Restoration |
| --- | --- | --- | --- | --- |
| Release duplicates A–J | Listed in `PHASE16_4_Y_RELEASE_ARTIFACT_RETENTION.md` | 1.47 GB | Removes a second copy. Scripts that use the stable setup and worker names need the remaining file or a copy | Copy the surviving file back to the stable name, or rerun the desktop build |
| ApplyXAI 1.2.18 | Uninstall entry, about 427,701 KB | About 0.42 GB | Removes the installed desktop app. The 1.2.22 installer in `dist` remains | Run that installer again |
| OpenJarvis | `AppData\Local\OpenJarvis\src` | 438,541,890 bytes | Removes a clean third-party checkout | Clone `open-jarvis/OpenJarvis` again. Local changes were not present |
| Windows SDK | 10.0.26100.9457 or 10.0.28000.2705, not both until one is identified | About 2.3 GB for one parent entry | Can break native builds that use the removed kit | Install that Windows SDK again |

No repository with uncommitted changes is on this list.

## 9. Risks

Uninstalling PostgreSQL, Redis, XAMPP, Docker, Git, Node, or Python would stop active services and the ApplyX dev servers. Deleting `applyxaipro` or `loanzy` because they lack `.git` would destroy working project files. Deleting `C:\ESD` by hand was already rejected. Moving the Docker disk or the Cursor database cannot be done with the free space on D:.

Phase 16.4 remains open. The image was not built. Phase 17 remains on hold.
