import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// The dashboard is served by Bagisto at /research and talks to the Python
// service through the Laravel passthrough at /api/cosdl, so the browser stays
// on a single origin in both dev and production.
export default defineConfig({
  plugins: [react()],
  base: "/research-app/",
  build: {
    // Build straight into Bagisto's public webroot so `npm run build` is the
    // only step needed to publish the dashboard at /research.
    outDir: "../../public/research-app",
    emptyOutDir: true,
  },
  server: {
    port: 5173,
    proxy: {
      "/api/cosdl": {
        target: "http://127.0.0.1:8001",
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api\/cosdl/, ""),
      },
    },
  },
});
