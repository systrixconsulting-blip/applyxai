# Phase 16.4-X — ApplyX-only storage cleanup

**ACCEPTED WITH LIMITATIONS**

Only verified ApplyX AI files were removed. No other project, shared cache, Docker resource, or protected file was modified. C: does not have 25 GB free. The staging image was not built. Phase 16.4 stays open. Phase 17 stays on hold.

## Measurements

| Check | Before | After |
| --- | --- | --- |
| C: free | 4,890,984,448 bytes (4.555 GB) | 5,161,598,976 bytes (4.807 GB) |
| D: free | 22,369,480,704 bytes (20.833 GB) | 22,369,480,704 bytes (20.833 GB) |
| Repository `C:\xampp\htdocs\applyxainew` | 10,205,112,747 bytes (9.50 GB) | 9,930,069,143 bytes (9.25 GB) |
| Files removed | | 275,043,604 bytes (262.3 MB) across 617 files |
| Empty directories removed after their files were gone | | 33 |
| Deletion errors | | 0 |
| 25 GB free on C: | No | No |

C: rose by 270,614,528 bytes. The file total is 4,429,076 bytes higher because other programs wrote to C: during the cleanup. D: did not change.

The repository is a Git working tree. `git status --short` had 321 lines before cleanup. That count was not used as a deletion list.

## Safety baseline

| Check | Result |
| --- | --- |
| Docker context | `desktop-linux` |
| `docker version` | Client and server 29.10.1 |
| Images, containers, running, volumes | 17, 17, 8, 12 |
| `docker_data.vhdx` | 17,542,676,480 bytes |
| `main\ext4.vhdx` | 100,663,296 bytes |
| Development database | `C:\xampp\htdocs\applyxainew\storage\applyxai.db` |
| Credentials | `C:\xampp\htdocs\applyxainew\.env` and `.env.example` |

`AppData\Local\ApplyXAI` was not treated as disposable. The name alone does not prove that every file there is regenerable.

## Deleted SAFE items

Every path was under `C:\xampp\htdocs\applyxainew\`. None was a reparse point. No parent that still held protected files was removed. `venv` and `node_modules` were excluded.

| Group | Files | Bytes | Why it was safe |
| --- | --- | --- | --- |
| `frontend\dist` | 27 | 19,466,629 | Gitignored Vite output: JS, CSS, HTML, fonts, and copied images. `npm run build` recreates it. No database or `.env` was inside |
| `.pytest_cache` | 4 | 220,263 | Gitignored pytest cache. The next test run recreates it |
| `dist\upload-chunks\ApplyXAI-Desktop-Setup.exe.part000` through `part023` | 24 | 246,122,825 | Split copy of `dist\ApplyXAI-Desktop-Setup.exe`. The part sizes add up to that executable, which is still present. The parts can be recreated by splitting it again |
| `__pycache__\*.pyc` | 561 | 9,228,497 | Gitignored bytecode. Python recreates it on import. No `.py` source was in these directories |
| `.tmp-pytest-combined.txt` | 1 | 5,390 | Pytest progress output only. It is not an audit report |

The 23 bytecode directories, after their `.pyc` files were removed:

| Bytes | Files | Directory |
| --- | --- | --- |
| 190,080 | 3 | `C:\xampp\htdocs\applyxainew\__pycache__` |
| 241,712 | 17 | `C:\xampp\htdocs\applyxainew\agent\__pycache__` |
| 88,927 | 14 | `C:\xampp\htdocs\applyxainew\automation\__pycache__` |
| 19,392 | 2 | `C:\xampp\htdocs\applyxainew\automation\linkedin_profile\__pycache__` |
| 77,309 | 6 | `C:\xampp\htdocs\applyxainew\automation\sources\__pycache__` |
| 317 | 1 | `C:\xampp\htdocs\applyxainew\backend\__pycache__` |
| 3,676 | 1 | `C:\xampp\htdocs\applyxainew\backend\alembic\__pycache__` |
| 298,412 | 52 | `C:\xampp\htdocs\applyxainew\backend\alembic\versions\__pycache__` |
| 34,489 | 5 | `C:\xampp\htdocs\applyxainew\backend\app\__pycache__` |
| 362,066 | 37 | `C:\xampp\htdocs\applyxainew\backend\app\api\__pycache__` |
| 76,392 | 15 | `C:\xampp\htdocs\applyxainew\backend\app\core\__pycache__` |
| 159,867 | 32 | `C:\xampp\htdocs\applyxainew\backend\app\models\__pycache__` |
| 94,974 | 17 | `C:\xampp\htdocs\applyxainew\backend\app\schemas\__pycache__` |
| 1,744,893 | 104 | `C:\xampp\htdocs\applyxainew\backend\app\services\__pycache__` |
| 41,500 | 11 | `C:\xampp\htdocs\applyxainew\backend\app\services\outreach\__pycache__` |
| 51,540 | 6 | `C:\xampp\htdocs\applyxainew\backend\app\services\payments\__pycache__` |
| 10,637 | 4 | `C:\xampp\htdocs\applyxainew\backend\docker\__pycache__` |
| 7,853 | 3 | `C:\xampp\htdocs\applyxainew\backend\scripts\__pycache__` |
| 4,630,241 | 168 | `C:\xampp\htdocs\applyxainew\backend\tests\__pycache__` |
| 11,371 | 7 | `C:\xampp\htdocs\applyxainew\config\__pycache__` |
| 94,004 | 9 | `C:\xampp\htdocs\applyxainew\modules\__pycache__` |
| 17,788 | 2 | `C:\xampp\htdocs\applyxainew\modules\ai\__pycache__` |
| 971,057 | 45 | `C:\xampp\htdocs\applyxainew\tests\__pycache__` |

Those directories were then removed because they were empty. `frontend\dist`, `.pytest_cache`, and `dist\upload-chunks` were removed for the same reason. `dist` itself was kept.

## REVIEW items left in place

| Path | Size | Reason skipped |
| --- | --- | --- |
| `dist\ApplyXAI-Desktop-Setup*.exe` and blockmaps | 11 setup executables remain | Release installers. Rebuild is not possible while C: is this full. Not clearly disposable |
| `dist\ApplyXAI-Desktop-Windows.zip` | 246,128,472 bytes | Packaged desktop build, same reason |
| `dist\win-unpacked` | 475,849,017 bytes | Unpacked desktop build |
| `dist\desktop-build` and `dist\desktop-build-v1214`, `dist\desktop-build-v1215` | 16.5 MB, 659.6 MB, and 748.5 MB | Versioned build trees |
| `dist\.build-cache` | 551,736,708 bytes | The name says cache, but the files are versioned `agent-worker` executables |
| `dist\agent-worker*.exe` | About 67–78 MB each | Built worker binaries |
| `dist\upload-chunks.log`, `dist\upload-url.txt`, `dist\builder-debug.yml`, `dist\ApplyXAI-Launch.bat` | Small | Upload and build records. Not classified as disposable |
| `venv` | 404,635,456 bytes | Active interpreter environment. Regenerable only by reinstalling dependencies |
| `frontend\node_modules` | 472,527,200 bytes | Active frontend dependencies. The dev server uses this tree |
| `.bot_run.log` | 18,714 bytes | Run log. Treated as operational evidence |
| `celerybeat-schedule.bak`, `.dat`, `.dir` | 4,310 bytes | Local scheduler state, not a cache file |

## PROTECTED resources

Confirmed unchanged after cleanup:

| Resource | Result |
| --- | --- |
| `.env` | 1,555 bytes |
| `.env.example` | 5,354 bytes |
| `storage\applyxai.db` | 32,825,344 bytes |
| `storage\applyxai.db-shm` | 32,768 bytes |
| `storage\applyxai.db-wal` | 0 bytes |
| `storage\resumes` and `storage\profile_photos` | Still present |
| `backend\alembic\versions` | 52 migration files |
| `backend\Dockerfile.staging` | Present |
| Audit reports `PHASE16_4_U`, `PHASE16_4_V`, and `PHASE16_4_W` | Present |
| Docker counts | Still 17 images, 17 containers, 8 running, 12 volumes |
| Both VHDX files | Same lengths as the baseline |
| Other projects, XAMPP binaries, Android SDK, Playwright, Cursor, and global caches | Not in the deletion set |

## Tests

Frontend build and backend tests were not run. C: has 4.807 GB free. The last image export failed when free space was in this range, so a full suite and production build were not a safe use of the remaining space.

## Acceptance

Every deletion was an ApplyX-owned regenerable file. No protected or unrelated resource was modified. Before-and-after sizes are recorded. No deletion command reported an error.

The limitation is capacity. Removed files total 262.3 MB. C: has 4.807 GB free, which is below 25 GB. Image build and Phase 17 were not started.
