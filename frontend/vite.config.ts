import react from '@vitejs/plugin-react'
import { defineConfig, loadEnv } from 'vite'

// The browser always calls the API on the same origin at /api/v1 (PRD §8).
// In development, Vite proxies /api to Uvicorn.
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')
  return {
    plugins: [react()],
    server: {
      port: 5173,
      proxy: {
        '/api': { target: env.VITE_API_TARGET ?? 'http://localhost:8000', changeOrigin: false },
      },
    },
  }
})
