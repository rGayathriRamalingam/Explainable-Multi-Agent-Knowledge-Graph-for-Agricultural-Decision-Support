import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 3000,
    proxy: {
      "/api": { 
        target: "http://127.0.0.1:8000", 
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api/, ""),
      },
      "/auth": { target: "http://127.0.0.1:8000", changeOrigin: true },
      "/query": { target: "http://127.0.0.1:8000", changeOrigin: true },
      "/health": { target: "http://127.0.0.1:8000", changeOrigin: true },
      "/voice": { target: "http://127.0.0.1:8000", changeOrigin: true },
      "/transcribe": { target: "http://127.0.0.1:8000", changeOrigin: true },
      "/kg": { target: "http://127.0.0.1:8000", changeOrigin: true },
      "/dashboard": { target: "http://127.0.0.1:8000", changeOrigin: true },
      "/weather": { target: "http://127.0.0.1:8000", changeOrigin: true },
    },
  },
  optimizeDeps: {
    include: ["react-force-graph", "cytoscape"],
  },
  build: {
    outDir: "dist",
    sourcemap: false,
    rollupOptions: {
      output: {
        manualChunks: {
          vendor: ["react", "react-dom"],
        },
      },
    },
  },
});
