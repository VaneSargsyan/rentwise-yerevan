import { districts } from '../research/translations.js';

export const WSE_STATISTICS_PATH = '/api/research/wse/pilot-statistics';
const districtNames = new Set(districts.map(([name]) => name));
const count = value => Number.isSafeInteger(value) && value >= 0;
const metric = value => value === null || (Number.isFinite(value) && value >= 0);

function metrics(value) {
  const { mean, median, sample_stddev } = value;
  if (![mean, median, sample_stddev].every(metric)) throw new Error('invalid_wse_statistics');
  return { mean, median, sample_stddev };
}

export function adaptWseStatistics(data) {
  if (data?.source !== 'WSE.AM' || data.sample_date !== '2026-11-23') throw new Error('invalid_wse_statistics');
  if (data.status === 'unavailable') return { status: 'unavailable' };
  if (data.status !== 'available' || data.currency !== 'AMD' || data.minimum_index_count !== 3
      || !count(data.included_count) || data.included_count < 3 || !count(data.excluded_usd)
      || !Array.isArray(data.districts) || data.districts.length !== districtNames.size) {
    throw new Error('invalid_wse_statistics');
  }
  const seen = new Set();
  const rows = data.districts.map(row => {
    if (!districtNames.has(row.district) || seen.has(row.district) || !count(row.count) || !metric(row.index)) {
      throw new Error('invalid_wse_statistics');
    }
    seen.add(row.district);
    const monthly = metrics(row.monthly_rent_amd);
    const perSqm = metrics(row.monthly_rent_per_sqm_amd);
    if ((row.count < 3 && [row.index, monthly.mean, monthly.median, perSqm.mean, perSqm.median].some(v => v !== null))
        || (row.count < 2 && [monthly.sample_stddev, perSqm.sample_stddev].some(v => v !== null))) {
      throw new Error('invalid_wse_statistics');
    }
    return { district: row.district, count: row.count, monthly, perSqm, index: row.index };
  });
  if (rows.reduce((total, row) => total + row.count, 0) !== data.included_count) throw new Error('invalid_wse_statistics');
  return { status: 'available', total: data.included_count, rows };
}

export async function loadWseStatistics(signal) {
  const response = await fetch(WSE_STATISTICS_PATH, {
    signal, credentials: 'omit', mode: 'same-origin', redirect: 'error', cache: 'no-store',
  });
  if (!response.ok) throw new Error('wse_statistics_unavailable');
  return adaptWseStatistics(await response.json());
}
