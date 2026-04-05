import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: {
    port: 3000,
    proxy: {
      '/query': { target: 'http://127.0.0.1:8000', changeOrigin: true },
      '/health': { target: 'http://127.0.0.1:8000', changeOrigin: true },
      '/voice': { target: 'http://127.0.0.1:8000', changeOrigin: true },
      '/kg': { target: 'http://127.0.0.1:8000', changeOrigin: true },
      '/dashboard': { target: 'http://127.0.0.1:8000', changeOrigin: true },
      '/auth': { target: 'http://127.0.0.1:8000', changeOrigin: true },
      '/weather': { target: 'http://127.0.0.1:8000', changeOrigin: true },
    }
  },
  optimizeDeps: {
    include: ['react-force-graph-2d', 'cytoscape'],
  },
})
