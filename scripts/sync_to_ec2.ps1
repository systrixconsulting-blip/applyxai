# Sync local ApplyXAI tree to EC2 without requiring a git commit/push.
# Does NOT upload .env, venv, node_modules, DBs, or storage.
$ErrorActionPreference = "Stop"

$Key = if ($env:APPLYXAI_SSH_KEY) { $env:APPLYXAI_SSH_KEY } else { Join-Path $env:USERPROFILE "Documents\applyxai.pem" }
$Target = if ($env:APPLYXAI_SSH_TARGET) { $env:APPLYXAI_SSH_TARGET } else { "ubuntu@52.63.211.116" }
$RemoteDir = "/home/ubuntu/applyxai"
$RepoRoot = Split-Path -Parent $PSScriptRoot
$Stamp = Get-Date -Format "yyyyMMdd-HHmmss"
$Stage = Join-Path $env:TEMP "applyxai-ec2-sync-$Stamp"
$Archive = Join-Path $env:TEMP "applyxai-ec2-sync-$Stamp.tar.gz"

if (-not (Test-Path -LiteralPath $Key)) {
  throw "SSH key not found: $Key"
}

Write-Host "Staging from $RepoRoot ..."
New-Item -ItemType Directory -Force -Path $Stage | Out-Null

$IncludeRoots = @(
  "backend", "frontend", "scripts", "deploy", "templates", "assets",
  "whatsapp-bridge", "browser-pool", "config", "modules", "automation",
  "requirements.txt", "requirements.lock", "requirements-dev.txt",
  "VERSION", "README.md", "LICENSE", "NOTICE", "pytest.ini",
  "docker-compose.yml", "docker-compose.staging.yml", "docker-compose.dev.yml",
  "docker-compose.browser.yml", ".env.example", ".env.production.example",
  ".env.dev.example", ".dockerignore", "app.py", "config_schema.py"
)

$ExcludeDirs = @(
  "node_modules", ".venv", "venv", "dist", "__pycache__", ".pytest_cache",
  ".mypy_cache", ".ruff_cache", "test-results", "playwright-report",
  ".wwebjs_auth", ".wwebjs_cache", "storage", "runs", "coverage",
  "evidence", ".git"
)

foreach ($name in $IncludeRoots) {
  $src = Join-Path $RepoRoot $name
  if (-not (Test-Path $src)) { continue }
  $dest = Join-Path $Stage $name
  if (Test-Path $src -PathType Container) {
    New-Item -ItemType Directory -Force -Path $dest | Out-Null
    $robo = @($src, $dest, "/E", "/NFL", "/NDL", "/NJH", "/NJS", "/NC", "/NS", "/NP", "/XD") + $ExcludeDirs + @(
      "/XF", "*.pyc", "*.pyo", "*.exe", "*.blockmap", ".env", "user_config.json",
      "apikeys.py", "*.db", "*.sqlite3", "*.zip", "celerybeat-schedule*", "*.pem", "*.log"
    )
    & robocopy @robo | Out-Null
    if ($LASTEXITCODE -ge 8) { throw "robocopy failed for $name exit=$LASTEXITCODE" }
  } else {
    $parent = Split-Path $dest -Parent
    if ($parent -and -not (Test-Path $parent)) {
      New-Item -ItemType Directory -Force -Path $parent | Out-Null
    }
    Copy-Item -LiteralPath $src -Destination $dest -Force
  }
}

# Never ship live secrets from deploy/secrets
$secretsDir = Join-Path $Stage "deploy\secrets"
if (Test-Path $secretsDir) {
  Get-ChildItem $secretsDir -File -ErrorAction SilentlyContinue |
    Where-Object { $_.Name -ne "README.md" } |
    Remove-Item -Force -ErrorAction SilentlyContinue
}

Write-Host "Compressing ..."
Push-Location $Stage
try {
  & tar -czf $Archive *
  if ($LASTEXITCODE -ne 0) { throw "tar failed: $LASTEXITCODE" }
} finally {
  Pop-Location
}

$sizeMb = [math]::Round((Get-Item $Archive).Length / 1MB, 1)
Write-Host "Archive $sizeMb MB -> ${Target}:${RemoteDir}"

$sshOpts = @("-i", $Key, "-o", "StrictHostKeyChecking=accept-new", "-o", "ConnectTimeout=20")
ssh @sshOpts $Target "mkdir -p '$RemoteDir' '$RemoteDir/storage' '$RemoteDir/logs'"
scp @sshOpts $Archive "${Target}:/tmp/applyxai-sync.tar.gz"
$remoteCmd = @"
set -eu
cd '$RemoteDir'
tar -xzf /tmp/applyxai-sync.tar.gz
rm -f /tmp/applyxai-sync.tar.gz
mkdir -p storage logs
if [ ! -f .env ]; then
  cp .env.production.example .env
  echo 'Created .env from .env.production.example — edit secrets before starting services.'
fi
ls -la
du -sh . 2>/dev/null || true
"@
$remoteCmd = $remoteCmd -replace "`r`n", "`n"
ssh @sshOpts $Target $remoteCmd

Remove-Item -Recurse -Force $Stage -ErrorAction SilentlyContinue
Remove-Item -Force $Archive -ErrorAction SilentlyContinue
Write-Host "Sync complete: $RemoteDir on $Target"
Write-Host "Next: SSH in, edit $RemoteDir/.env, then install runtime (needs >=4GB RAM and >=30GB disk)."
