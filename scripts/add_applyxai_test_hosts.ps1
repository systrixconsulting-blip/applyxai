# Add this PC's institute subdomains to the Windows hosts file so that
# http://<institute>.applyxai.test:5173 resolves to this machine.
#
# .test (unlike .localhost) does not auto-resolve, so the browser needs one hosts line per
# institute. The live server does not need this: wildcard DNS *.applyxai.com covers every
# institute automatically.
#
# Run it once as Administrator (right-click -> Run with PowerShell, or from an elevated
# PowerShell). If you start it without Administrator it re-launches itself elevated.
# New institutes: run this again (it replaces the ApplyXAI section, never duplicates it).
$ErrorActionPreference = "Stop"

$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = New-Object Security.Principal.WindowsPrincipal($identity)
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    Write-Host "Not Administrator - re-launching elevated (approve the UAC prompt)..." -ForegroundColor Yellow
    Start-Process powershell -Verb RunAs -ArgumentList "-ExecutionPolicy Bypass -File `"$PSCommandPath`""
    exit 0
}

$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
$Python = Join-Path $Root "venv\Scripts\python.exe"
if (-not (Test-Path $Python)) { Write-Host "venv not found: $Python" -ForegroundColor Red; exit 1 }

$lines = & $Python -m backend.provision_subdomains --print-hosts
if ($LASTEXITCODE -ne 0 -or -not $lines) { Write-Host "Could not list institute subdomains." -ForegroundColor Red; exit 1 }

$Hosts = "C:\Windows\System32\drivers\etc\hosts"
$Backup = "$Hosts.applyxai-backup-$(Get-Date -Format yyyyMMdd-HHmmss)"
Copy-Item $Hosts $Backup -Force
Write-Host "Backup -> $Backup" -ForegroundColor DarkGray

$begin = "# === ApplyXAI local test domains BEGIN ==="
$end = "# === ApplyXAI local test domains END ==="
$body = ($lines -join "`r`n")

$content = [IO.File]::ReadAllText($Hosts)
$content = [regex]::Replace($content, "(?s)\r?\n?$begin\r?\n.*?\r?\n?$end\r?\n?", "`r`n")
$section = "$begin`r`n$body`r`n$end`r`n"
if (-not $content.EndsWith("`n")) { $content += "`r`n" }
[IO.File]::WriteAllText($Hosts, $content + $section)

Write-Host "Added to hosts:" -ForegroundColor Green
$lines | ForEach-Object { Write-Host "  $_" }
Write-Host ""
Write-Host "Refreshing DNS cache..." -ForegroundColor DarkGray
ipconfig /flushdns | Out-Null
Write-Host "Done. Open e.g. http://abc-coaching.applyxai.test:5173 (use your institute's first line above)." -ForegroundColor Cyan
pause
