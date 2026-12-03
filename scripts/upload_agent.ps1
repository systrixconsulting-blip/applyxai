# Copy built desktop agent binaries to EC2 (not in git — run after build_agent.ps1).
$ErrorActionPreference = "Stop"

$Key = Join-Path $env:USERPROFILE ".ssh\new-applyxai-key.pem"
$Target = "ubuntu@ec2-32-237-22-143.ap-southeast-2.compute.amazonaws.com"
$RemoteDir = "/home/ubuntu/applyxai/dist"
$RepoRoot = Split-Path -Parent $PSScriptRoot

if (-not (Test-Path -LiteralPath $Key)) {
    throw "SSH key not found: $Key"
}

$files = @()
foreach ($name in @(
    "ApplyXAI-Agent-GUI.exe", "ApplyXAI-Agent.exe", "ApplyXAI-Agent-Setup.exe", "ApplyXAI-Agent-Windows.zip",
    "ApplyXAI-Desktop-Setup.exe", "ApplyXAI-Desktop-Windows.zip"
)) {
    $p = Join-Path (Join-Path $RepoRoot "dist") $name
    if (Test-Path -LiteralPath $p) { $files += Get-Item -LiteralPath $p }
}
$guiFolder = Join-Path (Join-Path $RepoRoot "dist") "ApplyXAI-Agent-GUI\ApplyXAI-Agent-GUI.exe"
$cliFolder = Join-Path (Join-Path $RepoRoot "dist") "ApplyXAI-Agent\ApplyXAI-Agent.exe"
foreach ($p in @($guiFolder, $cliFolder)) {
    if (Test-Path -LiteralPath $p) { $files += Get-Item -LiteralPath $p }
}

if (-not $files.Count) {
    throw "No agent exes under $RepoRoot\dist. Run scripts\build_agent.ps1 first."
}

Write-Host "Uploading $($files.Count) file(s) to $RemoteDir ..."
$SshOpts = @("-i", $Key, "-o", "StrictHostKeyChecking=accept-new", "-o", "ServerAliveInterval=30", "-o", "ServerAliveCountMax=120")
ssh @SshOpts $Target "mkdir -p $RemoteDir"
foreach ($f in $files) {
    Write-Host "  $($f.Name) ($([math]::Round($f.Length / 1MB, 1)) MB)"
    scp @SshOpts $f.FullName "${Target}:${RemoteDir}/"
    if ($LASTEXITCODE -ne 0) {
        throw "scp failed for $($f.Name) (exit $LASTEXITCODE). Remove partial files on server and retry."
    }
}
Write-Host "Done. Candidates download ApplyXAI Desktop via /api/automation/desktop-agent/download (sign in required)."
