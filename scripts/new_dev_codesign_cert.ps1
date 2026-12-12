# Create a self-signed code-signing cert for local Authenticode pipeline tests.
# NOT trusted by Windows SmartScreen for public downloads — production needs a real OV/EV cert.
$ErrorActionPreference = "Stop"

$OutDir = Join-Path $env:USERPROFILE "Documents\applyxai-certs"
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
$PfxPath = Join-Path $OutDir "applyxai-dev-codesign.pfx"
$PasswordPlain = if ($env:APPLYXAI_DEV_CSC_PASSWORD) { $env:APPLYXAI_DEV_CSC_PASSWORD } else { "ApplyXaiDevSign!LocalOnly" }
$Secure = ConvertTo-SecureString -String $PasswordPlain -Force -AsPlainText

$existing = Get-ChildItem Cert:\CurrentUser\My -CodeSigningCert -ErrorAction SilentlyContinue |
  Where-Object { $_.Subject -eq "CN=ApplyXAI Dev CodeSign" } |
  Select-Object -First 1

if (-not $existing) {
  Write-Host "Creating self-signed code signing certificate (CurrentUser\My)..." -ForegroundColor Cyan
  $existing = New-SelfSignedCertificate `
    -Type CodeSigningCert `
    -Subject "CN=ApplyXAI Dev CodeSign" `
    -KeyExportPolicy Exportable `
    -KeySpec Signature `
    -KeyLength 2048 `
    -HashAlgorithm SHA256 `
    -NotAfter (Get-Date).AddYears(2) `
    -CertStoreLocation "Cert:\CurrentUser\My"
} else {
  Write-Host "Reusing existing CN=ApplyXAI Dev CodeSign certificate." -ForegroundColor DarkGray
}

Export-PfxCertificate -Cert $existing -FilePath $PfxPath -Password $Secure | Out-Null
$env:CSC_LINK = $PfxPath
$env:CSC_KEY_PASSWORD = $PasswordPlain
$env:CSC_IDENTITY_AUTO_DISCOVERY = "false"

Write-Host "Exported: $PfxPath" -ForegroundColor Green
Write-Host "Session env set: CSC_LINK, CSC_KEY_PASSWORD" -ForegroundColor Green
Write-Host "WARNING: Self-signed — SmartScreen will still warn end users. Use OV/EV for production." -ForegroundColor Yellow
Write-Host "Next: .\scripts\build_desktop.ps1 -Release ; .\scripts\verify_authenticode.ps1" -ForegroundColor Cyan
