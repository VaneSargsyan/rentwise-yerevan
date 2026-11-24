import React, { useEffect, useRef } from 'react';
import * as maplibregl from 'maplibre-gl';
import mapWorkerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url';
import 'maplibre-gl/dist/maplibre-gl.css';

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

function matchingBuilding(features, point) {
  const matches = new Set();
  for (const feature of features) {
    const { geometry, id } = feature;
    const polygons = geometry?.type === 'Polygon' ? [geometry.coordinates]
      : geometry?.type === 'MultiPolygon' ? geometry.coordinates : [];
    for (const [outline, ...holes] of polygons) {
      if (!outline) continue;
      const position = ringPosition(point, outline);
      if (position === 'edge') return null;
      if (position === 'outside') continue;
      const holePositions = holes.map(ring => ringPosition(point, ring));
      if (holePositions.includes('edge')) return null;
      if (!holePositions.includes('inside')) {
        if (id == null) return null;
        matches.add(id);
      }
    }
  }
  return matches.size === 1 ? matches.values().next().value : null;
}

export default function Yerevan3DBuildingsMap({ listings = [], activeId, onSelectListing, is3D = true }) {
  const containerRef = useRef(null);
  const mapRef = useRef(null);
  const markersRef = useRef([]);
  const selectedBuildingRef = useRef(null);
  const target = listings.find(item => item.listing_id === activeId);
  const coordinates = listingPoint(target);
  const longitude = coordinates?.[0];
  const latitude = coordinates?.[1];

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
      map.remove();
      mapRef.current = null;
    };
  }, []);

  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    map.easeTo({
      pitch: is3D ? 62 : 0,
      bearing: is3D ? -25 : 0,
      duration: 650,
    });
  }, [is3D]);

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
    if (!map || activeId == null || longitude == null || latitude == null) return undefined;
    const point = [longitude, latitude];
    function clearSelection() {
      const previous = selectedBuildingRef.current;
      if (previous !== null && map.getSource(BUILDING_SOURCE)) {
        map.removeFeatureState({ source: BUILDING_SOURCE, sourceLayer: BUILDING_LAYER, id: previous }, 'selected');
      }
      selectedBuildingRef.current = null;
    }

    function refresh() {
      if (!map.getSource(BUILDING_SOURCE) || !map.isSourceLoaded(BUILDING_SOURCE)) return;
      const next = matchingBuilding(map.querySourceFeatures(BUILDING_SOURCE, {
        sourceLayer: BUILDING_LAYER, filter: BUILDING_FILTER,
      }), point);
      if (next === selectedBuildingRef.current) return;
      clearSelection();
      selectedBuildingRef.current = next;
      if (next !== null) map.setFeatureState({ source: BUILDING_SOURCE, sourceLayer: BUILDING_LAYER, id: next }, { selected: true });
    }

    function refreshBuildings(event) {
      if (event.sourceId === BUILDING_SOURCE) refresh();
    }

    map.on('idle', refresh);
    map.on('sourcedata', refreshBuildings);
    map.flyTo({ center: point, zoom: is3D ? 17.3 : 15.6, pitch: is3D ? 62 : 0, duration: 1050 });
    refresh();
    return () => {
      map.off('idle', refresh);
      map.off('sourcedata', refreshBuildings);
      clearSelection();
    };
  }, [activeId, latitude, longitude, is3D]);

  return (
    <div className="rw-3d-map-wrapper rw-3d-light-arch">
      <div ref={containerRef} className="rw-3d-map-canvas" />
      <div className="rw-arch-legend">
        <strong>Yerevan 3D Architectural View</strong>
        <span><i style={{ background: '#cbd5e1', border: '1px solid #94a3b8' }} /> Երևանի 3D շենքեր</span>
        <span><i style={{ background: '#0d9488' }} /> Ընտրված շենք</span>
        <small>Source heights are unverified. Missing heights use 3 m per floor or a 10 m estimate.</small>
        <small>Ctrl + Drag / Right-click՝ 360° պտտելու համար</small>
      </div>
    </div>
  );
}
