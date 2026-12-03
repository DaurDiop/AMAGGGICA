import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Il sorgente sta qui; "npm run build" scrive i file pronti in ../frontend, che FastAPI monta su "/".
// Chi non tocca il frontend non ha bisogno di Node: la build è nel repository.
export default defineConfig({
  plugins: [react()],
  base: "./",
  build: { outDir: "../frontend", emptyOutDir: true },
  server: { port: 5173, proxy: { "/api": "http://localhost:8000" } },
});
