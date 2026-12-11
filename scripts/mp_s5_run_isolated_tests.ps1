# MP5-R06 repeatable certification command — isolates unit tests from inherited DATABASE_URL.
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

$env:APPLYX_PYTEST_ISOLATION = "1"
# Do not load .env.dev into the shell — it contaminates fail-closed Settings defaults.
@(
  "DATABASE_URL", "REDIS_URL", "RATE_LIMIT_STORAGE_URL", "APPLYX_PRO_DATABASE_URL",
  "OPENAI_API_KEY", "ANTHROPIC_API_KEY",
  "ENABLE_AI_WORKFORCE", "AI_WORKFORCE_LIVE_PROVIDER_ENABLED", "AI_WORKFORCE_SCHEDULES_ENABLED",
  "AI_WORKFORCE_PORTAL_ACCOUNT_CREATION_ENABLED", "AI_WORKFORCE_EMAIL_ACCESS_ENABLED",
  "AI_WORKFORCE_OUTBOUND_EMAIL_ENABLED", "ALLOW_LIVE_EXTERNAL_ACTIONS",
  "JOB_DISCOVERY_ENABLED", "DESTINATION_INTEGRATIONS_ENABLED", "PLAYWRIGHT_RUNTIME_ENABLED",
  "JOB_SIGNUP_AUTOMATION_ENABLED", "ENABLE_NAUKRI", "ENABLE_MONETIZATION_CHECKOUT_V2",
  "PAYMENT_DEV_INSTANT_CHECKOUT"
) | ForEach-Object { Remove-Item "Env:$_" -ErrorAction SilentlyContinue }
$env:AI_WORKFORCE_PROVIDER_MODE = "MOCK"
$env:APP_ENV = "development"

$Py = Join-Path $Root "venv\Scripts\python.exe"
if (-not (Test-Path $Py)) { throw "Missing venv python at $Py" }

& $Py -m pytest backend/tests -q --tb=line
exit $LASTEXITCODE
