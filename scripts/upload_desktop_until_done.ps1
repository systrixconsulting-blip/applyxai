# Retry upload_desktop_chunks.ps1 until all parts land (for flaky SCP).
$ErrorActionPreference = "Continue"
$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $RepoRoot
$log = Join-Path $RepoRoot "dist\upload-chunks.log"
while ($true) {
    $ts = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    "=== $ts retry ===" | Tee-Object -FilePath $log -Append
    try {
        & (Join-Path $PSScriptRoot "upload_desktop_chunks.ps1") 2>&1 | Tee-Object -FilePath $log -Append
        if ($LASTEXITCODE -eq 0) {
            Write-Host "Upload complete." -ForegroundColor Green
            exit 0
        }
    } catch {
        $_ | Out-String | Tee-Object -FilePath $log -Append
    }
    Start-Sleep -Seconds 30
}
