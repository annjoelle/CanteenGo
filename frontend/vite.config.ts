import basicSsl from '@vitejs/plugin-basic-ssl'
import react from '@vitejs/plugin-react'
import { defineConfig, loadEnv } from 'vite'

// The browser always calls the API on the same origin at /api/v1 (PRD §8).
// In development, Vite proxies /api to Uvicorn.
//
// Phones only allow the camera (QR scanning) on HTTPS, so `npm run dev:phone` serves the dev
// server over HTTPS on your local network with a self-signed certificate.
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')
  const https = env.VITE_HTTPS === '1'
  return {
    plugins: [react(), ...(https ? [basicSsl()] : [])],
    server: {
      port: 5173,
      host: https ? true : undefined,
      proxy: {
        '/api': { target: env.VITE_API_TARGET ?? 'http://localhost:8000', changeOrigin: false },
      },
    },
  }
})
