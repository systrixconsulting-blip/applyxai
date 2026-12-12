# Authenticode signing (ApplyXAI Desktop)

Unsigned NSIS installers trigger Windows SmartScreen. Soft-launch can ship unsigned; production-quality downloads should be signed.

## Required env (build machine)

| Variable | Meaning |
|----------|---------|
| `CSC_LINK` | Path to `.pfx` / `.p12`, or `file://` URI, or base64 of the PFX |
| `CSC_KEY_PASSWORD` | PFX password |
| `CSC_IDENTITY_AUTO_DISCOVERY` | Optional; set `false` to force `CSC_LINK` only |

[scripts/build_desktop.ps1](../scripts/build_desktop.ps1) packages the NSIS installer **unsigned** first (avoids electron-builder `winCodeSign` symlink / Developer Mode failures), then post-signs with [scripts/sign_desktop_artifacts.ps1](../scripts/sign_desktop_artifacts.ps1) when `CSC_LINK` is set.

## Production (OV/EV cert)

1. Obtain a code-signing certificate (OV or EV recommended for SmartScreen reputation).
2. Export as PFX (private key included).
3. On the build PC (never commit the PFX):

```powershell
$env:CSC_LINK = "C:\certs\applyxai-codesign.pfx"
$env:CSC_KEY_PASSWORD = "<password>"
.\scripts\build_desktop.ps1 -Release   # packages, then post-signs Setup.exe
.\scripts\verify_authenticode.ps1
# Or sign an already-built installer only:
.\scripts\sign_desktop_artifacts.ps1
.\scripts\upload_agent.ps1   # or scp dist\ApplyXAI-Desktop-Setup*.exe to EC2 dist/
```

4. Confirm SmartScreen quieter after reputation builds up (EV helps faster).

## Dev-only self-signed (pipeline check)

Creates a **local** cert that proves signing works. **Does not** calm SmartScreen for public users.

```powershell
.\scripts\new_dev_codesign_cert.ps1
# sets CSC_LINK + CSC_KEY_PASSWORD for the current session
.\scripts\build_desktop.ps1 -Release
.\scripts\verify_authenticode.ps1
```

## Verify

```powershell
.\scripts\verify_authenticode.ps1
# Expect Status = Valid (or UnknownError for untrusted self-signed, but SignatureType Present)
Get-AuthenticodeSignature .\dist\ApplyXAI-Desktop-Setup.exe | Format-List *
```
