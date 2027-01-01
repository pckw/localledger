import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

// Development mode (ADR 0008): `uv run localledger --dev` serves the API on a
// fixed port with a fixed token; the proxy forwards /api and adds the token.
const devPort = process.env.LOCALLEDGER_DEV_PORT ?? '8765'
const devToken = process.env.LOCALLEDGER_DEV_TOKEN ?? 'localledger-dev'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  // Relative asset paths: the build is served by the local FastAPI backend.
  base: './',
  server: {
    host: '127.0.0.1',
    proxy: {
      '/api': {
        target: `http://127.0.0.1:${devPort}`,
        changeOrigin: true,
        headers: { 'X-LocalLedger-Token': devToken },
      },
    },
  },
  test: {
    environment: 'jsdom',
    include: ['src/**/*.test.{ts,tsx}'],
    setupFiles: ['src/test/setup.ts'],
  },
})
