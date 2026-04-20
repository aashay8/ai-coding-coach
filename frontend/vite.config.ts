import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// The backend mounts every API route under /api/* (see backend/app/main.py).
// That namespace is reserved for the server, so direct browser navigation to
// any React route — including /problems/:slug — hits Vite, loads index.html,
// and the router handles auth-gating and redirects. /health is at the root
// by ops convention.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": "http://localhost:8000",
      "/health": "http://localhost:8000",
    },
  },
});
