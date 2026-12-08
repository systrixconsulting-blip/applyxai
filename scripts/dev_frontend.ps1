# Start Vite on http://127.0.0.1 (port 80, proxies /api -> port 8010).
# Vite binds 0.0.0.0 (see frontend/vite.config.ts), so other devices on the
# same WiFi/LAN can also open http://<LAN-IP>.
# Institute subdomains need a hosts entry first (scripts/add_applyxai_test_hosts.ps1):
#   http://abc-coaching.applyxai.test/        (no port, port 80)
# Set VITE_DEV_PORT=5173 before running this script to use the old dev port instead.
# Set VITE_DEV_HOST=127.0.0.1 to lock it to this PC only.
# NOTE: if XAMPP Apache is started it also wants port 80 - stop one of them first.
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location (Join-Path $Root "frontend")
if (-not $env:VITE_DEV_PORT) { $env:VITE_DEV_PORT = "80" }
$Port = $env:VITE_DEV_PORT
$Suff = if ($Port -eq "80") { "" } else { ":$Port" }
Write-Host "ApplyXAI frontend -> http://127.0.0.1$Suff" -ForegroundColor Cyan
$LanIp = Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue |
  Where-Object { $_.IPAddress -match '^(192\.168\.|10\.|172\.(1[6-9]|2[0-9]|3[01])\.)' -and $_.PrefixOrigin -ne 'WellKnown' } |
  Select-Object -First 1 -ExpandProperty IPAddress
if ($LanIp) {
  Write-Host "  Same-WiFi devices   -> http://${LanIp}$Suff" -ForegroundColor Green
}
Write-Host "  Institute example   -> http://abc-coaching.applyxai.test$Suff" -ForegroundColor Green
Write-Host "  API (loopback only) -> http://127.0.0.1:8010 (via /api proxy)" -ForegroundColor DarkGray
npm run dev
