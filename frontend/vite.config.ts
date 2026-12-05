import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// During development, requests to /api/* are forwarded to the FastAPI backend,
// so the browser never has to deal with CORS. Change the target if your
// backend runs elsewhere (set VITE_DEV_API_TARGET in frontend/.env).
const apiTarget = process.env.VITE_DEV_API_TARGET ?? "http://127.0.0.1:8000";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  build: {
    // Keep flag SVGs as separate files (loaded only when shown) instead of inlining
    // all ~265 of them into the JavaScript bundle.
    assetsInlineLimit: (file) => (file.includes("country-flag-icons") ? false : undefined),
  },
  server: {
    port: 5173,
    proxy: {
      "/api": { target: apiTarget, changeOrigin: true },
    },
  },
});
