// Vite configuration only: never imported into the client bundle.
export function researchTransport(target, command = 'serve', mode = 'development') {
  if (!target || command !== 'serve' || mode === 'production') return { configured: false, proxy: undefined };
  let url;
  try { url = new URL(target); } catch { throw new Error('RENTWISE_RESEARCH_TARGET must be an explicit HTTP loopback origin with a port'); }
  if (url.protocol !== 'http:' || !['127.0.0.1', '[::1]'].includes(url.hostname) || !url.port || url.username || url.password || url.pathname !== '/' || url.search || url.hash) throw new Error('RENTWISE_RESEARCH_TARGET must be an explicit HTTP loopback origin with a port');
  return { configured: true, proxy: { '^/api/research/synthetic/': { target: url.origin, changeOrigin: false, ws: false, followRedirects: false } } };
}
