/// <reference types="vitest/config" />
// GrayBench console web (task C2). Vite binds 127.0.0.1 only; dev (5173) and preview (4173) proxy
// /v1 — including the SSE stream, unbuffered — to the read-only console API on 127.0.0.1:8787, so the
// browser stays same-origin. No external network at runtime: fonts and icons are bundled.
import react from "@vitejs/plugin-react";
import { defineConfig, type ProxyOptions } from "vite";

const API = "http://127.0.0.1:8787";

const proxy: Record<string, ProxyOptions> = {
  "/v1": {
    target: API,
    changeOrigin: false,
    // Keep server-sent events unbuffered: no compression negotiation and no response timeout.
    headers: { "Accept-Encoding": "identity" },
    timeout: 0,
    proxyTimeout: 0,
  },
};

export default defineConfig({
  plugins: [react()],
  server: { host: "127.0.0.1", port: 5173, strictPort: true, proxy },
  preview: { host: "127.0.0.1", port: 4173, strictPort: true, proxy },
  build: {
    target: "es2023",
    sourcemap: false,
    manifest: true, // scripts/check-bundle.mjs reads it to find the initial chunks
    chunkSizeWarningLimit: 600,
  },
  test: {
    environment: "jsdom",
    include: ["test/**/*.test.{ts,tsx,mjs}"],
    setupFiles: ["test/setup.ts"],
    css: false,
    restoreMocks: true,
  },
});
