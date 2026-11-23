import React, { useEffect, useRef } from 'react';
import * as maplibregl from 'maplibre-gl';
import 'maplibre-gl/dist/maplibre-gl.css';

const REAL_YEREVAN_3D_STYLE = {
  version: 8,
  sources: {
    'osm-base': {
      type: 'raster',
      tiles: ['https://tile.openstreetmap.org/{z}/{x}/{y}.png'],
      tileSize: 256,
      attribution: '&copy; OpenStreetMap contributors',
    },
    'yerevan-buildings': {
      type: 'vector',
      tiles: ['https://tiles.openfreemap.org/planet/20241106_001001_pt/{z}/{x}/{y}.pbf'],
      minzoom: 12,
      maxzoom: 15,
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
      source: 'yerevan-buildings',
      'source-layer': 'building',
      minzoom: 12.5,
      paint: {
        'fill-extrusion-color': [
          'interpolate',
          ['linear'],
          ['coalesce', ['get', 'render_height'], 14],
          0, '#e2e8f0',
          15, '#cbd5e1',
          30, '#5eead4',
          55, '#0d9488',
        ],
        'fill-extrusion-height': ['*', ['coalesce', ['get', 'render_height'], 15], 1.45],
        'fill-extrusion-base': ['coalesce', ['get', 'render_min_height'], 0],
        'fill-extrusion-opacity': 0.94,
        'fill-extrusion-vertical-gradient': true,
      },
    },
  ],
};

export default function Yerevan3DBuildingsMap({ listings = [], activeId, onSelectListing, is3D = true }) {
  const containerRef = useRef(null);
  const mapRef = useRef(null);
  const markersRef = useRef([]);

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;

    const map = new maplibregl.Map({
      container: containerRef.current,
      style: REAL_YEREVAN_3D_STYLE,
      center: [44.5136, 40.1815],
      zoom: 15.2,
      pitch: is3D ? 62 : 0,
      bearing: is3D ? -25 : 0,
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
      const el = document.createElement('button');
      el.type = 'button';
      el.className = `rw-arch-pin ${item.listing_id === activeId ? 'active' : ''}`;
      el.innerHTML = `
        <span class="rw-arch-badge">
          <i>${item.rooms}ս</i>
          <strong>${Math.round(item.monthly_rent_amd / 1000)}k ֏</strong>
        </span>
        <span class="rw-arch-line"></span>
        <span class="rw-arch-anchor"></span>
      `;
      el.onclick = (e) => {
        e.stopPropagation();
        if (onSelectListing) onSelectListing(item);
      };

      const marker = new maplibregl.Marker({ element: el, anchor: 'bottom' })
        .setLngLat([item.longitude || 44.5135, item.latitude || 40.1815])
        .addTo(map);
      markersRef.current.push(marker);
    });
  }, [listings, activeId, onSelectListing]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !activeId) return;
    const target = listings.find((x) => x.listing_id === activeId);
    if (target && target.longitude && target.latitude) {
      map.flyTo({
        center: [target.longitude, target.latitude],
        zoom: 15.6,
        pitch: is3D ? 62 : 0,
        duration: 850,
      });
    }
  }, [activeId, listings, is3D]);

  return (
    <div className="rw-3d-map-wrapper rw-3d-light-arch">
      <div ref={containerRef} className="rw-3d-map-canvas" />
      <div className="rw-arch-legend">
        <strong>Yerevan 3D Architectural View</strong>
        <span><i style={{ background: '#cbd5e1', border: '1px solid #94a3b8' }} /> Երևանի 3D շենքեր</span>
        <span><i style={{ background: '#0d9488' }} /> Բարձրահարկ կառույցներ</span>
        <small>Ctrl + Drag / Right-click՝ 360° պտտելու համար</small>
      </div>
    </div>
  );
}
