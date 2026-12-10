import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  build: {
    rollupOptions: {
      output: {
        manualChunks(id) {
          const modulePath = id.split(String.fromCharCode(92)).join('/')
          if (modulePath.includes('/node_modules/recharts/')) return 'charts'
          if (modulePath.includes('/node_modules/@xyflow/') || modulePath.includes('/node_modules/@reactflow/')) return 'evidence-graph-vendor'
        },
      },
    },
  },
  server: {
    proxy: {
      '/api': 'http://127.0.0.1:8000',
      '/ws': { target: 'ws://127.0.0.1:8000', ws: true },
    },
  },
})
