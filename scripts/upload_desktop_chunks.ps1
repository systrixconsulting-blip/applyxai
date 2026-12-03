# Upload ApplyXAI-Desktop-Setup.exe in chunks (reliable over flaky SCP).
$ErrorActionPreference = "Stop"
$Key = Join-Path $env:USERPROFILE ".ssh\new-applyxai-key.pem"
$Target = "ubuntu@ec2-32-237-22-143.ap-southeast-2.compute.amazonaws.com"
$RemoteDir = "/home/ubuntu/applyxai/dist"
$RepoRoot = Split-Path -Parent $PSScriptRoot
$Exe = Join-Path $RepoRoot "dist\ApplyXAI-Desktop-Setup.exe"
$ChunkDir = Join-Path $RepoRoot "dist\upload-chunks"
$SshOpts = @("-i", $Key, "-o", "StrictHostKeyChecking=accept-new", "-o", "ServerAliveInterval=30", "-o", "ServerAliveCountMax=120")

if (-not (Test-Path -LiteralPath $Exe)) {
    throw "Missing $Exe — run scripts\build_desktop.ps1 -Release first."
}
if (-not (Test-Path -LiteralPath $ChunkDir)) {
    throw "Missing $ChunkDir — split the exe first or re-run this script's split step."
}

$expected = (Get-Item -LiteralPath $Exe).Length
$parts = Get-ChildItem -LiteralPath $ChunkDir -Filter "ApplyXAI-Desktop-Setup.exe.part*" | Sort-Object Name
if (-not $parts.Count) { throw "No chunk parts in $ChunkDir" }

ssh @SshOpts $Target "mkdir -p $RemoteDir/chunks"

$n = 0
foreach ($part in $parts) {
    $n++
    $remote = "$RemoteDir/chunks/$($part.Name)"
    $localLen = $part.Length
    $remoteLen = ssh @SshOpts $Target "if [ -f '$remote' ]; then stat -c '%s' '$remote'; else echo 0; fi"
    if ($remoteLen -eq "$localLen") {
        Write-Host "[$n/$($parts.Count)] $($part.Name) skip (already $localLen bytes)"
        continue
    }
    if ($remoteLen -ne "0") {
        ssh @SshOpts $Target "rm -f '$remote'"
    }
    $attempt = 0
    while ($true) {
        $attempt++
        Write-Host "[$n/$($parts.Count)] $($part.Name) ($([math]::Round($part.Length/1MB,1)) MB) attempt $attempt"
        scp -C @SshOpts $part.FullName "${Target}:${remote}"
        if ($LASTEXITCODE -eq 0) { break }
        if ($attempt -ge 8) { throw "scp failed after 8 attempts: $($part.Name)" }
        Start-Sleep -Seconds ([Math]::Min(60, 5 * $attempt))
    }
}

$assembleCmd = "cd $RemoteDir && rm -f ApplyXAI-Desktop-Setup.exe && cat chunks/ApplyXAI-Desktop-Setup.exe.part* > ApplyXAI-Desktop-Setup.exe && sz=`$(stat -c '%s' ApplyXAI-Desktop-Setup.exe) && echo assembled_bytes=`$sz && test `$sz -eq $expected && rm -rf chunks"
ssh @SshOpts $Target $assembleCmd
Write-Host "OK: $RemoteDir/ApplyXAI-Desktop-Setup.exe ($expected bytes)"
