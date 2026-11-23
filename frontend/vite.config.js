import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'
import { fileURLToPath } from 'node:url'
import { researchTransport } from './researchProxy.js'
import { legacyTransport } from './legacyProxy.js'

export default defineConfig(({ command, mode }) => {
  const transport = researchTransport(process.env.RENTWISE_RESEARCH_TARGET, command, mode)
  const legacy = legacyTransport(process.env.RENTWISE_LEGACY_TARGET, command, mode)
  return {
    plugins: [react()],
    // Built clients use relative URLs served by the submission ASGI app.
    define: {
      __RESEARCH_TRANSPORT_CONFIGURED__: JSON.stringify(command === 'build' || transport.configured),
      __LEGACY_TRANSPORT_CONFIGURED__: JSON.stringify(command === 'build' || legacy.configured),
    },
    server: { host: '127.0.0.1', proxy: { ...transport.proxy, ...legacy.proxy } },
    build: { rollupOptions: { input: {
      main: fileURLToPath(new URL('./index.html', import.meta.url)),
      research: fileURLToPath(new URL('./research-demo/index.html', import.meta.url)),
    } } },
  }
})
