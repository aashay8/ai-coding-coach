import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Dev server proxies backend routes so the React app can use relative URLs
// (no hardcoded http://localhost:8000 scattered through the code, and CORS
// never has to enter the picture in development).
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/auth": "http://localhost:8000",
      "/problems": "http://localhost:8000",
      "/health": "http://localhost:8000",
    },
  },
});
