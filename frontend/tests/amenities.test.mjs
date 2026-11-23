import assert from 'node:assert/strict';
import test from 'node:test';
import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { loadComponent } from './loadComponent.mjs';
import { amenityCategories, loadAmenities, postMap } from '../src/api/amenityClient.js';
import { legacyTransport } from '../legacyProxy.js';
import { createLegacyClient } from '../src/api/legacyClient.js';

import { amenityLabels, getTabTarget } from '../src/map/amenityPresentation.js';

const { default: Tabs } = await loadComponent(
  new URL('../src/components/AmenityTabs.jsx', import.meta.url)
);

const coordinates = { latitude: 40.18, longitude: 44.51 };
const result = (category, extra = {}) => ({
  category, status: 'unavailable', reason: 'no_verified_coverage', source: null,
  data_kind: null, items: null, radius_km: 2, distance_type: 'straight_line', ...extra,
});
const unavailable = () => Object.fromEntries(amenityCategories.map(category => [category, result(category)]));

test('development proxy and client route all amenity posts including the batch', async () => {
  const { proxy } = legacyTransport('http://127.0.0.1:8002');
  const pattern = new RegExp(Object.keys(proxy)[0]);
  const calls = [];
  const client = createLegacyClient({ enabled: true, fetchImpl: async path => { calls.push(path); } });
  for (const category of [...amenityCategories, 'nearby']) {
    const path = '/api/amenities/' + category;
    assert.ok(pattern.test(path));
    await client(path);
  }
  assert.equal(calls.length, 5);
  assert.equal(Object.values(proxy)[0].target, 'http://127.0.0.1:8002');
});

test('one browser request carries the location and receives all four statuses', async () => {
  const calls = [];
  const results = unavailable();
  assert.deepEqual(await loadAmenities(coordinates, undefined, async (url, request) => {
    calls.push([url, request.method, JSON.parse(request.body)]);
    return { ok: true, json: async () => results };
  }), results);
  assert.deepEqual(calls, [['/api/amenities/nearby', 'POST', coordinates]]);
});

test('HTTP failures and misleading empty responses fail closed', async () => {
  await assert.rejects(loadAmenities(coordinates, undefined, async () => ({ ok: false })), /map_request_failed/);
  await assert.rejects(loadAmenities(coordinates, undefined, async () => ({
    ok: true, json: async () => ({ ...unavailable(), schools: result('schools', { items: [] }) }),
  })), /invalid_amenity_response/);
});

test('map request can be cancelled and times out if the network stalls', async () => {
  const fetchMap = (_url, { signal }) => new Promise((_, reject) => {
    signal.addEventListener('abort', () => reject(new DOMException('Cancelled', 'AbortError')), { once: true });
  });
  await assert.rejects(postMap('/api/location/analyze', coordinates, undefined, fetchMap, 8), { name: 'AbortError' });
  const controller = new AbortController();
  const pending = postMap('/api/location/analyze', coordinates, controller.signal, fetchMap, 1000);
  controller.abort();
  await assert.rejects(pending, { name: 'AbortError' });
});

function render(language, results, pending = false) {
  return renderToStaticMarkup(React.createElement(Tabs, { language, results, pending, hiddenCategories: [] }));
}

for (const language of ['hy', 'en', 'ru']) {
  test('localizes loading, unavailable, verified empty, error, timeout and success in ' + language, () => {
    const labels = amenityLabels[language];
    const results = unavailable();
    assert.ok(render(language, null, true).includes(labels.loading));
    const text = render(language, results);
    assert.ok(text.includes(labels.unavailable));
    assert.ok(text.includes(labels.schools));
    assert.ok(!text.includes('(0)'));
    assert.ok(!text.includes('type="checkbox"'));
    assert.ok(render(language, null).includes(labels.error));
    assert.ok(render(language, { schools: result('schools', { status: 'error', reason: 'provider_timeout' }) }).includes(labels.timeout));
    const verified = { reason: null, data_kind: 'verified', source: 'Fixture provider' };
    assert.ok(render(language, { schools: result('schools', { status: 'empty', items: [], ...verified }) }).includes(labels.empty));
    const html = render(language, { schools: result('schools', { status: 'success', ...verified,
      items: [{ id: 'fixture', name: 'Test item', names: {}, distance_km: 0.25 }],
    }) });
    assert.ok(html.includes(labels.source));
    assert.ok(html.includes('Test item'));
    assert.ok(html.includes('type="checkbox"'));
  });
}

test('amenities expose labelled tabs, linked panels and one tab stop', () => {
  const markup = render('en', unavailable());
  const tabs = [...markup.matchAll(/<button[^>]+role="tab"[^>]*>/g)].map(match => match[0]);
  assert.equal(tabs.length, 4);
  assert.equal(tabs.filter(tab => tab.includes('tabindex="0"')).length, 1);
  for (const tab of tabs) {
    const id = / id="([^"]+)"/.exec(tab)[1];
    const target = /aria-controls="([^"]+)"/.exec(tab)[1];
    assert.ok(markup.includes(`role="tabpanel" id="${target}" aria-labelledby="${id}"`));
  }
  assert.equal(getTabTarget('schools', 'ArrowLeft'), 'universities');
  assert.equal(getTabTarget('universities', 'ArrowRight'), 'schools');
  assert.equal(getTabTarget('schools', 'ArrowDown'), 'kindergartens');
  assert.equal(getTabTarget('pharmacies', 'ArrowUp'), 'kindergartens');
  assert.equal(getTabTarget('pharmacies', 'Home'), 'schools');
  assert.equal(getTabTarget('schools', 'End'), 'universities');
  assert.equal(getTabTarget('schools', 'Tab'), null);
});
