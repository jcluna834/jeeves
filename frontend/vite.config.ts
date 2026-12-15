import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// The API runs on :8000; proxying /api keeps the browser on one origin
// (no CORS in dev, and receipt image URLs like /api/receipts/1/file just work).
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: 5173,
    proxy: { '/api': 'http://localhost:8000', '/health': 'http://localhost:8000' },
  },
})
