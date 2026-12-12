# Post-sign Desktop installer artifacts with Authenticode (avoids electron-builder winCodeSign symlink needs).
# Requires CSC_LINK (.pfx path) and CSC_KEY_PASSWORD.
$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
$Dist = Join-Path $RepoRoot "dist"

if ([string]::IsNullOrWhiteSpace($env:CSC_LINK)) {
  throw "Set CSC_LINK to your .pfx path (and CSC_KEY_PASSWORD)."
}
$Pfx = $env:CSC_LINK -replace '^file:///', '' -replace '^file://', ''
if (-not (Test-Path $Pfx)) { throw "CSC_LINK not found: $Pfx" }
if ([string]::IsNullOrWhiteSpace($env:CSC_KEY_PASSWORD)) {
  throw "Set CSC_KEY_PASSWORD for the PFX."
}

$Secure = ConvertTo-SecureString -String $env:CSC_KEY_PASSWORD -Force -AsPlainText
$Cert = Get-PfxData -FilePath $Pfx -Password $Secure
$Signer = $Cert.EndEntityCertificates | Select-Object -First 1
if (-not $Signer) { throw "No end-entity certificate in $Pfx" }

$targets = @(
  (Join-Path $Dist "ApplyXAI-Desktop-Setup.exe"),
  (Get-ChildItem -Path $Dist -Filter "ApplyXAI-Desktop-Setup-v*.exe" -ErrorAction SilentlyContinue | Sort-Object LastWriteTime -Descending | Select-Object -First 1 -ExpandProperty FullName),
  (Join-Path $Dist "win-unpacked\ApplyXAI.exe")
) | Where-Object { $_ -and (Test-Path $_) } | Select-Object -Unique

if (-not $targets.Count) {
  throw "No desktop artifacts under $Dist. Build first (unsigned is fine)."
}

foreach ($path in $targets) {
  Write-Host "Signing $path ..." -ForegroundColor Cyan
  $result = Set-AuthenticodeSignature -FilePath $path -Certificate $Signer -TimestampServer "http://timestamp.digicert.com" -HashAlgorithm SHA256
  Write-Host "  Status: $($result.Status)  Signer: $($result.SignerCertificate.Subject)"
  if ($result.Status -eq "NotSigned" -or -not $result.SignerCertificate) {
    throw "Failed to sign $path (Status=$($result.Status))"
  }
}

& (Join-Path $RepoRoot "scripts\verify_authenticode.ps1")
