import './RealListingPolish.css';
import { valueTierLabel } from './valueTierLabels';

import React, { useEffect, useState } from 'react';
import Yerevan3DBuildingsMap from './Yerevan3DBuildingsMap.jsx';

const copyByLang = {
  hy: {
    loading: 'Բեռնվում են WSE.AM-ի իրական բնակարանները և շուկայական վերլուծությունը…',
    error: 'Այս պահին հնարավոր չեղավ բեռնել հայտարարությունները։',
    badge: 'ԻՐԱԿԱՆ ՏՎՅԱԼՆԵՐ · WSE.AM',
    subtitle: 'Իրական հայտարարությունների ուսումնական հավաքածու։ Ընթացիկ հասանելիությունը հաստատված չէ։',
    allDistricts: 'Բոլոր շրջանները',
    allRooms: 'Սենյակներ',
    roomSuffix: 'սենյակ',
    maxBudgetPlaceholder: 'Մաքս. բյուջե (֏)',
    foundText: 'Գտնված է',
    foundUnit: 'իրական բնակարան',
    sortBy: 'Դասավորել՝',
    sortNewest: 'Ըստ հերթականության',
    sortPriceAsc: 'Գնի աճման',
    sortPriceDesc: 'Գնի նվազման',
    sortBestValue: 'Լավագույն արդար գին',
    mapView: 'Քարտեզի տեսք',
    gridView: 'Ցանցի տեսք',
    sqm: 'մ²',
    floor: 'հարկ',
    fairPrice: 'ML գնահատում՝',
    stdDev: 'StdDev՝',
    metro: 'Մետրո', uni: 'Բուհ', school: 'Դպրոց', kg: 'Մանկապարտեզ',
    km: 'կմ',
    flags: {
      fair_market: 'Արդար գին',
      predatory_high: 'Շուկայականից բարձր',
      anomalous_low: 'Ցածր գին / Ստուգել',
    },
    cta: 'Դիտել WSE.AM-ում ↗',
    dashTitle: 'Երևանի վարձակալության շուկայի ամփոփագիր (WSE.AM Real Data)',
    kpiTotal: 'Իրական բնակարաններ',
    kpiAvgRent: 'Միջին ամսական վարձ',
    kpiAvgSqm: 'Միջին 1 մ² գին',
    kpiFairShare: 'Առանց հայտնաբերված գնային շեղման',
    chartDistrictRent: 'Միջին ամսական վարձավճարն ըստ վարչական շրջանների (֏)',
    chartDistrictSqm: 'Մեկ մ²-ի արժեքն ըստ շրջանների (֏/մ²)',
    chartFairDiff: 'Շուկայական շեղումը ML արդար գնից (%)',
    calcTitle: 'Արդար գնի և ստանդարտ շեղման գնահատիչ ըստ կոորդինատների',
    calcDesc: 'Հաշվեք ցանկացած կոորդինատի արդար վարձավճարը և շրջանի ստանդարտ շեղումը (Pandas + Scikit-Learn + RDFLib REST API)։',
    lat: 'Լայնություն (Lat)',
    lon: 'Երկայնություն (Lon)',
    area: 'Մակերես (մ²)',
    roomsInput: 'Սենյակ',
    floorInput: 'Հարկ',
    totalFloorsInput: 'Հարկայնություն',
    calcBtn: 'Գնահատել վարձավճարը',
    calculating: 'Հաշվարկվում է…',
    estRent: 'Գնահատված վարձ՝',
    confRange: 'Միջակայք (±0.5 StdDev)՝',
    resolvedDistrict: 'Վարչական շրջան՝',
    centerDist: 'Կենտրոնից՝',
  },
  en: {
    loading: 'Loading real WSE.AM apartments and market analytics…',
    error: 'Unable to load listings right now.',
    badge: 'REAL DATA · WSE.AM',
    subtitle: 'Educational dataset of real listings. Current availability is unverified.',
    allDistricts: 'All Districts',
    allRooms: 'Rooms',
    roomSuffix: 'rooms',
    maxBudgetPlaceholder: 'Max Budget (AMD)',
    foundText: 'Found',
    foundUnit: 'real apartments',
    sortBy: 'Sort by:',
    sortNewest: 'Default order',
    sortPriceAsc: 'Price: Low to High',
    sortPriceDesc: 'Price: High to Low',
    sortBestValue: 'Best Fair Value',
    mapView: 'Map view',
    gridView: 'Grid view',
    sqm: 'm²',
    floor: 'floor',
    fairPrice: 'ML Estimate:',
    stdDev: 'StdDev:',
    metro: 'Metro', uni: 'University', school: 'School', kg: 'Kindergarten',
    km: 'km',
    flags: {
      fair_market: 'Fair Market',
      predatory_high: 'Above Market',
      anomalous_low: 'Low / Review',
    },
    cta: 'Open on WSE.AM ↗',
    dashTitle: 'Yerevan Rental Market Summary (WSE.AM Real Data)',
    kpiTotal: 'Indexed Apartments',
    kpiAvgRent: 'Average Monthly Rent',
    kpiAvgSqm: 'Average Price / m²',
    kpiFairShare: 'Normal Price Share',
    chartDistrictRent: 'Average Monthly Rent by District (AMD)',
    chartDistrictSqm: 'Price per m² by District (AMD/m²)',
    chartFairDiff: 'Market Deviation vs ML Fair Price (%)',
    calcTitle: 'Coordinate Fair-Price & StdDev Estimator (REST API)',
    calcDesc: 'Compute Scikit-Learn fair rent and Pandas district standard deviation for any Yerevan coordinates.',
    lat: 'Latitude',
    lon: 'Longitude',
    area: 'Area (m²)',
    roomsInput: 'Rooms',
    floorInput: 'Floor',
    totalFloorsInput: 'Total Floors',
    calcBtn: 'Estimate Monthly Rent',
    calculating: 'Computing…',
    estRent: 'Estimated Rent:',
    confRange: 'Range (±0.5 StdDev):',
    resolvedDistrict: 'District:',
    centerDist: 'City Center:',
  },
  ru: {
    loading: 'Загрузка реальных квартир WSE.AM и аналитики рынка…',
    error: 'Не удалось загрузить объявления.',
    badge: 'РЕАЛЬНЫЕ ДАННЫЕ · WSE.AM',
    subtitle: 'Учебная выборка реальных объявлений. Текущая доступность не подтверждена.',
    allDistricts: 'Все районы',
    allRooms: 'Комнаты',
    roomSuffix: 'комн.',
    maxBudgetPlaceholder: 'Макс. бюджет (AMD)',
    foundText: 'Найдено',
    foundUnit: 'реальных квартир',
    sortBy: 'Сортировка:',
    sortNewest: 'По умолчанию',
    sortPriceAsc: 'Цена: по возрастанию',
    sortPriceDesc: 'Цена: по убыванию',
    sortBestValue: 'Лучшая справедливая цена',
    mapView: 'На карте',
    gridView: 'Сетка',
    sqm: 'м²',
    floor: 'этаж',
    fairPrice: 'Оценка ML:',
    stdDev: 'StdDev:',
    metro: 'Метро', uni: 'ВУЗ', school: 'Школа', kg: 'Детсад',
    km: 'км',
    flags: {
      fair_market: 'Справедливая цена',
      predatory_high: 'Выше рынка',
      anomalous_low: 'Низкая / Проверка',
    },
    cta: 'Открыть на WSE.AM ↗',
    dashTitle: 'Сводка рынка аренды Еревана (WSE.AM Real Data)',
    kpiTotal: 'Реальных квартир',
    kpiAvgRent: 'Средняя аренда',
    kpiAvgSqm: 'Средняя цена за м²',
    kpiFairShare: 'Доля без выявленных отклонений',
    chartDistrictRent: 'Средняя аренда по районам (AMD)',
    chartDistrictSqm: 'Цена за м² по районам (AMD/м²)',
    chartFairDiff: 'Отклонение от справедливой цены ML (%)',
    calcTitle: 'Оценка справедливой цены и StdDev по координатам',
    calcDesc: 'Расчёт справедливой аренды Scikit-Learn и стандартного отклонения Pandas для координат Еревана.',
    lat: 'Широта (Lat)',
    lon: 'Долгота (Lon)',
    area: 'Площадь (м²)',
    roomsInput: 'Комнат',
    floorInput: 'Этаж',
    totalFloorsInput: 'Этажность',
    calcBtn: 'Рассчитать цену',
    calculating: 'Расчёт…',
    estRent: 'Оценка аренды:',
    confRange: 'Диапазон (±0.5 StdDev):',
    resolvedDistrict: 'Район:',
    centerDist: 'До центра:',
  },
};


Object.assign(copyByLang.hy.flags, {
  normal_price: 'Առանց հայտնաբերված շեղման',
  needs_review: 'Վերանայման ենթակա',
  insufficient_data: 'Անբավարար տվյալներ'
});

Object.assign(copyByLang.en.flags, {
  normal_price: 'No detected deviation',
  needs_review: 'Needs review',
  insufficient_data: 'Insufficient data'
});

Object.assign(copyByLang.ru.flags, {
  normal_price: 'Без выявленных отклонений',
  needs_review: 'Требуется проверка',
  insufficient_data: 'Недостаточно данных'
});

const fmt = (n) =>
  n === null || n === undefined || !Number.isFinite(Number(n))
    ? '—'
    : Number(n).toLocaleString('en-US', {
        maximumFractionDigits: 2
      });

function createPricePin(priceAmd, active) {
  const shortPrice = `${Math.round(priceAmd / 1000)}k ֏`;
  return L.divIcon({
    className: 'rw-price-pin-wrap',
    html: `<div class="rw-price-pill ${active ? 'active' : ''}">${shortPrice}</div>`,
    iconSize: [68, 28],
    iconAnchor: [34, 14],
  });
}

function MapFlyTo({ target }) {
  const map = useMap();
  useEffect(() => {
    if (target && typeof target.latitude === 'number' && typeof target.longitude === 'number') {
      map.flyTo([target.latitude, target.longitude], 14, { duration: 0.75 });
    }
  }, [target, map]);
  return null;
}

function BuildingFloor3DInspector({ item, copy }) {
  const total = Math.max(2, Math.min(18, Number(item.total_floors) || 9));
  const current = Math.max(1, Math.min(total, Number(item.floor) || 1));
  const floors = Array.from({ length: total }, (_, i) => total - i);

  const transitScore = Math.max(45, Math.min(99, Math.round(100 - (item.nearest_metro_km || 1) * 14)));
  const walkScore = Math.max(50, Math.min(99, Math.round(100 - ((item.nearest_school_km || 0.6) + (item.nearest_kindergarten_km || 0.6)) * 12)));
  const valueScore = item.risk_flag === 'fair_market' ? 92 : item.risk_flag === 'anomalous_low' ? 84 : 64;

  return (
    <div className="rw-bldg-3d-panel">
      <div className="rw-bldg-3d-visual">
        <div className="rw-bldg-callout-label">
          <strong>{current} {copy.floor.toUpperCase()} APARTMENT</strong>
          <span>{item.area_sqm} {copy.sqm} · {item.rooms} {copy.roomSuffix}</span>
        </div>
        <div className="rw-iso-tower" role="img" aria-label={`Floor ${current} of ${total}`}>
          {floors.map((f) => (
            <div key={f} className={`rw-iso-floor ${f === current ? 'highlighted' : ''}`}>
              <span>{f}</span>
            </div>
          ))}
        </div>
      </div>

      <div className="rw-bldg-3d-stats">
        <h4>Urban &amp; Valuation Highlights</h4>
        <div className="rw-score-bar-item">
          <div><span>WALKABILITY SCORE</span><strong>{walkScore}/100</strong></div>
          <div className="rw-score-track"><i style={{ width: `${walkScore}%` }} /></div>
        </div>
        <div className="rw-score-bar-item">
          <div><span>TRANSIT / METRO SCORE</span><strong>{transitScore}/100</strong></div>
          <div className="rw-score-track"><i style={{ width: `${transitScore}%` }} /></div>
        </div>
        <div className="rw-score-bar-item">
          <div><span>FAIR-PRICE INDEX</span><strong>{valueScore}/100</strong></div>
          <div className="rw-score-track"><i style={{ width: `${valueScore}%` }} /></div>
        </div>

        <div className="rw-bldg-prox-list">
          <div><span>🚇 {copy.metro}</span><strong>{item.nearest_metro} ({item.nearest_metro_km} {copy.km})</strong></div>
          <div><span>🎓 {copy.uni}</span><strong>{item.nearest_university} ({item.nearest_university_km} {copy.km})</strong></div>
          <div><span>🏫 {copy.school}</span><strong>{item.nearest_school} ({item.nearest_school_km} {copy.km})</strong></div>
          <div><span>🧸 {copy.kg}</span><strong>{item.nearest_kindergarten} ({item.nearest_kindergarten_km} {copy.km})</strong></div>
        </div>
      </div>
    </div>
  );
}

function PropertyDetailModal({ item, copy, onClose, language = 'hy' }) {
  const photos = Array.isArray(item?.image_urls) && item.image_urls.length > 0
    ? item.image_urls
    : (item?.preview_image_url ? [item.preview_image_url] : []);
  const [photoIdx, setPhotoIdx] = useState(0);

  useEffect(() => {
    setPhotoIdx(0);
  }, [item?.listing_id]);

  useEffect(() => {
    if (!item) return;
    const onKey = (e) => {
      if (e.key === 'Escape') onClose();
      if (e.key === 'ArrowRight' && photos.length > 1) setPhotoIdx((i) => (i + 1) % photos.length);
      if (e.key === 'ArrowLeft' && photos.length > 1) setPhotoIdx((i) => (i - 1 + photos.length) % photos.length);
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [item, photos.length, onClose]);

  if (!item) return null;
  const flagText = copy.flags[item.risk_flag] || copy.flags.insufficient_data;
  const sign = item.diff_pct > 0 ? '+' : '';

  return (
    <div className="rw-modal-backdrop" onClick={onClose} role="dialog" aria-modal="true">
      <div className="rw-modal-card" onClick={(e) => e.stopPropagation()}>
        <button type="button" className="rw-modal-close" onClick={onClose} aria-label="Close">✕</button>

        <div className="rw-modal-gallery">
          {photos.length > 0 ? (
            <>
              <img src={photos[photoIdx]} alt={`${item.district} (${photoIdx + 1}/${photos.length})`} referrerPolicy="no-referrer" />
              {photos.length > 1 && (
                <>
                  <button type="button" className="rw-gal-btn rw-gal-prev rw-gal-lg" onClick={() => setPhotoIdx((i) => (i - 1 + photos.length) % photos.length)}>‹</button>
                  <button type="button" className="rw-gal-btn rw-gal-next rw-gal-lg" onClick={() => setPhotoIdx((i) => (i + 1) % photos.length)}>›</button>
                  <span className="rw-gal-count">{photoIdx + 1} / {photos.length}</span>
                </>
              )}
            </>
          ) : (
            <div className="rw-apt-noimg">{item.district}</div>
          )}

          {photos.length > 1 && (
            <div className="rw-modal-thumbs">
              {photos.map((src, i) => (
                <button
                  key={src + i}
                  type="button"
                  className={i === photoIdx ? 'active' : ''}
                  onClick={() => setPhotoIdx(i)}
                >
                  <img src={src} alt="" referrerPolicy="no-referrer" />
                </button>
              ))}
            </div>
          )}
        </div>

        <div className="rw-modal-body">
          <div className="rw-modal-top">
            <div>
              <span className={`rw-risk-pill-sm rw-risk-${item.risk_flag}`}>{flagText}</span>
              <span className="rw-modal-tier">{valueTierLabel(item.value_tier, language)}</span>
              <h2>{item.district} · {item.rooms} {copy.roomSuffix}</h2>
              <p className="rw-modal-sub">{item.area_sqm} {copy.sqm} · {item.floor}/{item.total_floors} {copy.floor} · ID: {item.listing_id}</p>
            </div>
            <div className="rw-modal-price-box">
              <strong>{fmt(item.monthly_rent_amd)} ֏</strong>
              <span>{fmt(item.amd_per_sqm)} ֏/{copy.sqm}</span>
            </div>
          </div>


<div className="rw-modal-metrics">
  <div>
    <small>{copy.fairPrice}</small>
    <strong>{fmt(item.fair_price_amd)} ֏</strong>
  </div>
  <div>
    <small>{copy.stdDev}</small>
    <strong>{fmt(item.district_stddev_amd)} ֏</strong>
  </div>
  <div>
    <small>ML Model</small>
    <strong>Random Forest · WSE.AM</strong>
  </div>
  <div>
    <small>{copy.flags[item.risk_flag]}</small>
    <strong>{sign}{item.diff_pct}%</strong>
  </div>
</div>

<div className="rw-modal-actions">
            <a className="rw-wse-link-btn rw-wse-btn-lg" href={item.source_url || "https://wse.am/"} target="_blank" rel="noopener noreferrer">
              {copy.cta}
            </a>
            <button type="button" className="rw-modal-secondary-btn" onClick={onClose}>
              {copy.gridView === 'Ցանցի տեսք' ? 'Փակել պատուհանը' : copy.gridView === 'Сетка' ? 'Закрыть' : 'Close'}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}

function CardGallery({ item, roomSuffix }) {
  const photos = Array.isArray(item.image_urls) && item.image_urls.length > 0
    ? item.image_urls
    : (item.preview_image_url ? [item.preview_image_url] : []);
  const [idx, setIdx] = useState(0);

  if (photos.length === 0) {
    return <div className="rw-apt-noimg">{item.district}</div>;
  }

  const prev = (e) => {
    e.preventDefault();
    e.stopPropagation();
    setIdx((i) => (i - 1 + photos.length) % photos.length);
  };
  const next = (e) => {
    e.preventDefault();
    e.stopPropagation();
    setIdx((i) => (i + 1) % photos.length);
  };

  return (
    <>
      <img
        src={photos[idx]}
        alt={`${item.district} · ${item.rooms} ${roomSuffix} (${idx + 1}/${photos.length})`}
        loading="lazy"
        referrerPolicy="no-referrer"
      />
      {photos.length > 1 && (
        <>
          <button type="button" className="rw-gal-btn rw-gal-prev" onClick={prev} aria-label="Previous photo">‹</button>
          <button type="button" className="rw-gal-btn rw-gal-next" onClick={next} aria-label="Next photo">›</button>
          <span className="rw-gal-count">{idx + 1} / {photos.length}</span>
        </>
      )}
    </>
  );
}

export function PublicListingsStatus({ language, state, fallback }) {
  const copy = copyByLang[language] || copyByLang.hy;
  const message = state === 'loading' ? copy.loading : fallback || copy.error;
  return <p role="status">{message}</p>;
}

export default function PublicListingsAvailability({ language = 'hy', fallback, externalCoords = null }) {
  const copy = copyByLang[language] || copyByLang.hy;
  const [state, setState] = useState('loading');
  const [listings, setListings] = useState([]);
  const [districtFilter, setDistrictFilter] = useState('ALL');
  const [roomsFilter, setRoomsFilter] = useState('ALL');
  const [maxBudget, setMaxBudget] = useState('');
  const [sortBy, setSortBy] = useState('default');
  const [viewMode, setViewMode] = useState(() => (window.location.hash === '#rw-unified-map' ? 'map' : 'grid'));

  useEffect(() => {
    const onHash = () => {
      if (window.location.hash === '#rw-unified-map') setViewMode('map');
    };
    window.addEventListener('hashchange', onHash);
    return () => window.removeEventListener('hashchange', onHash);
  }, []);
  const [mapMode3D, setMapMode3D] = useState(true);
  const [activePinId, setActivePinId] = useState(null);
  const [modalItem, setModalItem] = useState(null);

  const [coordForm, setCoordForm] = useState({
    latitude: '40.1811',
    longitude: '44.5136',
    area_sqm: '75',
    rooms: '3',
    floor: '4',
    total_floors: '12',
  });
  const [coordResult, setCoordResult] = useState(null);
  const [coordLoading, setCoordLoading] = useState(false);

  useEffect(() => {
    if (externalCoords && typeof externalCoords.latitude === 'number' && typeof externalCoords.longitude === 'number') {
      setCoordForm((prev) => ({
        ...prev,
        latitude: externalCoords.latitude.toFixed(5),
        longitude: externalCoords.longitude.toFixed(5),
      }));
    }
  }, [externalCoords]);

  useEffect(() => {
    const controller = new AbortController();
    fetch('/api/public/listings', {
      signal: controller.signal,
      credentials: 'omit',
      mode: 'same-origin',
      cache: 'no-store',
    })
      .then((res) => {
        if (!res.ok) throw new Error('Failed');
        return res.json();
      })
      .then((data) => {
        if (!controller.signal.aborted && Array.isArray(data?.listings)) {
          setListings(data.listings);
          if (data.listings.length > 0) setActivePinId(data.listings[0].listing_id);
          setState('ready');
        }
      })
      .catch(() => {
        if (!controller.signal.aborted) setState('error');
      });
    return () => controller.abort();
  }, []);

  async function handleCoordinateSubmit(e) {
    e.preventDefault();
    setCoordLoading(true);
    setCoordResult(null);
    try {
      const res = await fetch('/api/public/valuate-coordinates', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          latitude: parseFloat(coordForm.latitude),
          longitude: parseFloat(coordForm.longitude),
          area_sqm: parseFloat(coordForm.area_sqm),
          rooms: parseInt(coordForm.rooms, 10),
          floor: parseInt(coordForm.floor, 10),
          total_floors: parseInt(coordForm.total_floors, 10),
        }),
      });
      if (res.ok) {
        const data = await res.json();
        setCoordResult(data);
      } else {
        throw new Error("Estimation unavailable");
      }
    } catch {
      alert(language === "hy"
        ? "Գնահատումը հասանելի չէ։ Ստուգեք տվյալները կամ ընտրեք այլ շրջան։"
        : language === "ru"
        ? "Оценка недоступна. Проверьте данные или выберите другой район."
        : "Estimation unavailable. Check the inputs or choose another district.");
    } finally {
      setCoordLoading(false);
    }
  }

  if (state !== 'ready') {
    return <PublicListingsStatus language={language} state={state} fallback={fallback} />;
  }

  const districts = Array.from(new Set(listings.map((item) => item.district)));
  let filtered = listings.filter((item) => {
    if (districtFilter !== 'ALL' && item.district !== districtFilter) return false;
    if (roomsFilter !== 'ALL') {
      const r = Number(roomsFilter);
      if (r >= 4 ? item.rooms < 4 : item.rooms !== r) return false;
    }
    if (maxBudget && Number(maxBudget) > 0 && item.monthly_rent_amd > Number(maxBudget)) return false;
    return true;
  });

  if (sortBy === 'price_asc') {
    filtered = [...filtered].sort((a, b) => a.monthly_rent_amd - b.monthly_rent_amd);
  } else if (sortBy === 'price_desc') {
    filtered = [...filtered].sort((a, b) => b.monthly_rent_amd - a.monthly_rent_amd);
  } else if (sortBy === 'best_value') {
    filtered = [...filtered].sort((a, b) => a.diff_pct - b.diff_pct);
  }

  // Real Market Analytics Aggregations (for BI Dashboard)
  const totalCount = listings.length;
  const avgRent = Math.round(listings.reduce((s, x) => s + x.monthly_rent_amd, 0) / Math.max(totalCount, 1));
  const avgSqm = Math.round(listings.reduce((s, x) => s + x.amd_per_sqm, 0) / Math.max(totalCount, 1));
  const fairShare = Math.round((listings.filter((x) => x.risk_flag === 'normal_price').length / Math.max(totalCount, 1)) * 100);

  const byDistrict = districts.map((d) => {
    const grp = listings.filter((x) => x.district === d);
    const meanRent = Math.round(grp.reduce((s, x) => s + x.monthly_rent_amd, 0) / grp.length);
    const meanSqm = Math.round(grp.reduce((s, x) => s + x.amd_per_sqm, 0) / grp.length);
    const meanDiff = Number((grp.reduce((s, x) => s + x.diff_pct, 0) / grp.length).toFixed(1));
    return { district: d, count: grp.length, meanRent, meanSqm, meanDiff };
  }).sort((a, b) => b.meanRent - a.meanRent);

  const maxDistrictRent = Math.max(...byDistrict.map((d) => d.meanRent), 1);
  const maxDistrictSqm = Math.max(...byDistrict.map((d) => d.meanSqm), 1);

  const selectedMapListing = filtered.find((x) => x.listing_id === activePinId) || filtered[0] || null;

  return (
    <div className="rw-marketplace-wrap">
      {/* Top Toolbar (inspired by modern real-estate portals) */}
      <div id="rw-unified-map" className="rw-topbar-row">
        <div>
          <span className="rw-pill-live">{copy.badge}</span>
          <h3 className="rw-found-heading">
            {copy.foundText} <span>{filtered.length}</span> {copy.foundUnit}
          </h3>
          <p className="rw-marketplace-sub">{copy.subtitle}</p>
        </div>

        <div className="rw-view-controls">
          <label className="rw-sort-label">
            <span>{copy.sortBy}</span>
            <select value={sortBy} onChange={(e) => setSortBy(e.target.value)}>
              <option value="default">{copy.sortNewest}</option>
              <option value="price_asc">{copy.sortPriceAsc}</option>
              <option value="price_desc">{copy.sortPriceDesc}</option>
              <option value="best_value">{copy.sortBestValue}</option>
            </select>
          </label>

          <div className="rw-view-toggle" role="group">
            <button
              type="button"
              className={viewMode === 'grid' ? 'active' : ''}
              onClick={() => setViewMode('grid')}
            >
              {copy.gridView}
            </button>
            <button
              type="button"
              className={viewMode === 'map' ? 'active' : ''}
              onClick={() => setViewMode('map')}
            >
              {copy.mapView}
            </button>
          </div>
        </div>
      </div>

      {/* Filter Bar */}
      <div className="rw-filter-bar">
        <select value={districtFilter} onChange={(e) => setDistrictFilter(e.target.value)} aria-label={copy.allDistricts}>
          <option value="ALL">{copy.allDistricts}</option>
          {districts.map((d) => (
            <option key={d} value={d}>{d}</option>
          ))}
        </select>

        <div className="rw-room-pills" role="group" aria-label={copy.allRooms}>
          {['ALL', '1', '2', '3', '4'].map((r) => (
            <button
              key={r}
              type="button"
              className={roomsFilter === r ? 'active' : ''}
              onClick={() => setRoomsFilter(r)}
            >
              {r === 'ALL' ? copy.allRooms : r === '4' ? `4+ ${copy.roomSuffix}` : `${r} ${copy.roomSuffix}`}
            </button>
          ))}
        </div>

        <input
          type="number"
          min="50000"
          step="10000"
          value={maxBudget}
          onChange={(e) => setMaxBudget(e.target.value)}
          placeholder={copy.maxBudgetPlaceholder}
          aria-label={copy.maxBudgetPlaceholder}
        />
      </div>

      {/* VIEW 1: 4-Column Property Grid (inspired by Reference Image 1) */}
      {viewMode === 'grid' && (
        <div className="rw-cards-grid-4">
          {filtered.map((item) => {
            const flagText = copy.flags[item.risk_flag] || copy.flags.insufficient_data;
            const sign = item.diff_pct > 0 ? '+' : '';
            return (
              <article key={item.listing_id} className="rw-apt-card rw-apt-clickable" onClick={() => setModalItem(item)}>
                <div className="rw-apt-media">
                  <CardGallery item={item} roomSuffix={copy.roomSuffix} />
                  <span className={`rw-risk-badge rw-risk-${item.risk_flag}`}>{flagText}</span>
                  <span className="rw-tier-badge">{valueTierLabel(item.value_tier, language)}</span>
                </div>

                <div className="rw-apt-body">
                  <div className="rw-apt-top">
                    <h3>{item.district} · {item.rooms} {copy.roomSuffix}</h3>
                  </div>

                  <p className="rw-apt-specs">
                    <span>{item.area_sqm} {copy.sqm}</span>
                    <span>·</span>
                    <span>{item.floor}/{item.total_floors} {copy.floor}</span>
                  </p>

<div className="rw-prox-grid">
  <span>WSE.AM · {item.collected_at?.slice(0, 10)}</span>
</div>


                  <div className="rw-algo-compact">
                    <span>{copy.fairPrice} <strong>{fmt(item.fair_price_amd)} ֏</strong> ({sign}{item.diff_pct}%)</span>
                    <span>{copy.stdDev} {fmt(item.district_stddev_amd)} ֏</span>
                  </div>

                  <div className="rw-card-footer">
                    <div className="rw-apt-price">
                      <strong>{fmt(item.monthly_rent_amd)} ֏</strong>
                      <span> / {fmt(item.amd_per_sqm)} ֏/{copy.sqm}</span>
                    </div>
                    <a
                      className="rw-wse-link-btn" onClick={(e) => e.stopPropagation()}
                      href={item.source_url || "https://wse.am/"}
                      target="_blank"
                      rel="noopener noreferrer"
                    >
                      {copy.cta}
                    </a>
                  </div>
                </div>
              </article>
            );
          })}
        </div>
      )}

      {/* VIEW 2: Split-Screen Interactive Map with Price Pins & Floating Card (inspired by Reference Image 2) */}
      {viewMode === 'map' && (
        <div className="rw-split-map-shell">
          <div className="rw-split-sidebar">
            <div className="rw-map-mode-bar">
              <span>{mapMode3D ? '3D Relief Perspective' : '2D City Map'}</span>
              <div className="rw-view-toggle">
                <button type="button" className={!mapMode3D ? 'active' : ''} onClick={() => setMapMode3D(false)}>2D</button>
                <button type="button" className={mapMode3D ? 'active' : ''} onClick={() => setMapMode3D(true)}>3D</button>
              </div>
            </div>

            <div className="rw-sidebar-list">
              {filtered.map((item) => (
                <div
                  key={item.listing_id}
                  role="button"
                  tabIndex={0}
                  className={`rw-mini-list-item ${selectedMapListing?.listing_id === item.listing_id ? 'selected' : ''}`}
                  onClick={() => setActivePinId(item.listing_id)}
                  onKeyDown={(e) => { if (e.key === 'Enter') setActivePinId(item.listing_id); }}
                >
                  {item.preview_image_url ? (
    <img
      src={item.preview_image_url}
      alt={item.district}
      loading="lazy"
      referrerPolicy="no-referrer"
    />
  ) : (
    <div className="rw-apt-noimg">{item.district}</div>
  )}
                  <div className="rw-mini-item-info">
                    <strong>{fmt(item.monthly_rent_amd)} ֏</strong>
                    <span>{item.district} · {item.rooms} {copy.roomSuffix} · {item.area_sqm} {copy.sqm}</span>
                    <button
                      type="button"
                      className="rw-open-detail-btn"
                      onClick={(e) => { e.stopPropagation(); setActivePinId(item.listing_id); setModalItem(item); }}
                    >
                      {copy.gridView === 'Ցանցի տեսք' ? `Բացել բնակարանը (${(item.image_urls || []).length} նկար) ↗` : copy.gridView === 'Сетка' ? 'Открыть квартиру ↗' : 'Open listing details ↗'}
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div className="rw-split-map-canvas">
            <Yerevan3DBuildingsMap language={language}
              listings={filtered}
              activeId={selectedMapListing?.listing_id}
              is3D={mapMode3D}
              onSelectListing={(item) => {
                setActivePinId(item.listing_id);
                setModalItem(item);
              }}
            />
          </div>
        </div>
      )}

      {/* VIEW 3: Dark Brand Pro BI Analytics Studio (inspired by Reference Image) */}
      <section className="rw-bi-dashboard rw-bi-pro-dark" aria-label={copy.dashTitle}>
        <div className="rw-bi-header">
          <h3>{copy.dashTitle}</h3>
          <div className="rw-kpi-row">
            <div className="rw-kpi-card">
              <small>{copy.kpiTotal}</small>
              <strong>{totalCount}</strong>
              <span>WSE.AM Snapshot</span>
            </div>
            <div className="rw-kpi-card">
              <small>{copy.kpiAvgRent}</small>
              <strong>{fmt(avgRent)} ֏</strong>
              <span>Sample Mean</span>
            </div>
            <div className="rw-kpi-card">
              <small>{copy.kpiAvgSqm}</small>
              <strong>{fmt(avgSqm)} ֏/մ²</strong>
              <span>Sample Average</span>
            </div>
            <div className="rw-kpi-card">
              <small>{copy.kpiFairShare}</small>
              <strong>{fairShare}%</strong>
              <span>MAD &amp; ML Analysis</span>
            </div>
          </div>
        </div>

        <div className="rw-bi-charts-grid">
          <div className="rw-chart-box">
            <h4>{copy.chartDistrictRent}</h4>
            <div className="rw-hbar-list">
              {byDistrict.map((d) => (
                <div key={d.district} className="rw-hbar-row">
                  <span className="rw-hbar-label">{d.district} ({d.count})</span>
                  <div className="rw-hbar-track">
                    <div className="rw-hbar-fill" style={{ width: `${Math.round((d.meanRent / maxDistrictRent) * 100)}%` }} />
                  </div>
                  <strong className="rw-hbar-val">{fmt(d.meanRent)} ֏</strong>
                </div>
              ))}
            </div>
          </div>

          <div className="rw-chart-box">
            <h4>{copy.chartDistrictSqm}</h4>
            <div className="rw-hbar-list">
              {byDistrict.map((d) => (
                <div key={d.district} className="rw-hbar-row">
                  <span className="rw-hbar-label">{d.district}</span>
                  <div className="rw-hbar-track">
                    <div className="rw-hbar-fill rw-hbar-teal" style={{ width: `${Math.round((d.meanSqm / maxDistrictSqm) * 100)}%` }} />
                  </div>
                  <strong className="rw-hbar-val">{fmt(d.meanSqm)} ֏</strong>
                </div>
              ))}
            </div>
          </div>

          <div className="rw-chart-box">
            <h4>{copy.chartFairDiff}</h4>
            <div className="rw-hbar-list">
              {byDistrict.map((d) => {
                const pos = d.meanDiff >= 0;
                const barW = Math.min(100, Math.round(Math.abs(d.meanDiff) * 3.5));
                return (
                  <div key={d.district} className="rw-hbar-row">
                    <span className="rw-hbar-label">{d.district}</span>
                    <div className="rw-hbar-track">
                      <div
                        className={`rw-hbar-fill ${pos ? 'rw-hbar-amber' : 'rw-hbar-green'}`}
                        style={{ width: `${Math.max(8, barW)}%` }}
                      />
                    </div>
                    <strong className="rw-hbar-val">{pos ? `+${d.meanDiff}%` : `${d.meanDiff}%`}</strong>
                  </div>
                );
              })}
            </div>
          </div>
        </div>
      </section>

      <PropertyDetailModal language={language} item={modalItem} copy={copy} onClose={() => setModalItem(null)} />

      {/* Coordinate Fair-Price & StdDev Estimator */}
      <div hidden className="rw-coord-panel rw-legacy-estimator">
        <h3>{copy.calcTitle}</h3>
        <p>{copy.calcDesc}</p>
        <form className="rw-coord-form" onSubmit={handleCoordinateSubmit}>
          <label>
            <span>{copy.lat}</span>
            <input type="number" step="any" value={coordForm.latitude}
              onChange={(e) => setCoordForm({ ...coordForm, latitude: e.target.value })} required />
          </label>
          <label>
            <span>{copy.lon}</span>
            <input type="number" step="any" value={coordForm.longitude}
              onChange={(e) => setCoordForm({ ...coordForm, longitude: e.target.value })} required />
          </label>
          <label>
            <span>{copy.area}</span>
            <input type="number" min="15" max="400" value={coordForm.area_sqm}
              onChange={(e) => setCoordForm({ ...coordForm, area_sqm: e.target.value })} required />
          </label>
          <label>
            <span>{copy.roomsInput}</span>
            <input type="number" min="1" max="8" value={coordForm.rooms}
              onChange={(e) => setCoordForm({ ...coordForm, rooms: e.target.value })} required />
          </label>
          <label>
            <span>{copy.floorInput}</span>
            <input type="number" min="1" max="30" value={coordForm.floor}
              onChange={(e) => setCoordForm({ ...coordForm, floor: e.target.value })} required />
          </label>
          <label>
            <span>{copy.totalFloorsInput}</span>
            <input type="number" min="1" max="35" value={coordForm.total_floors}
              onChange={(e) => setCoordForm({ ...coordForm, total_floors: e.target.value })} required />
          </label>
          <button type="submit" disabled={coordLoading}>
            {coordLoading ? copy.calculating : copy.calcBtn}
          </button>
        </form>

        {coordResult && (
          <div className="rw-coord-result">
            <div>
              <small>{copy.resolvedDistrict}</small>
              <strong>{coordResult.resolved_district} ({coordResult.ontology_tier})</strong>
            </div>
            <div>
              <small>{copy.estRent}</small>
              <strong>{fmt(coordResult.estimated_fair_rent_amd)} ֏ ({fmt(coordResult.estimated_amd_per_sqm)} ֏/{copy.sqm})</strong>
            </div>
            <div>
              <small>{copy.stdDev}</small>
              <strong>±{fmt(coordResult.district_stddev_amd)} ֏</strong>
            </div>
            <div>
              <small>{language === "hy" ? "Նկարագրական միջակայք (±0.5 StdDev)" : language === "ru" ? "Описательный диапазон (±0.5 StdDev)" : "Descriptive range (±0.5 StdDev)"}</small>
              <strong>{fmt(coordResult.descriptive_range_amd[0])} – {fmt(coordResult.descriptive_range_amd[1])} ֏</strong>
            </div>
            <div>
              <small>🚇 {copy.metro} / 🎓 {copy.uni}</small>
              <strong>{coordResult.nearest_metro} ({coordResult.nearest_metro_km} {copy.km}) · {coordResult.nearest_university} ({coordResult.nearest_university_km} {copy.km})</strong>
            </div>

<div>
  <small>ML Model</small>
  <strong>{coordResult.model} · N = {coordResult.training_observations}</strong>
</div>

          </div>
        )}
      </div>
    </div>
  );
}
