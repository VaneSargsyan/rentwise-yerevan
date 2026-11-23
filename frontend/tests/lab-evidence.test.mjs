import test from 'node:test';
import assert from 'node:assert/strict';
import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { loadComponent } from './loadComponent.mjs';

import { validLabEvidence } from '../src/api/labEvidenceAdapter.js';

const { LabNavigation } = await loadComponent(new URL('../src/components/LabEvidence.jsx', import.meta.url));

test('Lab links to all existing research modules and the three evidence sections in each locale', () => {
  for (const language of ['hy', 'en', 'ru']) {
    const html = renderToStaticMarkup(React.createElement(LabNavigation, {language}));
    for (const id of ['lab-parsing', 'sr-stat-title', 'sr-risk-title', 'sr-ontology-title', 'lab-schedule',
      'wf-title', 'iv-title', 'rq-title', 'lab-pipeline', 'sr-estimate-title', 'sr-cv-title']) assert.ok(html.includes('#'+id), id);
  }
});

test('Lab rejects live data and does not invent scheduler metadata', () => {
  assert.equal(validLabEvidence('parsing', {input_kind:'real_data', examples:[]}), false);
  assert.equal(validLabEvidence('pipeline', {training_kind:'synthetic_only'}), false);
  assert.equal(validLabEvidence('schedule', {input_kind:'synthetic_only', journal_status:'available',
    scheduler_status:'example_only', next_run:null, last_success:null}), true);
  assert.equal(validLabEvidence('schedule', {input_kind:'synthetic_only', journal_status:'available',
    scheduler_status:'example_only', next_run:'tomorrow', last_success:null}), false);
});
