# Career Connect (Android)

Candidate mobile app for ApplyX AI — **Career Connect powered by ApplyXAI**.

## Product rules

- Writable: chat (agent/Team/institute) + attachments + OTP/password secrets (5‑minute wipe), Away mode, password reset, logout
- Read-only: dashboard, jobs, applications, interviews, offers, profile summary
- Billing hidden when `institute_managed`
- No 2FA in this app
- Chat labels: You · Internal agent · Team · Institute (never “ApplyXAI” in bubbles)

## APK (local debug)

Built artifact (after `assembleLocalDebug`):

- `android/CareerConnect-local-debug.apk`
- or `android/app/build/outputs/apk/local/debug/app-local-debug.apk`

Install on a device/emulator:

```bat
adb install -r android\CareerConnect-local-debug.apk
```

Rebuild:

```bat
cd android
set JAVA_HOME=%CD%\.tools\jdk-17.0.13+11
set ANDROID_HOME=%CD%\.tools\android-sdk
gradlew.bat :app:assembleLocalDebug
```

## Setup

1. Open the `android/` folder in Android Studio (Ladybug+ / AGP 8.7), **or** use the local toolchain under `android/.tools/`.
2. Product flavor **local** auto-picks your PC LAN IP for `API_BASE_URL` (override with `-PcareerConnect.apiHost=192.168.x.x` or env `CAREER_CONNECT_API_HOST`). Emulator fallback is `10.0.2.2`.
3. Run the FastAPI API on port **8010 bound to `0.0.0.0`** so a physical phone can connect (same Wi‑Fi as the PC).
4. Sign in with a candidate account — the app sends `X-Client: career-connect` automatically.

```bash
# from repo root (or .\scripts\dev_api.ps1)
venv\Scripts\python -m uvicorn backend.app.main:app --reload --host 0.0.0.0 --port 8010
```

## Deep links

- `careerconnect://reset?token=…` — password reset
- `careerconnect://chat/agent` / `careerconnect://chat/institute` — chat (FCM data)

## Package

`com.applyxai.careerconnect`
