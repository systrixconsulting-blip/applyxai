# Create a local trusted cert for applyxai.test (+ wildcard) used by scripts/dev_domain_proxy.mjs.
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$CertDir = Join-Path $Root "certs\local"
New-Item -ItemType Directory -Force -Path $CertDir | Out-Null

$Friendly = "ApplyXAI Local Dev SSL"
$Existing = Get-ChildItem Cert:\CurrentUser\My |
  Where-Object { $_.FriendlyName -eq $Friendly -and $_.NotAfter -gt (Get-Date) } |
  Select-Object -First 1

if ($Existing) {
  Write-Host "Reusing existing certificate $($Existing.Thumbprint)" -ForegroundColor DarkGray
  $cert = $Existing
} else {
  Write-Host "Creating self-signed certificate for applyxai.test..." -ForegroundColor Cyan
  $cert = New-SelfSignedCertificate `
    -DnsName @("applyxai.test", "*.applyxai.test", "localhost", "127.0.0.1") `
    -CertStoreLocation "Cert:\CurrentUser\My" `
    -FriendlyName $Friendly `
    -NotAfter (Get-Date).AddYears(5) `
    -KeyAlgorithm RSA `
    -KeyLength 2048 `
    -KeyExportPolicy Exportable `
    -HashAlgorithm SHA256 `
    -TextExtension @("2.5.29.37={text}1.3.6.1.5.5.7.3.1")
}

$PfxPath = Join-Path $CertDir "applyxai.test.pfx"
$CerPath = Join-Path $CertDir "applyxai.test.cer"
$PassPath = Join-Path $CertDir "pfx.pass"
$PassText = "applyxai-local-dev"
$Secure = ConvertTo-SecureString -String $PassText -Force -AsPlainText

Export-PfxCertificate -Cert $cert -FilePath $PfxPath -Password $Secure | Out-Null
Export-Certificate -Cert $cert -FilePath $CerPath -Type CERT | Out-Null
Set-Content -Path $PassPath -Value $PassText -NoNewline -Encoding ascii

# Trust for this Windows user so Chrome/Edge stop warning.
$Trusted = Get-ChildItem Cert:\CurrentUser\Root -ErrorAction SilentlyContinue |
  Where-Object { $_.Thumbprint -eq $cert.Thumbprint }
if (-not $Trusted) {
  try {
    Import-Certificate -FilePath $CerPath -CertStoreLocation Cert:\CurrentUser\Root | Out-Null
    Write-Host "Installed cert into CurrentUser\\Root (trusted for this user)." -ForegroundColor Green
  } catch {
    Write-Host "Could not auto-trust cert: $($_.Exception.Message)" -ForegroundColor Yellow
    Write-Host "Double-click $CerPath and install to 'Trusted Root Certification Authorities'." -ForegroundColor Yellow
  }
} else {
  Write-Host "Certificate already trusted." -ForegroundColor DarkGray
}

Write-Host "PFX -> $PfxPath" -ForegroundColor Cyan
Write-Host "CER -> $CerPath" -ForegroundColor Cyan
