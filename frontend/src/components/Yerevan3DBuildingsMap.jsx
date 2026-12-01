import React, { useEffect, useRef, useState } from 'react';
import * as maplibregl from 'maplibre-gl';
import mapWorkerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url';
import 'maplibre-gl/dist/maplibre-gl.css';
import { districtMapCenter } from './districtMapCenters';
import {
  createGeographicMarkers,
  getGeographicOptions,
  geographicLayerLabels
} from './geographicMapLayers';
import './GeographicMapLayers.css';
import MapRouteControls from './MapRouteControls';



const BUILDING_SOURCE = 'yerevan-buildings';
const BUILDING_LAYER = 'building';
const BUILDING_FILTER = ['!=', ['get', 'hide_3d'], true];
const sourceHeight = ['max', ['to-number', ['get', 'height'], 0], ['to-number', ['get', 'render_height'], 0]];
const floors = ['max', ['to-number', ['get', 'levels'], 0], ['to-number', ['get', 'building:levels'], 0]];
const height = ['case', ['>', sourceHeight, 0], sourceHeight, ['>', floors, 0], ['*', floors, 3], 10];
const sourceBase = ['max', 0, ['to-number', ['get', 'render_min_height'], 0]];

const REAL_YEREVAN_3D_STYLE = {
  version: 8,
  sources: {
    'osm-base': {
      type: 'raster',
      tiles: ['https://tile.openstreetmap.org/{z}/{x}/{y}.png'],
      tileSize: 256,
      attribution: '&copy; OpenStreetMap contributors',
    },
    [BUILDING_SOURCE]: {
      type: 'vector',
      url: 'https://tiles.openfreemap.org/planet',
      attribution: '<a href="https://openfreemap.org/">OpenFreeMap</a> · © OpenMapTiles · © OpenStreetMap contributors',
    },
  },
  layers: [
    {
      id: 'osm-streets',
      type: 'raster',
      source: 'osm-base',
      minzoom: 0,
      maxzoom: 19,
      paint: {
        'raster-saturation': -0.45,
        'raster-contrast': 0.15,
      },
    },
    {
      id: 'rw-real-3d-buildings',
      type: 'fill-extrusion',
      source: BUILDING_SOURCE,
      'source-layer': BUILDING_LAYER,
      minzoom: 13,
      filter: BUILDING_FILTER,
      paint: {
        'fill-extrusion-color': ['case', ['boolean', ['feature-state', 'selected'], false], '#0d9488', '#cbd5e1'],
        'fill-extrusion-height': height,
        'fill-extrusion-base': ['case', ['<', sourceBase, height], sourceBase, 0],
        'fill-extrusion-opacity': 0.94,
        'fill-extrusion-vertical-gradient': true,
      },
    },
  ],
};

function listingPoint(item) {
  if (!item) return null;
  const { longitude, latitude } = item;
  return Number.isFinite(longitude) && Math.abs(longitude) <= 180
    && Number.isFinite(latitude) && Math.abs(latitude) <= 90
    ? [longitude, latitude] : null;
}

// Ray crossing over the actual footprint, excluding holes and uncertain edges.
function ringPosition([x, y], ring) {
  let inside = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const [ax, ay] = ring[j];
    const [bx, by] = ring[i];
    if (ax === bx && ay === by) continue;
    const cross = (x - ax) * (by - ay) - (y - ay) * (bx - ax);
    if (Math.abs(cross) <= 1e-12 * Math.hypot(bx - ax, by - ay)
        && x >= Math.min(ax, bx) && x <= Math.max(ax, bx)
        && y >= Math.min(ay, by) && y <= Math.max(ay, by)) return 'edge';
    if ((ay > y) !== (by > y) && x < ax + (bx - ax) * (y - ay) / (by - ay)) inside = !inside;
  }
  return inside ? 'inside' : 'outside';
}

function polygonPosition(point, [outline, ...holes]) {
  if (!outline) return 'outside';
  const position = ringPosition(point, outline);
  if (position !== 'inside') return position;
  for (const hole of holes) {
    const holePosition = ringPosition(point, hole);
    if (holePosition === 'edge') return 'edge';
    if (holePosition === 'inside') return 'outside';
  }
  return 'inside';
}

function footprintCenter(polygon, point) {
  const [outline] = polygon;
  let area = 0;
  let x = 0;
  let y = 0;
  // Work relative to the listing point to keep the cross products small.
  for (let i = 0, j = outline.length - 1; i < outline.length; j = i++) {
    const ax = outline[j][0] - point[0];
    const ay = outline[j][1] - point[1];
    const bx = outline[i][0] - point[0];
    const by = outline[i][1] - point[1];
    const cross = ax * by - bx * ay;
    area += cross;
    x += (ax + bx) * cross;
    y += (ay + by) * cross;
  }
  if (!area) return point;
  const center = [point[0] + x / (3 * area), point[1] + y / (3 * area)];
  return polygonPosition(center, polygon) === 'inside' ? center : point;
}

function matchingBuilding(features, point) {
  let match = null;
  for (const feature of features) {
    const { geometry, id } = feature;
    const polygons = geometry?.type === 'Polygon' ? [geometry.coordinates]
      : geometry?.type === 'MultiPolygon' ? geometry.coordinates : [];
    for (const polygon of polygons) {
      const position = polygonPosition(point, polygon);
      if (position === 'edge') return null;
      if (position === 'outside') continue;
      if (id == null || (match && match.id !== id)) return null;
      // Buffered vector tiles can repeat the same feature ID.
      match ??= { id, polygon };
    }
  }
  return match && { id: match.id, center: footprintCenter(match.polygon, point) };
}

export default function Yerevan3DBuildingsMap({ listings = [], activeId, onSelectListing, is3D = true, language = 'hy' }) {
  const labels = {
    hy: {
      title: "Երևանի ճարտարապետական քարտեզ",
      buildings: "Երևանի 3D շենքեր",
      selected: "Ընտրված շենք",
      approximate: "Մոտավոր տեղանք · վարչական շրջան",
      heights: "Շենքերի բարձրությունները հաստատված չեն։ Բացակայող արժեքները մոտավոր են։",
      rotate: "Ctrl + Drag / աջ սեղմում՝ քարտեզը պտտելու համար"
    },
    en: {
      title: "Yerevan Architectural Map",
      buildings: "Yerevan 3D buildings",
      selected: "Selected building",
      approximate: "Approximate location · district",
      heights: "Building heights are unverified. Missing values are estimated.",
      rotate: "Ctrl + Drag / Right-click to rotate"
    },
    ru: {
      title: "Архитектурная карта Еревана",
      buildings: "3D-здания Еревана",
      selected: "Выбранное здание",
      approximate: "Приблизительное местоположение · район",
      heights: "Высоты зданий не проверены. Недостающие значения приблизительны.",
      rotate: "Ctrl + Drag / правая кнопка для вращения"
    }
  };

  const t = labels[language] || labels.hy;

  const [geoLayers, setGeoLayers] = useState({
    metro: false,
    universities: false,
    center: false
  });

  const geoLabels =
    geographicLayerLabels[language] ||
    geographicLayerLabels.hy;


  const [geoCategory, setGeoCategory] = useState('metro');
  const [geoDestination, setGeoDestination] = useState('');
  const geoMarkersRef = useRef([]);

  const searchLabels = {
    hy: {
      title: 'Գտնել քարտեզի վրա',
      select: 'Ընտրել տեղանքը'
    },
    en: {
      title: 'Find on map',
      select: 'Select a location'
    },
    ru: {
      title: 'Найти на карте',
      select: 'Выбрать место'
    }
  };

  const search = searchLabels[language] || searchLabels.hy;

  const containerRef = useRef(null);
  const mapRef = useRef(null);
  const markersRef = useRef([]);
  const previousModeRef = useRef(null);
  const target = listings.find(item => item.listing_id === activeId);
  const exactCoordinates = listingPoint(target);

  const districtCoordinates = target
    ? districtMapCenter(target.district)
    : null;

  const coordinates = exactCoordinates || districtCoordinates;

  const longitude = coordinates?.[0];
  const latitude = coordinates?.[1];

  const precision = target?.location_precision;

  const canMatchBuilding = Boolean(
    exactCoordinates &&
    (precision === 'building' || precision === 'exact')
  );

  const approximateLocation = Boolean(
    !exactCoordinates && districtCoordinates
  );

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;

    // Bundle the worker explicitly so MapLibre can decode tiles in the production build.
    maplibregl.setWorkerUrl(mapWorkerUrl);
    const map = new maplibregl.Map({
      container: containerRef.current,
      style: REAL_YEREVAN_3D_STYLE,
      center: [44.5136, 40.1815],
      zoom: 15.2,
      antialias: true,
    });

    map.addControl(new maplibregl.NavigationControl({ visualizePitch: true }), 'top-right');

    map.addControl(
      new maplibregl.FullscreenControl({
        container: containerRef.current
      }),
      'top-right'
    );

    const resizeObserver = new ResizeObserver(() => {
      map.resize();
    });

    resizeObserver.observe(containerRef.current);


    map.on('load', () => {
      map.setLight({
        anchor: 'viewport',
        color: '#ffffff',
        intensity: 0.55,
        position: [1.5, 180, 45],
      });
    });

    mapRef.current = map;
    return () => {
      resizeObserver.disconnect();
      map.remove();
      mapRef.current = null;
      previousModeRef.current = null;
    };
  }, []);

  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    const markers = createGeographicMarkers(
      map,
      geoLayers,
      language
    );

    geoMarkersRef.current = markers;

    return () => {
      markers.forEach(marker => marker.remove());
      geoMarkersRef.current = [];
    };
  }, [geoLayers, language]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !geoDestination || !geoLayers[geoCategory]) return;

    const point = getGeographicOptions(geoCategory, language)
      .find(item => item.id === geoDestination);

    if (!point) return;

    const marker = geoMarkersRef.current.find(item =>
      item.getLngLat().lng === point.longitude &&
      item.getLngLat().lat === point.latitude
    );

    function showDestination() {
      const popup = marker?.getPopup();
      if (popup && !popup.isOpen()) marker.togglePopup();
    }

    map.stop();

    map.once('moveend', showDestination);

    map.flyTo({
      center: [point.longitude, point.latitude],
      zoom: 17.5,
      pitch: is3D ? 50 : 0,
      bearing: 0,
      duration: 1500
    });

    return () => map.off('moveend', showDestination);
  }, [geoDestination, geoCategory, geoLayers, language, is3D]);


  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    markersRef.current.forEach((m) => m.remove());
    markersRef.current = [];

    listings.forEach((item) => {
      const point = listingPoint(item);
      if (!point) return;
      const el = document.createElement('button');
      el.type = 'button';
      el.className = `rw-arch-pin ${item.listing_id === activeId ? 'active' : ''}`;
      const badge = document.createElement('span');
      badge.className = 'rw-arch-badge';
      const rooms = document.createElement('i');
      rooms.textContent = `${item.rooms}ս`;
      const price = document.createElement('strong');
      price.textContent = `${Math.round(item.monthly_rent_amd / 1000)}k ֏`;
      badge.append(rooms, price);
      el.append(badge);
      for (const className of ['rw-arch-line', 'rw-arch-anchor']) {
        const segment = document.createElement('span');
        segment.className = className;
        el.append(segment);
      }
      el.onclick = (e) => {
        e.stopPropagation();
        if (onSelectListing) onSelectListing(item);
      };

      const marker = new maplibregl.Marker({ element: el, anchor: 'bottom' })
        .setLngLat(point)
        .addTo(map);
      markersRef.current.push(marker);
    });
  }, [listings, activeId, onSelectListing]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    const modeChanged = previousModeRef.current !== is3D;
    previousModeRef.current = is3D;
    const orientation = {
      pitch: is3D ? 60 : 0,
      ...(modeChanged && { bearing: is3D ? -25 : 0 }),
    };
    if (activeId == null || longitude == null || latitude == null) {
      if (modeChanged) map.easeTo({ ...orientation, duration: 650 });
      return;
    }

    const point = [longitude, latitude];
    let selectedFeature;
    let allowRecentering = true;

    function keepManualCamera() {
      allowRecentering = false;
    }

    function selectFootprint() {
      if (!map.getSource(BUILDING_SOURCE) || !map.isSourceLoaded(BUILDING_SOURCE)) return;
      map.off('idle', selectFootprint);
      map.off('movestart', keepManualCamera);
      map.off('dragstart', keepManualCamera);
      const match = matchingBuilding(map.querySourceFeatures(BUILDING_SOURCE, {
        sourceLayer: BUILDING_LAYER, filter: BUILDING_FILTER,
      }), point);
      if (!match) return;
      selectedFeature = { source: BUILDING_SOURCE, sourceLayer: BUILDING_LAYER, id: match.id };
      map.setFeatureState(selectedFeature, { selected: true });
      if (allowRecentering && is3D && match.center !== point) {
        map.easeTo({ center: match.center, duration: 350 });
      }
    }

    map.flyTo({
      center: point,
      zoom: approximateLocation
        ? (is3D ? 15.5 : 14.5)
        : (is3D ? 18.25 : 15.6),
      ...orientation,
      duration: 1400
    });
    if (!canMatchBuilding) return;
    // Wait for the destination tiles before deciding whether the point is unique.
    map.on('idle', selectFootprint);
    map.on('movestart', keepManualCamera);
    map.on('dragstart', keepManualCamera);
    return () => {
      map.off('idle', selectFootprint);
      map.off('movestart', keepManualCamera);
      map.off('dragstart', keepManualCamera);
      if (selectedFeature && mapRef.current === map && map.getSource(BUILDING_SOURCE)) {
        map.removeFeatureState(selectedFeature, 'selected');
      }
    };
  }, [activeId, latitude, longitude, is3D, canMatchBuilding, approximateLocation]);

  return (
    <div className="rw-3d-map-wrapper rw-3d-light-arch">
      <div ref={containerRef} className="rw-3d-map-canvas" />

      <div className="rw-geo-controls">
        <strong>{geoLabels.title}</strong>

        <div className="rw-geo-search">
          <strong>{search.title}</strong>

          <select
            aria-label={search.title}
            value={geoCategory}
            onChange={event => {
              setGeoCategory(event.target.value);
              setGeoDestination('');
            }}
          >
            <option value="metro">
              🚇 {geoLabels.metro}
            </option>

            <option value="universities">
              🎓 {geoLabels.universities}
            </option>

            <option value="center">
              📍 {geoLabels.center}
            </option>
          </select>

          <select
            aria-label={search.select}
            value={geoDestination}
            onChange={event => {
              const id = event.target.value;
              setGeoDestination(id);

              if (id) {
                setGeoLayers(previous => ({
                  ...previous,
                  [geoCategory]: true
                }));
              }
            }}
          >
            <option value="">{search.select}</option>

            {getGeographicOptions(geoCategory, language)
              .map(point => (
                <option key={point.id} value={point.id}>
                  {point.name}
                </option>
              ))}
          </select>
        </div>

        <MapRouteControls
          key={`${activeId}-${longitude}-${latitude}-${is3D}-${geoDestination}`}
          mapRef={mapRef}
          longitude={longitude}
          latitude={latitude}
          approximate={!canMatchBuilding}
          is3D={is3D}
          language={language}
        />




        {[
          ['metro', '🚇'],
          ['universities', '🎓'],
          ['center', '📍']
        ].map(([key, icon]) => (
          <button
            key={key}
            type="button"
            className={`rw-geo-toggle ${
              geoLayers[key] ? 'active' : ''
            }`}
            aria-pressed={geoLayers[key]}
            onClick={() => setGeoLayers(previous => ({
              ...previous,
              [key]: !previous[key]
            }))}
          >
            <span aria-hidden="true">{icon}</span>
            {geoLabels[key]}
          </button>
        ))}
      </div>


      {target && approximateLocation && (
        <div className="rw-selected-district">
          <span>📍</span>
          <div>
            <strong>{target.district}</strong>
            <small>{t.approximate}</small>
          </div>
        </div>
      )}

      <div className="rw-arch-legend">
        <strong>{t.title}</strong>
        <span><i style={{ background: '#cbd5e1', border: '1px solid #94a3b8' }} /> {t.buildings}</span>
        <span><i style={{ background: '#0d9488' }} /> {t.selected}</span>
        <small>{t.heights}</small>
        <small>{t.rotate}</small>
      </div>
    </div>
  );
}
