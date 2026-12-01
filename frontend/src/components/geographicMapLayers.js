import * as maplibregl from 'maplibre-gl';
import references from '../../../data/reference/yerevan_geography_v1.json';
import { geographyLabel } from './geographyLabels';

export const geographicLayerLabels = {
  hy: {
    title: 'Քարտեզի շերտեր',
    metro: 'Մետրո',
    universities: 'Համալսարաններ',
    center: 'Քաղաքի կենտրոն',
    note: 'Հղման կետեր · կոորդինատները անկախ չեն ստուգվել'
  },
  en: {
    title: 'Map layers',
    metro: 'Metro',
    universities: 'Universities',
    center: 'City center',
    note: 'Reference points · coordinates independently unverified'
  },
  ru: {
    title: 'Слои карты',
    metro: 'Метро',
    universities: 'Университеты',
    center: 'Центр города',
    note: 'Справочные точки · координаты независимо не проверены'
  }
};

function uniqueNames(items) {
  const seen = new Set();

  return items.filter(item => {
    const key = item.name.trim().toLowerCase();

    if (seen.has(key)) return false;

    seen.add(key);
    return true;
  });
}

const groups = {
  metro: references.metro,
  universities: uniqueNames(references.universities),
  center: [references.city_center]
};

const icons = {
  metro: '🚇',
  universities: '🎓',
  center: '📍'
};

export function createGeographicMarkers(
  map,
  enabled,
  language = 'hy'
) {
  const markers = [];
  const labels =
    geographicLayerLabels[language] ||
    geographicLayerLabels.hy;

  Object.entries(groups).forEach(([type, points]) => {
    if (!enabled[type]) return;

    points.forEach(point => {
      if (
        !Number.isFinite(point.latitude) ||
        !Number.isFinite(point.longitude)
      ) return;

      const name = geographyLabel(point.name, language);

      const element = document.createElement('button');

      element.type = 'button';
      element.className = `rw-geo-pin rw-geo-${type}`;
      element.textContent = icons[type];
      element.title = name;
      element.setAttribute('aria-label', name);

      const content = document.createElement('div');
      content.className = 'rw-geo-popup';

      const category = document.createElement('small');
      category.textContent = labels[type];

      const heading = document.createElement('strong');
      heading.textContent = name;

      const note = document.createElement('small');
      note.textContent = labels.note;

      content.append(category, heading, note);

      const popup = new maplibregl.Popup({
        offset: 22,
        closeButton: true,
        maxWidth: '280px'
      }).setDOMContent(content);

      const marker = new maplibregl.Marker({
        element,
        anchor: 'center'
      })
        .setLngLat([point.longitude, point.latitude])
        .setPopup(popup)
        .addTo(map);

      markers.push(marker);
    });
  });

  return markers;
}

export function getGeographicOptions(type, language = 'hy') {
  return (groups[type] || [])
    .map(point => ({
      id: point.id,
      name: geographyLabel(point.name, language),
      longitude: point.longitude,
      latitude: point.latitude
    }))
    .sort((a, b) => a.name.localeCompare(b.name));
}

export function geographicDistance(origin, destination) {
  const rad = value => value * Math.PI / 180;

  const lat1 = rad(origin[1]);
  const lat2 = rad(destination[1]);

  const dLat = lat2 - lat1;
  const dLon = rad(destination[0] - origin[0]);

  const a =
    Math.sin(dLat / 2) ** 2 +
    Math.cos(lat1) *
    Math.cos(lat2) *
    Math.sin(dLon / 2) ** 2;

  return 6371 * 2 *
    Math.asin(Math.sqrt(Math.min(1, Math.max(0, a))));
}

export function findNearestGeographic(
  origin,
  category,
  language = 'hy'
) {
  if (!origin || !origin.every(Number.isFinite)) {
    return null;
  }

  return getGeographicOptions(category, language)
    .filter(point =>
      Number.isFinite(point.longitude) &&
      Number.isFinite(point.latitude)
    )
    .map(point => ({
      ...point,
      category,
      distanceKm: geographicDistance(origin, [
        point.longitude,
        point.latitude
      ])
    }))
    .sort((a, b) =>
      a.distanceKm - b.distanceKm ||
      a.id.localeCompare(b.id)
    )[0] || null;
}
