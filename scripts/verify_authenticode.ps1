# Verify Authenticode signature on Desktop installer artifacts.
$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
$Dist = Join-Path $RepoRoot "dist"
$candidates = @(
  (Join-Path $Dist "ApplyXAI-Desktop-Setup.exe"),
  (Get-ChildItem -Path $Dist -Filter "ApplyXAI-Desktop-Setup-v*.exe" -ErrorAction SilentlyContinue | Sort-Object LastWriteTime -Descending | Select-Object -First 1 -ExpandProperty FullName)
) | Where-Object { $_ -and (Test-Path $_) } | Select-Object -Unique

if (-not $candidates.Count) {
  throw "No ApplyXAI-Desktop-Setup*.exe under $Dist. Build first."
}

$fail = 0
foreach ($path in $candidates) {
  $sig = Get-AuthenticodeSignature -FilePath $path
  Write-Host "=== $path ===" -ForegroundColor Cyan
  Write-Host "Status: $($sig.Status)"
  Write-Host "StatusMessage: $($sig.StatusMessage)"
  Write-Host "Signer: $($sig.SignerCertificate.Subject)"
  if ($sig.Status -eq "NotSigned") {
    Write-Host "FAIL: not signed" -ForegroundColor Red
    $fail = 1
  } elseif ($sig.Status -eq "Valid") {
    Write-Host "OK: trusted signature" -ForegroundColor Green
  } else {
    # Self-signed often lands as UnknownError / NotTrusted but still has a signature present.
    if ($sig.SignerCertificate) {
      Write-Host "OK: signature present (untrusted chain — expected for self-signed)" -ForegroundColor Yellow
    } else {
      Write-Host "FAIL: no signer certificate" -ForegroundColor Red
      $fail = 1
    }
  }
}

if ($fail -ne 0) { exit 1 }
Write-Host "Authenticode check finished." -ForegroundColor Green
