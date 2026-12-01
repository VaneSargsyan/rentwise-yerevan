import { useState, useEffect, useRef } from 'react';
import * as maplibregl from 'maplibre-gl';
import { calculateRoute } from './mapRouting';
import { findNearestGeographic } from './geographicMapLayers';

const copy = {
  hy: {
    title: 'Մոտակա վայրեր',
    empty: 'Ընտրիր բնակարան ցանկից',
    metro: 'Մոտակա մետրո',
    universities: 'Մոտակա համալսարան',
    center: 'Քաղաքի կենտրոն',
    straight: 'Ուղիղ գծով',
    distance: 'Ճանապարհով',
    duration: 'Մեքենայով',
    route: 'Ցույց տալ ճանապարհը',
    clear: 'Մաքրել երթուղին',
    loading: 'Հաշվարկվում է...',
    error: 'Երթուղին հասանելի չէ։ Կրկին փորձիր։',
    approximate: 'Մոտավոր հաշվարկ՝ վարչական շրջանի կենտրոնից, ոչ բնակարանի հասցեից։',
    exact: 'Հաշվարկ՝ բնակարանի տրամադրված կոորդինատներից։',
    note: 'Մոտակա վայրն ընտրվում է ուղիղ գծով։ Երթուղին հաշվարկում է OSRM-ը։ Կետերը փոխանցվում են արտաքին ծառայությանը։',
    km: 'կմ',
    min: 'րոպե'
  },
  en: {
    title: 'Nearby places',
    empty: 'Select an apartment from the list',
    metro: 'Nearest metro',
    universities: 'Nearest university',
    center: 'City center',
    straight: 'Straight-line',
    distance: 'Road distance',
    duration: 'Driving time',
    route: 'Show route',
    clear: 'Clear route',
    loading: 'Calculating...',
    error: 'Route unavailable. Try again.',
    approximate: 'Approximate route from the district center, not the apartment address.',
    exact: 'Calculated from supplied apartment coordinates.',
    note: 'Nearest places are selected by straight-line distance. Coordinates are sent to OSRM for routing.',
    km: 'km',
    min: 'min'
  },
  ru: {
    title: 'Ближайшие места',
    empty: 'Выберите квартиру из списка',
    metro: 'Ближайшее метро',
    universities: 'Ближайший университет',
    center: 'Центр города',
    straight: 'По прямой',
    distance: 'По дороге',
    duration: 'На автомобиле',
    route: 'Показать маршрут',
    clear: 'Очистить маршрут',
    loading: 'Расчёт...',
    error: 'Маршрут недоступен. Повторите попытку.',
    approximate: 'Приблизительный маршрут от центра района, а не от адреса квартиры.',
    exact: 'Расчёт по предоставленным координатам квартиры.',
    note: 'Ближайшие места определяются по прямой. Координаты передаются сервису OSRM.',
    km: 'км',
    min: 'мин'
  }
};

const categories = [
  { key: 'metro', icon: '🚇', color: '#2563eb' },
  { key: 'universities', icon: '🎓', color: '#7c3aed' },
  { key: 'center', icon: '📍', color: '#ea580c' }
];

function clearLine(map) {
  if (!map) return;

  for (const id of ['rw-route-line', 'rw-route-outline']) {
    if (map.getLayer(id)) map.removeLayer(id);
  }

  if (map.getSource('rw-route-source')) {
    map.removeSource('rw-route-source');
  }
}

export default function MapRouteControls({
  mapRef,
  longitude,
  latitude,
  approximate,
  is3D,
  language = 'hy'
}) {
  const t = copy[language] || copy.hy;

  const [route, setRoute] = useState(null);
  const [loading, setLoading] = useState('');
  const [error, setError] = useState(false);

  const controllerRef = useRef(null);
  const destinationMarkerRef = useRef(null);

  const origin =
    Number.isFinite(longitude) &&
    Number.isFinite(latitude)
      ? [longitude, latitude]
      : null;

  const nearby = origin
    ? categories.map(category => ({
        ...category,
        point: findNearestGeographic(
          origin, category.key, language
        )
      })).filter(item => item.point)
    : [];

  function resetRoute() {
    const controller = controllerRef.current;
    controllerRef.current = null;
    controller?.abort();

    destinationMarkerRef.current?.remove();
    destinationMarkerRef.current = null;

    clearLine(mapRef.current);

    setRoute(null);
    setLoading('');
    setError(false);
  }

  useEffect(() => {
    const map = mapRef.current;

    if (!map || longitude == null || latitude == null) {
      return;
    }

    const element = document.createElement('div');

    element.className = 'rw-apartment-origin-pin';
    element.textContent = approximate ? '📍' : '🏠';
    element.title = approximate ? t.approximate : t.exact;

    const marker = new maplibregl.Marker({
      element,
      anchor: 'center'
    })
      .setLngLat([longitude, latitude])
      .addTo(map);

    return () => marker.remove();
  }, [mapRef, longitude, latitude, approximate, language]);

  useEffect(() => {
    return () => {
      const controller = controllerRef.current;
      controllerRef.current = null;
      controller?.abort();

      destinationMarkerRef.current?.remove();
      destinationMarkerRef.current = null;

      clearLine(mapRef.current);
    };
  }, [mapRef]);

  async function drawRoute(item) {
    const map = mapRef.current;

    if (!map || !origin || loading) return;

    resetRoute();

    const controller = new AbortController();

    controllerRef.current = controller;

    setLoading(item.key);

    const timeout = setTimeout(
      () => controller.abort(), 15000
    );

    try {
      const point = item.point;

      const result = await calculateRoute(
        origin,
        [point.longitude, point.latitude],
        controller.signal
      );

      if (
        controller.signal.aborted ||
        controllerRef.current !== controller ||
        mapRef.current !== map
      ) return;

      if (!map.isStyleLoaded()) {
        throw new Error('map_not_ready');
      }

      map.addSource('rw-route-source', {
        type: 'geojson',
        data: {
          type: 'Feature',
          properties: {},
          geometry: result.geometry
        }
      });

      map.addLayer({
        id: 'rw-route-outline',
        type: 'line',
        source: 'rw-route-source',
        layout: {
          'line-cap': 'round',
          'line-join': 'round'
        },
        paint: {
          'line-color': '#ffffff',
          'line-width': 10
        }
      });

      map.addLayer({
        id: 'rw-route-line',
        type: 'line',
        source: 'rw-route-source',
        layout: {
          'line-cap': 'round',
          'line-join': 'round'
        },
        paint: {
          'line-color': item.color,
          'line-width': 6
        }
      });

      const element = document.createElement('div');
      element.className = 'rw-apartment-origin-pin';
      element.style.background = item.color;
      element.textContent = item.icon;

      const popupContent = document.createElement('strong');
      popupContent.textContent = point.name;

      const popup = new maplibregl.Popup({
        offset: 24
      }).setDOMContent(popupContent);

      destinationMarkerRef.current = new maplibregl.Marker({
        element,
        anchor: 'center'
      })
        .setLngLat([point.longitude, point.latitude])
        .setPopup(popup)
        .addTo(map);

      const bounds = new maplibregl.LngLatBounds();

      result.geometry.coordinates.forEach(
        coordinate => bounds.extend(coordinate)
      );

      bounds.extend(origin);
      bounds.extend([point.longitude, point.latitude]);


      map.getContainer().scrollIntoView({
        behavior: 'smooth',
        block: 'center'
      });

      map.stop();

      map.fitBounds(bounds, {
        padding: {
          top: 60,
          bottom: 60,
          left: 45,
          right: 45
        },
        maxZoom: 17,
        pitch: 0,
        bearing: 0,
        duration: 1500
      });

      setRoute({
        ...result,
        category: item.key
      });

    } catch {
      if (controllerRef.current === controller) {
        clearLine(map);
        destinationMarkerRef.current?.remove();
        destinationMarkerRef.current = null;
        setError(true);
      }
    } finally {
      clearTimeout(timeout);

      if (controllerRef.current === controller) {
        setLoading('');
      }
    }
  }

  return (
    <div className="rw-route-controls rw-nearby-controls">
      <strong>{t.title}</strong>

      {!origin && <small>{t.empty}</small>}

      {origin && (
        <>
          <div className="rw-route-location-note">
            {approximate ? t.approximate : t.exact}
          </div>

          {nearby.map(item => (
            <article className="rw-nearby-card"
              key={item.key}
              style={{ borderLeftColor: item.color }}>

              <small>{item.icon} {t[item.key]}</small>

              <strong>{item.point.name}</strong>

              <small>
                {t.straight}: {
                  item.point.distanceKm.toFixed(2)
                } {t.km}
              </small>

              <button
                type="button"
                disabled={Boolean(loading)}
                style={{ background: item.color }}
                onClick={() => drawRoute(item)}
              >
                {loading === item.key
                  ? t.loading
                  : t.route}
              </button>

              {route?.category === item.key && (
                <div className="rw-route-result">
                  <small>{t.distance}</small>
                  <strong>
                    {route.distance.toFixed(2)} {t.km}
                  </strong>

                  <small>{t.duration}</small>
                  <strong>
                    ≈ {Math.ceil(route.duration)} {t.min}
                  </strong>
                </div>
              )}
            </article>
          ))}

          {error && <small role="alert">{t.error}</small>}

          {route && (
            <button type="button" onClick={resetRoute}>
              {t.clear}
            </button>
          )}

          <small className="rw-route-privacy">
            {t.note}
          </small>
        </>
      )}
    </div>
  );
}
