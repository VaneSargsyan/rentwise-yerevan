import assert from 'node:assert/strict';
import test from 'node:test';
import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { loadComponent } from './loadComponent.mjs';

const { PublicListingsStatus } = await loadComponent(new URL('../src/components/PublicListingsAvailability.jsx', import.meta.url));

test('publication block renders a translated status without imagery, listing links, or mock cards', () => {
  const states = new Set();
  for (const language of ['hy', 'en', 'ru']) {
    const html = renderToStaticMarkup(React.createElement(PublicListingsStatus, {language, state:'unavailable'}));
    assert.match(html, /role="status"/);
    assert.match(html, /<p role="status">[^<]+<\/p>/);
    assert.doesNotMatch(html, /<img|<a\s|synthetic|https?:\/\//);
    states.add(html);
  }
  assert.equal(states.size, 3);
});
