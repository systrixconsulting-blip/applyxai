/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_CONTACT_EMAIL?: string;
  readonly VITE_AGENT_SERVER_URL?: string;
  /** Optional direct URL for the desktop agent (CDN); otherwise uses /api/automation/desktop-agent/download */
  readonly VITE_AGENT_DOWNLOAD_URL?: string;
  /** Optional direct URL for the Android APK (CDN/Play); otherwise uses /api/automation/android-app/download */
  readonly VITE_ANDROID_APP_URL?: string;
  readonly VITE_DESKTOP_BUILD?: string;
  readonly VITE_PUBLIC_WEBSITE_URL?: string;
}
