# Start the applyxai.test HTTP/HTTPS gateway in front of Vite :5173.
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

$Setup = Join-Path $PSScriptRoot "setup_local_ssl.ps1"
& $Setup
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host ""
Write-Host "Keep Vite on http://localhost:5173 running." -ForegroundColor DarkGray
Write-Host "Domain URLs:" -ForegroundColor Cyan
Write-Host "  http://applyxai.test/"
Write-Host "  https://applyxai.test/"
Write-Host ""
node (Join-Path $PSScriptRoot "dev_domain_proxy.mjs")
