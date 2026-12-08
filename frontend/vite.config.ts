/// <reference types="vitest/config" />
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// In development the API is proxied, so the browser sees one origin and the
// HttpOnly session cookies work without any CORS configuration.
const API_TARGET = process.env.APPLYXAI_API_URL ?? "http://127.0.0.1:8010";

// Local stand-in for applyxai.com: http://<institute>.applyxai.test:5173. Must match
// PLATFORM_ZONE in .env. .test does not auto-resolve, so the browser needs a hosts entry per
// institute (scripts/add_applyxai_test_hosts.ps1). The real applyxai.com is left alone.
const PLATFORM_ZONE = (process.env.VITE_PLATFORM_ZONE ?? "applyxai.test").toLowerCase();
const escapeRegExp = (text: string) => text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
const zoneHost = new RegExp(`(^|\\.)${escapeRegExp(PLATFORM_ZONE)}(:\\d+)?$`);

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: Number(process.env.VITE_DEV_PORT || 5173),
    strictPort: true,
    // Bind all IPv4 interfaces so the dev server is reachable on this PC
    // (http://127.0.0.1:5173) and from other devices on the same WiFi/LAN
    // (http://<LAN-IP>:5173, e.g. http://192.168.1.49:5173). The /api proxy
    // still forwards server-side to 127.0.0.1:8010, so the backend stays
    // loopback-only and no CORS change is needed. IPv4 Host headers are
    // always allowed by Vite, so no allowedHosts entry is required.
    // Lock back down to this machine only with VITE_DEV_HOST=127.0.0.1.
    host: process.env.VITE_DEV_HOST ?? "0.0.0.0",
    // Vite blocks hostnames that are neither an IP nor a *.localhost name, so
    // <institute>.applyxai.test needs an explicit entry (".zone" covers every institute).
    allowedHosts: [PLATFORM_ZONE, `.${PLATFORM_ZONE}`],
    proxy: {
      "/api": {
        target: API_TARGET,
        changeOrigin: true,
        // Institute outreach (Firecrawl + AI) can run longer than default proxy limits.
        timeout: 300_000,
        proxyTimeout: 300_000,
        // changeOrigin rewrites Host to the API address, which hides which institute the browser
        // is on. For <institute>.applyxai.test keep the browser's Host so the backend can
        // resolve the institute. Every other host (127.0.0.1, LAN IP) is rewritten as before.
        configure: (proxy) => {
          proxy.on("proxyReq", (proxyReq, req) => {
            const host = String(req.headers.host ?? "").toLowerCase();
            if (zoneHost.test(host)) proxyReq.setHeader("host", host);
          });
        },
      },
      "/robots.txt": { target: API_TARGET, changeOrigin: true },
      "/sitemap.xml": { target: API_TARGET, changeOrigin: true },
    },
  },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["./src/test/setup.ts"],
    css: false,
    exclude: ["**/node_modules/**", "**/dist/**", "e2e/**"],
  },
});
