# Start ephemeral PG/Redis-backed API + Vite for MP-S5 acceptance (ports 18011 / 15173).
# Does not touch ApplyX AI Pro. Does not overwrite applyxainew_dev via restore.
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

Get-Content (Join-Path $Root ".env.dev") | ForEach-Object {
  if ($_ -match '^\s*([^#=]+)=(.*)$') {
    Set-Item -Path "Env:$($matches[1].Trim())" -Value $matches[2].Trim()
  }
}

$env:APP_ENV = "development"
$env:AUTH_LOGIN_RATE_RELAXED = "1"
$env:DATABASE_URL = "postgresql+psycopg://$($env:APPLYXAINEW_TEST_DB_USER):$($env:APPLYXAINEW_TEST_DB_PASSWORD)@127.0.0.1:5435/$($env:APPLYXAINEW_TEST_DB_NAME)"
$env:REDIS_URL = "redis://:$($env:APPLYXAINEW_DEV_REDIS_PASSWORD)@127.0.0.1:6380/2"
$env:RATE_LIMIT_STORAGE_URL = "redis://:$($env:APPLYXAINEW_DEV_REDIS_PASSWORD)@127.0.0.1:6380/3"
$env:ENABLE_AI_WORKFORCE = "true"
$env:AI_WORKFORCE_LIVE_PROVIDER_ENABLED = "false"
$env:AI_WORKFORCE_BUDGET_USD_MONTHLY = "0"
$env:AI_WORKFORCE_SCHEDULES_ENABLED = "false"
$env:AI_WORKFORCE_PORTAL_ACCOUNT_CREATION_ENABLED = "false"
$env:AI_WORKFORCE_OUTBOUND_EMAIL_ENABLED = "false"
$env:ALLOW_LIVE_EXTERNAL_ACTIONS = "false"
$env:JOB_SIGNUP_AUTOMATION_ENABLED = "false"
$env:DESTINATION_INTEGRATIONS_ENABLED = "false"
$env:PLAYWRIGHT_RUNTIME_ENABLED = "false"
$env:REQUIRE_EMAIL_VERIFICATION = "false"
$env:FRONTEND_URL = "http://127.0.0.1:15173"
$env:CORS_ORIGINS = "http://127.0.0.1:15173,http://localhost:15173"
$env:PYTHONPATH = $Root

Write-Host "Migrating applyxainew_test to head..."
& "$Root\venv\Scripts\python.exe" -m alembic -c backend/alembic.ini upgrade head

Write-Host "Seeding synthetic identities..."
& "$Root\venv\Scripts\python.exe" scripts\mp_s5_seed_synthetic.py

Write-Host "Starting API on 18011..."
Start-Process -FilePath "$Root\venv\Scripts\python.exe" -ArgumentList @(
  "-m","uvicorn","backend.app.main:app","--host","127.0.0.1","--port","18011"
) -WorkingDirectory $Root -WindowStyle Hidden -RedirectStandardOutput "$Root\docs\mp-s5\evidence\acceptance_api.log" -RedirectStandardError "$Root\docs\mp-s5\evidence\acceptance_api.err.log" -PassThru | ForEach-Object { $_.Id | Set-Content "$Root\docs\mp-s5\evidence\acceptance_api.pid" }

Start-Sleep -Seconds 3
Write-Host "Starting Vite on 15173..."
$env:VITE_DEV_PORT = "15173"
$env:VITE_DEV_HOST = "127.0.0.1"
$env:APPLYXAI_API_URL = "http://127.0.0.1:18011"
Start-Process -FilePath "npm" -ArgumentList @("run","dev","--","--host","127.0.0.1","--port","15173") -WorkingDirectory "$Root\frontend" -WindowStyle Hidden -RedirectStandardOutput "$Root\docs\mp-s5\evidence\acceptance_vite.log" -RedirectStandardError "$Root\docs\mp-s5\evidence\acceptance_vite.err.log" -PassThru | ForEach-Object { $_.Id | Set-Content "$Root\docs\mp-s5\evidence\acceptance_vite.pid" }

Write-Host "Waiting for health..."
$ok = $false
for ($i=0; $i -lt 40; $i++) {
  try {
    $h = Invoke-WebRequest -Uri "http://127.0.0.1:18011/api/health" -UseBasicParsing -TimeoutSec 2
    $f = Invoke-WebRequest -Uri "http://127.0.0.1:15173/" -UseBasicParsing -TimeoutSec 2
    if ($h.StatusCode -eq 200 -and $f.StatusCode -eq 200) { $ok = $true; break }
  } catch { Start-Sleep -Seconds 1 }
}
if (-not $ok) { throw "Acceptance stack failed to become healthy" }
Write-Host "ACCEPTANCE_STACK_READY"
Write-Host "E2E_BASE_URL=http://127.0.0.1:15173"
Write-Host "Set E2E_SYNTHETIC_READY=1 before Playwright"
