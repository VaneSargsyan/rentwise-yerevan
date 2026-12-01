let lastRequest = 0;

export async function calculateRoute(origin, destination, signal) {
  const now = Date.now();

  if (now - lastRequest < 1100) {
    throw new Error('rate_limit');
  }

  lastRequest = now;

  const coordinates = [
    origin.join(','),
    destination.join(',')
  ].join(';');

  const url =
    'https://router.project-osrm.org/route/v1/driving/' +
    coordinates +
    '?overview=full&geometries=geojson&steps=false&generate_hints=false';

  const response = await fetch(url, {
    signal,
    credentials: 'omit',
    referrerPolicy: 'no-referrer'
  });

  if (!response.ok) {
    throw new Error('route_unavailable');
  }

  const data = await response.json();
  const route = data.routes?.[0];

  if (
    data.code !== 'Ok' ||
    !route ||
    route.geometry?.type !== 'LineString' ||
    !Number.isFinite(route.distance) ||
    !Number.isFinite(route.duration)
  ) {
    throw new Error('route_unavailable');
  }

  return {
    geometry: route.geometry,
    distance: route.distance / 1000,
    duration: route.duration / 60
  };
}
