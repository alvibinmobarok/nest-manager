import { defineConfig, loadEnv } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

// In development the API runs on :8000 and Vite proxies /api to it, so the
// browser talks to one origin. In production set VITE_API_URL instead.
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), "");
  const apiTarget = env.VITE_DEV_API_PROXY || "http://localhost:8000";
  return {
    plugins: [react(), tailwindcss()],
    server: {
      port: 5173,
      proxy: { "/api": { target: apiTarget, changeOrigin: true } },
    },
    preview: {
      port: 4173,
      proxy: { "/api": { target: apiTarget, changeOrigin: true } },
    },
    build: {
      chunkSizeWarningLimit: 900,
    },
  };
});
