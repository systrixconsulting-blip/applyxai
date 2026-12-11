# Package ApplyX AI complete source zip for the locked VERSION.
# Whitelist source trees; exclude secrets, venvs, node_modules, storage, builds.
param(
  [string]$OutDir = ""
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

$Version = (Get-Content -Path (Join-Path $Root "VERSION") -Raw).Trim()
if (-not $Version) { throw "VERSION file missing or empty" }

$Stamp = Get-Date -Format "yyyyMMdd-HHmmss"
$Dist = if ($OutDir) { $OutDir } else { Join-Path $Root "dist" }
New-Item -ItemType Directory -Force -Path $Dist | Out-Null

$StageName = "ApplyXAI-$Version-complete"
$Stage = Join-Path $env:TEMP $StageName
$ZipPath = Join-Path $Dist "$StageName.zip"

if (Test-Path $Stage) { Remove-Item -Recurse -Force $Stage }
New-Item -ItemType Directory -Force -Path $Stage | Out-Null

# Explicit include list — keeps the package complete for source/deploy without local junk.
$IncludeRoots = @(
  "VERSION",
  "requirements.lock",
  "requirements.txt",
  "README.md",
  "backend",
  "frontend",
  "agent",
  "automation",
  "desktop",
  "docs",
  "scripts",
  "config",
  "deploy",
  "whatsapp-bridge",
  "vendor",
  "build",
  ".env.example",
  ".env.dev.example",
  ".env.production.example",
  ".gitignore",
  ".github"
)

Write-Host "Staging $StageName (whitelist) ..."

foreach ($name in $IncludeRoots) {
  $src = Join-Path $Root $name
  if (-not (Test-Path $src)) { continue }
  $dest = Join-Path $Stage $name
  if (Test-Path $src -PathType Container) {
    New-Item -ItemType Directory -Force -Path $dest | Out-Null
    $xd = @(
      "node_modules", ".venv", "venv", "dist", "__pycache__", ".pytest_cache",
      ".mypy_cache", ".ruff_cache", "test-results", "playwright-report",
      ".wwebjs_auth", ".wwebjs_cache", "storage", "runs"
    )
    $robo = @(
      $src, $dest, "/E", "/NFL", "/NDL", "/NJH", "/NJS", "/NC", "/NS", "/NP",
      "/XD"
    ) + $xd + @(
      "/XF", "*.pyc", "*.pyo", "*.exe", "*.blockmap", ".env", "user_config.json",
      "apikeys.py", "*.db", "*.sqlite3", "*.zip", "celerybeat-schedule*"
    )
    & robocopy @robo | Out-Null
    if ($LASTEXITCODE -ge 8) { throw "robocopy failed for $name exit=$LASTEXITCODE" }
  } else {
    Copy-Item -LiteralPath $src -Destination $dest -Force
  }
}

# Strip secrets under deploy/secrets except README
$secretsDir = Join-Path $Stage "deploy\secrets"
if (Test-Path $secretsDir) {
  Get-ChildItem $secretsDir -File -ErrorAction SilentlyContinue |
    Where-Object { $_.Name -ne "README.md" } |
    Remove-Item -Force -ErrorAction SilentlyContinue
}

# Drop heavy evidence binaries/screenshots from packaged docs (keep markdown)
Get-ChildItem -Path (Join-Path $Stage "docs") -Recurse -File -ErrorAction SilentlyContinue |
  Where-Object {
    $_.Extension -match '\.(png|jpg|jpeg|gif|webp|mp4|webm|zip|trace)$' -or
    $_.FullName -match '\\evidence\\browser\\test-results\\'
  } |
  ForEach-Object { Remove-Item -Force -LiteralPath $_.FullName -ErrorAction SilentlyContinue }

@(
  "ApplyX AI complete source package"
  "VERSION=$Version"
  "PACKAGED_AT=$Stamp"
  "ALEMBIC_HEAD=0081"
  "LOCKFILE=requirements.lock"
  "NOTE=Secrets (.env), venv, node_modules, storage, exe builds, and media evidence excluded."
  "POSTURE=Engineering locked; Forms A-F and live third-party enablement remain owner/ops."
) | Set-Content -Encoding utf8 (Join-Path $Stage "RELEASE_PACKAGE.txt")

if (Test-Path $ZipPath) { Remove-Item -Force $ZipPath }

Write-Host "Compressing -> $ZipPath ..."
Push-Location (Split-Path $Stage -Parent)
try {
  & tar -a -c -f $ZipPath $StageName
  if ($LASTEXITCODE -ne 0) { throw "tar zip failed: $LASTEXITCODE" }
} finally {
  Pop-Location
}

Remove-Item -Recurse -Force $Stage

$Item = Get-Item $ZipPath
Write-Host "OK"
Write-Host ("ZIP={0}" -f $Item.FullName)
Write-Host ("BYTES={0}" -f $Item.Length)
Write-Host ("MB={0:N1}" -f ($Item.Length / 1MB))
Write-Output $Item.FullName
