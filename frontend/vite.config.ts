
import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig, searchForWorkspaceRoot } from 'vite'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    host: '127.0.0.1',
    strictPort: true,
    fs: { allow: [searchForWorkspaceRoot(process.cwd()), '../assets'] },
    proxy: {
      '/api': process.env.SOVA_API_TARGET ?? 'http://127.0.0.1:8000',
      '/health': process.env.SOVA_API_TARGET ?? 'http://127.0.0.1:8000',
    },
  },
})
