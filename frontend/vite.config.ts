import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

// I udvikling sendes /api og /health videre til FastAPI på port 8010.
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: 5173,
    proxy: { "/api": "http://localhost:8010", "/health": "http://localhost:8010" },
  },
});
