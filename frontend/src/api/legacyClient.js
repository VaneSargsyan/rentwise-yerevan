const configured = typeof __LEGACY_TRANSPORT_CONFIGURED__ === 'boolean' && __LEGACY_TRANSPORT_CONFIGURED__;
const routes = new Set(['/api/location/analyze','/api/amenities/nearby','/api/amenities/schools','/api/amenities/kindergartens','/api/amenities/pharmacies','/api/amenities/universities']);
export function createLegacyClient({ enabled = configured, fetchImpl = (...args) => globalThis.fetch(...args) } = {}) {
  return (path, options = {}) => {
    if (!enabled || !routes.has(path)) return Promise.reject(new Error('legacy_service_unavailable'));
    return fetchImpl(path, { ...options, credentials: 'omit', mode: 'same-origin', redirect: 'error' });
  };
}
export const legacyFetch = createLegacyClient();
