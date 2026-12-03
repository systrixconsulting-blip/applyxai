# Phase 16.4-V — Storage relocation feasibility

**ANALYSIS COMPLETE — NO CHANGES MADE**

**BLOCKED — NO SAFE RELOCATION IDENTIFIED**

No file was deleted, moved, renamed, compacted, or modified. Docker resources were not changed. Cursor state was not modified. No environment variable or application setting was changed. No relocation was started. The ApplyX image was not built. Phase 16.4 stays open. Phase 17 stays on hold.

Phase 16.4-T measured the large C: consumers. Phase 16.4-U ran only the approved cache and Disk Cleanup actions and left C: at 4.562 GB free. This audit remeasured the same candidates and checked the official relocation methods. None can be started safely, and none that fits on D: raises C: to 25 GB free.

## Baseline

Measured read-only on 2026-12-03. `Get-Volume` and `robocopy /L` exited 0. `C:\Windows\Temp` was not scanned.

| Drive | Label | Capacity | Free |
| --- | --- | --- | --- |
| C: | BOOTCAMP, NTFS, Healthy | 222.14 GB (238,516,432,896 bytes) | 4.555 GB (4,890,505,216 bytes) |
| D: | New Volume, NTFS, Healthy | 104.72 GB (112,445,091,840 bytes) | 20.833 GB (22,369,480,704 bytes) |

D: is already a working volume. Its root holds other project folders, backups, and installers. The 20.833 GB free is the whole reserve available for a future copy.

A copy-then-delete move needs the full source size free on D: before the source can be removed. Keeping 10 GB free on D: during that copy limits a candidate to about 10.8 GB. After the source is removed, C: gains only that amount. The largest move that respects a 10 GB reserve leaves C: near 15 GB free, still below 25 GB.

Docker context remains `desktop-linux`. Client and server were 29.10.1 at the end of Phase 16.4-U. This phase did not run `docker system df` or any Docker write. WSL lists one distribution: `docker-desktop`, Running, version 2. Docker `settings-store.json` has `EngineTypeWindows=wsl2`. There is no `DataFolder`, `DiskPath`, or `DiskSizeMiB` setting.

Eight containers from other projects are running: `applyxaipro-api-1`, `applyxaipro-postgres-1`, `applyxaipro-redis-1`, `postiz-redis`, `trypost`, `trypost-pgsql`, `trypost-redis`, and `leadgine-db-1`. They share the one Docker data disk.

## Proposals

### Docker data disk

| Item | Result |
| --- | --- |
| Current path | `C:\Users\srajs\AppData\Local\Docker\wsl\disk\docker_data.vhdx` |
| Measured size | 17,542,676,480 bytes (16.34 GB). `main\ext4.vhdx` is a separate 100,663,296 byte file (0.09 GB) |
| Official method | Docker documents **Disk image location** only for Mac, Linux, and Windows Hyper-V. The same page says WSL 2 resource limits are configured on the WSL 2 utility VM, not by that disk setting. Source: [Docker Desktop settings](https://docs.docker.com/desktop/settings-and-maintenance/settings/), VM resources, Advanced. This engine is WSL 2, so that setting does not apply |
| Unsupported alternatives | Exporting `docker-desktop`, then `wsl --unregister`, then importing elsewhere is the generic WSL procedure in the [WSL FAQ](https://learn.microsoft.com/en-us/windows/wsl/faq). Microsoft states that unregister erases the distribution. Docker does not document that procedure for `docker-desktop`. A manual move or symlink of the VHDX is not a Docker-supported relocation |
| Destination space | 16.34 GB for the data disk alone. D: would have about 4.49 GB left during the copy, below a 10 GB reserve. The 0.09 GB system VHDX is additional |
| Expected C: recovery | About 16.34 GB, and only after the C: copy is removed. C: would then have about 20.9 GB free, still below 25 GB |
| Risk and rollback | The disk holds every image, container, and volume, including the eight running containers above. A failed unregister cannot be rolled back unless a completed export still exists. Rollback of a successful official Hyper-V move would be to point Disk image location back, but that control is not the WSL 2 control |
| Affected | ApplyX AI, Applyxaipro, Postiz, Trypost, and Leadgine. All of their containers stop while Docker is shut down |
| Shutdown | Yes. Docker Desktop and the `docker-desktop` WSL distribution must be stopped before a disk move. Not done |

Moving this disk is not safe for the other projects, and D: does not have a safe reserve for the copy.

### Cursor user data

| Item | Result |
| --- | --- |
| Current path | `C:\Users\srajs\AppData\Roaming\Cursor`. The database is `User\globalStorage\state.vscdb` |
| Measured size | Folder 31,422,635,104 bytes (29.26 GB). `state.vscdb` 28,110,618,624 bytes (26.18 GB) |
| Official method | VS Code documents `--user-data-dir <dir>` as the directory for a separate instance. It does not move an existing database. Source: [VS Code CLI](https://code.visualstudio.com/docs/configure/command-line). VS Code portable mode uses a `data` folder beside the executable. Source: [Portable mode](https://code.visualstudio.com/docs/setup/portable). The installed Cursor program has no `data` folder. No Cursor document was found that migrates `state.vscdb` to another drive |
| Destination space | At least 29.26 GB. D: has 20.833 GB free, so the folder does not fit. The database alone does not fit |
| Expected C: recovery | None available. The file cannot be copied to D: |
| Risk and rollback | Opening Cursor with a new `--user-data-dir` would create an empty profile and leave the current database in place. Copying or renaming `state.vscdb` while Cursor is open can corrupt it. There is no rollback for a copy that D: cannot hold |
| Affected | This Cursor session, its editor state, and every project opened in it |
| Shutdown | Cursor would have to be closed before any database copy. Not done |

### Android SDK

| Item | Result |
| --- | --- |
| Current path | `C:\Users\srajs\AppData\Local\Android\Sdk` |
| Measured size | 7,915,926,173 bytes (7.37 GB), including `system-images\android-30\google_apis\x86_64\system.img` |
| Official method | Android Studio: Settings, Appearance & Behavior, System Settings, Android SDK, then change **Android SDK Location**. Google says to copy the existing SDK first so it is not downloaded again. Source: [Configure Android Studio](https://developer.android.com/studio/intro/studio-config), "Customize directory locations". `ANDROID_HOME` and `ANDROID_SDK_ROOT` are already set to this path. Both would have to change with the SDK location. This phase did not change them |
| Destination space | 7.37 GB. During the copy D: would still have about 13.46 GB free |
| Expected C: recovery | About 7.37 GB after the old SDK is removed. C: would have about 11.9 GB free, below 25 GB |
| Risk and rollback | The CareerNexa AVD `careernexa_r2` sets `image.sysdir.1` to `system-images\android-30\google_apis\x86_64\`, which is inside this SDK. The AVD files under `C:\Users\srajs\.android` (9.36 GB, including the 6.00 GB userdata image) were not proposed for relocation. Point the SDK location back to the original path to roll back, and keep the original copy until an emulator boot confirms the new path |
| Affected | Every Android build using `ANDROID_HOME`, and the CareerNexa emulator |
| Shutdown | Android Studio and any running emulator must be closed before the copy. Not checked beyond the AVD path, and not done |

The SDK move is a documented method and fits on D:, but it changes a shared SDK used by another project and does not reach the free-space gate.

### Gradle user home

| Item | Result |
| --- | --- |
| Current path | `C:\Users\srajs\.gradle` |
| Measured size | 3,068,978,127 bytes (2.86 GB). `caches` is 2.00 GB and `wrapper` is 0.78 GB |
| Official method | Set `GRADLE_USER_HOME`. Gradle's default on Windows is `C:\Users\<USERNAME>\.gradle`. Source: [Gradle-managed directories](https://docs.gradle.org/current/userguide/directory_layout.html). The variable is currently unset. Android's own guidance also uses `GRADLE_USER_HOME` when a controlled directory must hold the Gradle cache. The user home contains caches, wrapper distributions, daemon state, and global `gradle.properties`, not only disposable cache files |
| Destination space | 2.86 GB. D: can hold it and keep more than 10 GB free |
| Expected C: recovery | About 2.86 GB after the old directory is removed. C: would have about 7.4 GB free |
| Risk and rollback | Every Gradle project on this user account would use the new home. Unset the variable and keep the original directory until a build succeeds. A daemon holding files in the old home must be stopped first |
| Affected | All Gradle and Android builds for this user, not only ApplyX |
| Shutdown | Stop Gradle daemons before the copy. Not done |

### Other development caches

These have a documented location setting. None was changed. Sizes are the read-only measurements from this phase.

| Cache | Path and size | Supported relocation | Destination and recovery | Why it is not a safe next step |
| --- | --- | --- | --- | --- |
| Playwright browsers | `AppData\Local\ms-playwright`, 3.28 GB | `PLAYWRIGHT_BROWSERS_PATH`. Currently unset | Fits on D:. About 3.28 GB back to C: after the old copy is removed | ApplyX tests use these browsers. Recovery still leaves C: near 7.8 GB free |
| pnpm store | `AppData\Local\pnpm\store`, measured 4.69 GB | `pnpm config set store-dir` | The parent folder was measured, but Phase 16.4-U left `store\v11` at 12,288 bytes after prune. Unique recoverable bytes were not re-established | A move could copy hard links without freeing 4.69 GB. Not started |
| uv cache | `AppData\Local\uv`, 343 bytes | `UV_CACHE_DIR` | No useful recovery. `uv cache clean` already cleared it | None |
| Go build cache | `AppData\Local\go-build`, 228 bytes | `GOCACHE` is unset and currently resolves to this path | No useful recovery. `go clean -cache` already cleared it | None |
| rattler | `AppData\Local\rattler`, 2.63 GB | No `pixi` command is on `PATH`, and no supported relocation command was available in Phase 16.4-U | Not proposed | A folder move would be a manual workaround |
| nteract environments | `AppData\Local\nteract\envs`, 6.30 GB | No supported relocation was identified | Fits on D: only as a raw copy | Protected. Not a cache move |

### Application installations

| Item | Result |
| --- | --- |
| Current paths | `C:\Program Files` was 22.00 GB and `C:\Program Files (x86)` was 9.24 GB in Phase 16.4-T. Per-user programs under `AppData\Local\Programs` include Docker Desktop, Cursor, and Devin |
| Official method | Windows does not provide a supported move for these desktop installations. Docker's WSL 2 disk setting does not relocate the Docker Desktop program files. Cursor has no portable `data` directory here. Reinstalling an application onto D: is an uninstall and a new install, which this phase does not allow |
| Destination space | Not calculated, because no in-place method was identified |
| Expected C: recovery | None from a supported move |
| Risk and rollback | Reinstalling Docker Desktop or Cursor while they are in use would interrupt the engine and this editor session. Rollback would be reinstalling to the original location |
| Affected | Docker and every container, Cursor, and the other installed applications |
| Shutdown | Required for any reinstall. Not done |

### Protected data with no relocation proposed

| Path | Measured this phase | Reason left in place |
| --- | --- | --- |
| `C:\Users\srajs\.android` | 9.36 GB | CareerNexa emulator data, including the 6.00 GB userdata image |
| `AppData\Local\CareerNexa-backups` | 1.18 GB | Other project |
| `AppData\Local\ApplyXAI` | 1.59 GB | ApplyX application data |
| `C:\xampp` | 12.22 GB | Includes this repository |
| Cursor `state.vscdb` | 26.18 GB | Does not fit on D:, and it is live editor state |
| Both Docker VHDX files | 16.34 GB and 0.09 GB | Shared by the running containers listed above |

## Capacity conclusion

| Candidate | Fits on D: with 10 GB still free during the copy | C: free after removing the source | Reaches 25 GB free on C: |
| --- | --- | --- | --- |
| Docker data disk, 16.34 GB | No. About 4.5 GB would remain | About 20.9 GB | No |
| Cursor user data, 29.26 GB | No. It does not fit | None | No |
| Android SDK, 7.37 GB | Yes | About 11.9 GB | No |
| Gradle user home, 2.86 GB | Yes | About 7.4 GB | No |
| Playwright browsers, 3.28 GB | Yes | About 7.8 GB | No |

SDK plus Gradle plus Playwright is about 13.5 GB. That exceeds the 10.8 GB that can be copied while leaving 10 GB free on D:. Even if that reserve were waived, those three together would leave C: near 18 GB free and would still change the shared Android SDK. Adding the Docker disk to any of them exceeds D: free space.

No supported relocation is both safe for the other running projects and large enough to reach 25 GB free on C:.

## Stage status

| Stage | Status |
| --- | --- |
| Read Phase 16.4-T and 16.4-U | Done |
| Read-only measurement | Done |
| Relocation or migration | Not started |
| Docker, Cursor, CareerNexa, Android SDK, nteract, and ApplyX data | Unchanged |
| ApplyX image build | Not run |
| Phase 16.4 | Open |
| Phase 17 | On hold |
