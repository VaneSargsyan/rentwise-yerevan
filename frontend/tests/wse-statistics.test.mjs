import assert from 'node:assert/strict';
import test from 'node:test';
import { adaptWseStatistics, WSE_STATISTICS_PATH } from '../src/api/wseStatisticsClient.js';
import { districts } from '../src/research/translations.js';

const unavailable = {status:'unavailable', source:'WSE.AM', sample_date:'2026-11-23'};
const empty = {mean:null, median:null, sample_stddev:null};
const available = () => ({
  ...unavailable, status:'available', currency:'AMD', included_count:3, excluded_usd:1, minimum_index_count:3,
  districts:districts.map(([name], i) => ({
    district:name, count:i===0 ? 3 : 0, index:i===0 ? 100 : null,
    monthly_rent_amd:empty, monthly_rent_per_sqm_amd:empty, source_url:'https://invalid/private-street',
  })),
});

test('unavailable real pilot response contains no fallback and synthetic results are rejected', () => {
  assert.deepEqual(adaptWseStatistics(unavailable), {status:'unavailable'});
  assert.throws(() => adaptWseStatistics({...unavailable, source:'synthetic'}));
  assert.equal(WSE_STATISTICS_PATH, '/api/research/wse/pilot-statistics');
});

test('real pilot adapter drops unexpected private fields and refuses small-sample disclosures', () => {
  assert.equal(JSON.stringify(adaptWseStatistics(available())).includes('private-street'), false);
  const bad = available();
  bad.districts[1].monthly_rent_amd = {...empty, median:120000};
  assert.throws(() => adaptWseStatistics(bad));
});
