import { legacyFetch } from './legacyClient.js';

export const amenityCategories = ['schools', 'kindergartens', 'pharmacies', 'universities'];
const providerErrors = new Set(['provider_failed', 'provider_timeout']);

export async function postMap(path, location, signal, fetchMap = legacyFetch, timeoutMs = 5000) {
  const controller = new AbortController();
  const cancel = () => controller.abort();
  if (signal?.aborted) cancel();
  signal?.addEventListener('abort', cancel, { once: true });
  const timer = setTimeout(cancel, timeoutMs);
  try {
    const response = await fetchMap(path, {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(location), signal: controller.signal,
    });
    if (!response.ok) throw new Error('map_request_failed');
    return await response.json();
  } finally {
    clearTimeout(timer);
    signal?.removeEventListener('abort', cancel);
  }
}

function validPoint(point) {
  return point && typeof point.id === 'string' && point.id.length > 0
    && typeof point.name === 'string' && point.name.trim().length > 0
    && point.names && typeof point.names === 'object' && !Array.isArray(point.names)
    && Object.entries(point.names).every(([locale, name]) => ['hy', 'en', 'ru'].includes(locale) && typeof name === 'string')
    && Number.isFinite(point.latitude) && Math.abs(point.latitude) <= 90
    && Number.isFinite(point.longitude) && Math.abs(point.longitude) <= 180
    && Number.isFinite(point.distance_km) && point.distance_km >= 0 && point.distance_km <= 2;
}

function validResult(result, category) {
  if (result?.category !== category || result.radius_km !== 2 || result.distance_type !== 'straight_line') return false;
  if (result.status === 'unavailable' || result.status === 'error') {
    return result.items === null && result.data_kind === null && result.source === null
      && (result.status === 'unavailable' ? result.reason === 'no_verified_coverage' : providerErrors.has(result.reason));
  }
  return (result.status === 'empty' || result.status === 'success')
    && result.data_kind === 'verified' && typeof result.source === 'string' && result.source.trim().length > 0
    && result.reason === null && Array.isArray(result.items) && result.items.length <= 5
    && result.items.every(validPoint) && new Set(result.items.map(point => point.id)).size === result.items.length
    && (result.status === 'empty' ? result.items.length === 0 : result.items.length > 0);
}

export async function loadAmenities(location, signal, fetchMap, timeoutMs) {
  const results = await postMap('/api/amenities/nearby', location, signal, fetchMap, timeoutMs);
  if (!results || !amenityCategories.every(category => validResult(results[category], category))) {
    throw new Error('invalid_amenity_response');
  }
  return results;
}
