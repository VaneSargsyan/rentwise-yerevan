import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import { fileURLToPath } from 'node:url'

export default defineConfig({
  plugins: [react()],
  base: '/admin/',
  root: fileURLToPath(new URL('./admin', import.meta.url)),
  build: {
    assetsInlineLimit: 0,
    outDir: '../dist-admin',
    emptyOutDir: true
  }
})
