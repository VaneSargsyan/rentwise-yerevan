// Configuration only. The legacy map service is independent of research/data use.
import { researchTransport } from './researchProxy.js';
export function legacyTransport(target, command = 'serve', mode = 'development') {
  const validated = researchTransport(target, command, mode);
  if (!validated.configured) return { configured: false, proxy: undefined };
  return { configured: true, proxy: { '^/api/(location|amenities)/': {
    target: new URL(target).origin, changeOrigin: false, ws: false, followRedirects: false,
  } } };
}
