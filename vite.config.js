import { defineConfig } from "vite";
export default defineConfig({
  server: {
    allowedHosts: ["terminal.local"],
    proxy: { "/api": "http://127.0.0.1:8765", "/v1": "http://127.0.0.1:8765" },
  },
  build: { outDir: "dist" },
});
