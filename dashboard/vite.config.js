import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// The backend started with `uvicorn app:app --port 7860` (see the main README).
const backend = "http://127.0.0.1:7860";

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      "/compare": backend,
      "/results": backend,
      "/health": backend,
    },
  },
});
