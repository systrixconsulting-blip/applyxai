/**
 * Local gateway for applyxai.test:
 *   http://applyxai.test/  (port 80)  -> Vite http://127.0.0.1:5173
 *   https://applyxai.test/ (port 443) -> Vite http://127.0.0.1:5173
 *
 * Keeps http://localhost:5173/ available directly on Vite.
 * Run: node scripts/dev_domain_proxy.mjs
 * Certs: scripts/setup_local_ssl.ps1
 */
import fs from "node:fs";
import http from "node:http";
import https from "node:https";
import net from "node:net";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(__dirname, "..");
const certDir = path.join(root, "certs", "local");
const pfxPath = path.join(certDir, "applyxai.test.pfx");
const passPath = path.join(certDir, "pfx.pass");

const TARGET_HOST = process.env.APPLYXAI_VITE_HOST || "127.0.0.1";
const TARGET_PORT = Number(process.env.APPLYXAI_VITE_PORT || 5173);
const HTTP_PORT = Number(process.env.APPLYXAI_HTTP_PORT || 80);
const HTTPS_PORT = Number(process.env.APPLYXAI_HTTPS_PORT || 443);

if (!fs.existsSync(pfxPath) || !fs.existsSync(passPath)) {
  console.error("Missing local SSL certs. Run: powershell -File scripts/setup_local_ssl.ps1");
  process.exit(1);
}

const passphrase = fs.readFileSync(passPath, "utf8").trim();
const pfx = fs.readFileSync(pfxPath);

function copyHeaders(src) {
  const out = { ...src };
  // Let Node set the correct length / encoding for the proxied response.
  delete out["content-length"];
  delete out["transfer-encoding"];
  return out;
}

function proxyHttp(req, res) {
  const headers = { ...req.headers };
  // Keep Host so Vite / backend institute routing still sees applyxai.test.
  const options = {
    hostname: TARGET_HOST,
    port: TARGET_PORT,
    path: req.url,
    method: req.method,
    headers,
  };
  const upstream = http.request(options, (up) => {
    res.writeHead(up.statusCode || 502, copyHeaders(up.headers));
    up.pipe(res);
  });
  upstream.on("error", (err) => {
    if (!res.headersSent) {
      res.writeHead(502, { "content-type": "text/plain" });
    }
    res.end(`ApplyXAI domain proxy: Vite not reachable on ${TARGET_HOST}:${TARGET_PORT}\n${err.message}`);
  });
  req.pipe(upstream);
}

function proxyUpgrade(req, socket, head) {
  const upstream = net.connect(TARGET_PORT, TARGET_HOST, () => {
    const lines = [`${req.method} ${req.url} HTTP/1.1`];
    for (const [key, value] of Object.entries(req.headers)) {
      if (value === undefined) continue;
      if (Array.isArray(value)) {
        for (const item of value) lines.push(`${key}: ${item}`);
      } else {
        lines.push(`${key}: ${value}`);
      }
    }
    lines.push("", "");
    upstream.write(lines.join("\r\n"));
    if (head?.length) upstream.write(head);
    socket.pipe(upstream);
    upstream.pipe(socket);
  });
  upstream.on("error", () => socket.destroy());
  socket.on("error", () => upstream.destroy());
}

const httpServer = http.createServer(proxyHttp);
httpServer.on("upgrade", proxyUpgrade);

const httpsServer = https.createServer({ pfx, passphrase }, proxyHttp);
httpsServer.on("upgrade", proxyUpgrade);

httpServer.listen(HTTP_PORT, "0.0.0.0", () => {
  console.log(`ApplyXAI HTTP  -> http://applyxai.test/  (proxy :${HTTP_PORT} -> :${TARGET_PORT})`);
});
httpsServer.listen(HTTPS_PORT, "0.0.0.0", () => {
  console.log(`ApplyXAI HTTPS -> https://applyxai.test/ (proxy :${HTTPS_PORT} -> :${TARGET_PORT})`);
});

httpServer.on("error", (err) => {
  console.error(`HTTP :${HTTP_PORT} failed:`, err.message);
  process.exit(1);
});
httpsServer.on("error", (err) => {
  console.error(`HTTPS :${HTTPS_PORT} failed:`, err.message);
  process.exit(1);
});
