import { useEffect, useRef, useState } from "react";
import { MapContainer, TileLayer, Marker, Popup, Polyline, useMapEvents, useMap } from "react-leaflet";
import L from "leaflet";
import { amenityCategories, loadAmenities, postMap } from "../api/amenityClient.js";
import AmenityTabs from "./AmenityTabs.jsx";
import { amenityDistance, amenityLabels, amenityName } from "../map/amenityPresentation.js";
import "leaflet/dist/leaflet.css";
import "./ApartmentMap.css";

const YEREVAN_CENTER = [40.1811, 44.5136];
const apartmentIcon = L.divIcon({
  className: "rentwise-marker",
  html: '<div class="rentwise-pin"></div>',
  iconSize: [24, 24],
  iconAnchor: [12, 12],
});

function pin(kind, label) {
  return L.divIcon({
    className: `rentwise-${kind}-marker`,
    html: `<div class="rentwise-${kind}-pin">${label}</div>`,
    iconSize: [30, 30],
    iconAnchor: [15, 15],
  });
}

const metroIcon = pin("metro", "M");
const amenityIcons = {
  schools: pin("school", "S"), kindergartens: pin("kindergarten", "K"),
  pharmacies: pin("pharmacy", "P"), universities: pin("university", "U"),
};

const translations = {
  hy: {
    title: "Ընտրիր բնակարանի տեղադրությունը",
    tileError: "Քարտեզի որոշ հատվածներ չեն բեռնվել։ Տեղադրությունը կարող ես նշել կոորդինատներով։",
    description: "Սեղմիր քարտեզի վրա՝ բնակարանի գտնվելու վայրը նշելու և մոտակա մետրոն գտնելու համար։",
    selected: "Ընտրված տեղադրություն",
    apartment: "Բնակարանի տեղադրություն",
    metro: "Մոտակա մետրոյի կայարան",
    distance: "Հեռավորություն",
    accessibility: "Հասանելիություն",
    score: "Մետրոյի հասանելիության միավոր",
    analyzing: "Վերլուծվում է...",
    error: "Չհաջողվեց վերլուծել տեղադրությունը։ Ստուգիր backend-ը։",
    distanceNote: "Հեռավորությունը հաշվարկված է ուղիղ գծով։ Գնահատականը փորձնական է և հիմնված է միայն մետրոյի հեռավորության վրա։",
    ratings: {
      excellent: "Գերազանց",
      good: "Լավ",
      moderate: "Միջին",
      far: "Հեռու"
    }
  },
  en: {
    title: "Select apartment location",
    tileError: "Some map tiles could not load. You can still look up a location using coordinates.",
    description: "Click on the map to select the apartment and find the nearest metro station.",
    selected: "Selected location",
    apartment: "Apartment location",
    metro: "Nearest metro station",
    distance: "Distance",
    accessibility: "Accessibility",
    score: "Metro Accessibility Score",
    analyzing: "Analyzing...",
    error: "Could not analyze the location. Check the backend.",
    distanceNote: "Distance is measured in a straight line. The experimental score is based only on metro proximity.",
    ratings: {
      excellent: "Excellent",
      good: "Good",
      moderate: "Moderate",
      far: "Far"
    }
  },
  ru: {
    title: "Выбери расположение квартиры",
    tileError: "Часть карты не загрузилась. Поиск по координатам по-прежнему доступен.",
    description: "Нажми на карту, чтобы выбрать квартиру и найти ближайшую станцию метро.",
    selected: "Выбранное местоположение",
    apartment: "Расположение квартиры",
    metro: "Ближайшая станция метро",
    distance: "Расстояние",
    accessibility: "Доступность",
    score: "Оценка доступности метро",
    analyzing: "Анализ...",
    error: "Не удалось проанализировать местоположение. Проверь сервер.",
    distanceNote: "Расстояние рассчитано по прямой линии. Экспериментальная оценка учитывает только близость метро.",
    ratings: {
      excellent: "Отличная",
      good: "Хорошая",
      moderate: "Средняя",
      far: "Далеко"
    }
  }
};

const reducedMotion = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;

function LocationPicker({ onSelect }) {
  useMapEvents({
    click(event) {
      const { lat, lng } = event.latlng.wrap();
      onSelect({ latitude: lat, longitude: lng });
    },
  });
  return null;
}

function MapFocus({ location, active }) {
  const map = useMap();
  useEffect(() => { if (active) map.invalidateSize({ pan: false }); }, [active, map]);
  useEffect(() => {
    if (location) map.flyTo([location.latitude, location.longitude], 15, { duration: 1.2, animate: !reducedMotion() });
  }, [location, map]);
  return null;
}

function AmenityFocus({ selected, markerRefs }) {
  const map = useMap();
  useEffect(() => {
    if (!selected) return;
    const { category, item } = selected;
    const position = [item.latitude, item.longitude];
    const openPopup = () => markerRefs.current[`${category}:${item.id}`]?.openPopup();
    if (map.getCenter().equals(position) && map.getZoom() === 17) {
      openPopup();
      return;
    }
    map.once("moveend", openPopup);
    map.flyTo(position, 17, { duration: 1.2, animate: !reducedMotion() });
    return () => map.off("moveend", openPopup);
  }, [selected, markerRefs, map]);
  return null;
}

export default function ApartmentMap({ language = "hy", active = true, mode3d = false, onSelectLocation = null }) {
  const mapSectionRef = useRef(null);
  const markerRefs = useRef({});
  const [tileError, setTileError] = useState(false);
  const [location, setLocation] = useState(null);

  const [latitudeInput, setLatitudeInput] = useState("");
  const [longitudeInput, setLongitudeInput] = useState("");
  const [analysisRequest, setAnalysisRequest] = useState(null);
  const [analysisAttempt, setAnalysisAttempt] = useState(0);
  const [amenityRequest, setAmenityRequest] = useState(null);
  const [amenityAttempt, setAmenityAttempt] = useState(0);
  const [selected, setSelected] = useState(null);
  const [hiddenCategories, setHiddenCategories] = useState([]);
  const t = translations[language] || translations.hy;
  const labels = amenityLabels[language] || amenityLabels.hy;

  function selectLocation(point) {
    if (
      !Number.isFinite(point.latitude) ||
      !Number.isFinite(point.longitude)
    ) return;

    setLatitudeInput(point.latitude.toFixed(6));
    setLongitudeInput(point.longitude.toFixed(6));

    onSelectLocation?.(point);

    if (
      location?.latitude === point.latitude &&
      location.longitude === point.longitude
    ) return;

    setLocation(point);
    setSelected(null);
  }

  function submitCoordinates(event) {
    event.preventDefault();
    const fields = new FormData(event.currentTarget);
    selectLocation({ latitude: Number(fields.get("latitude")), longitude: Number(fields.get("longitude")) });
  }

  function selectAmenity(category, item) {
    setSelected({ category, item });
    mapSectionRef.current?.scrollIntoView({ behavior: reducedMotion() ? "auto" : "smooth", block: "center" });
  }

  function toggleAmenity(category) {
    setHiddenCategories(previous => previous.includes(category)
      ? previous.filter(value => value !== category) : [...previous, category]);
    if (selected?.category === category) setSelected(null);
  }

  useEffect(() => {
    if (!location) return;
    const controller = new AbortController();
    const publish = analysis => {
      if (!controller.signal.aborted) setAnalysisRequest({ location, attempt: analysisAttempt, analysis });
    };
    postMap("/api/location/analyze", location, controller.signal)
      .then(result => {
        if (result?.data_kind !== "static_reference" || !Number.isFinite(result.station_latitude)
          || !Number.isFinite(result.station_longitude)) throw new Error("invalid_location_response");
        publish(result);
      })
      .catch(() => publish(null));
    return () => controller.abort();
  }, [location, analysisAttempt]);

  useEffect(() => {
    if (!location) return;
    const controller = new AbortController();
    const publish = results => {
      if (!controller.signal.aborted) setAmenityRequest({ location, attempt: amenityAttempt, results });
    };
    loadAmenities(location, controller.signal).then(publish).catch(() => publish(null));
    return () => controller.abort();
  }, [location, amenityAttempt]);

  const currentAnalysis = analysisRequest?.location === location && analysisRequest.attempt === analysisAttempt
    ? analysisRequest : null;
  const analysis = currentAnalysis?.analysis;
  const currentAmenities = amenityRequest?.location === location && amenityRequest.attempt === amenityAttempt
    ? amenityRequest : null;
  const results = currentAmenities?.results;
  const score = analysis?.location_score;

  return (
    <section className="apartment-map-card">
      <div className="apartment-map-heading"><h2>{t.title}</h2><p>{t.description}</p></div>
      <form className="map-coordinate-form" onSubmit={submitCoordinates}>
        <label>{labels.latitude}<input
          type="number"
          name="latitude"
          min="-90"
          max="90"
          step="any"
          value={latitudeInput}
          onChange={event => setLatitudeInput(event.target.value)}
          required
        /></label>
        <label>{labels.longitude}<input
          type="number"
          name="longitude"
          min="-180"
          max="180"
          step="any"
          value={longitudeInput}
          onChange={event => setLongitudeInput(event.target.value)}
          required
        /></label>
        <button type="submit" className="amenity-action">{labels.selectCoordinates}</button>
      </form>
      <div role="status" className={tileError ? "map-tile-status" : undefined}>{tileError && t.tileError}</div>
      <div ref={mapSectionRef} role="region" aria-label={labels.mapLabel}>
        <MapContainer center={YEREVAN_CENTER} zoom={12} scrollWheelZoom={false} className="apartment-map">
          <TileLayer
            attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
            url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
            eventHandlers={{ tileerror: () => setTileError(true) }}
          />
          <LocationPicker onSelect={selectLocation} />
          <MapFocus location={location} active={active} />
          <AmenityFocus selected={selected} markerRefs={markerRefs} />
          {amenityCategories.flatMap(category => hiddenCategories.includes(category) ? [] : (
            (results?.[category]?.items ?? []).map(item => {
              const key = `${category}:${item.id}`;
              const name = amenityName(item, language);
              return (
                <Marker key={key} position={[item.latitude, item.longitude]} title={name}
                  icon={amenityIcons[category]} ref={marker => {
                    if (marker) markerRefs.current[key] = marker;
                    else delete markerRefs.current[key];
                  }}>
                  <Popup><strong>{name}</strong><div>{amenityDistance(item, language)}</div></Popup>
                </Marker>
              );
            })
          ))}
          {location && (
            <Marker position={[location.latitude, location.longitude]} icon={apartmentIcon} title={t.apartment}>
              <Popup>{t.apartment}</Popup>
            </Marker>
          )}
          {analysis && (
            <>
              <Marker position={[analysis.station_latitude, analysis.station_longitude]} icon={metroIcon} title={analysis.nearest_metro}>
                <Popup>{analysis.nearest_metro}</Popup>
              </Marker>
              <Polyline positions={[
                [location.latitude, location.longitude],
                [analysis.station_latitude, analysis.station_longitude]
              ]} pathOptions={{ color: "#294b9a", weight: 3, dashArray: "7 7" }} />
            </>
          )}
        </MapContainer>
      </div>

      {location && (
        <>
          <div className="location-details" role="status">
            <strong>{t.selected}</strong>
            <span>{location.latitude.toFixed(6)}, {location.longitude.toFixed(6)}</span>
          </div>
          {!currentAnalysis && <div className="location-analysis-message" role="status">{t.analyzing}</div>}
          {currentAnalysis && !analysis && (
            <div className="location-analysis-error">
              <p role="alert">{t.error}</p>
              <button type="button" className="amenity-action" onClick={() => setAnalysisAttempt(attempt => attempt + 1)}>
                {labels.retry}
              </button>
            </div>
          )}
          {analysis && (
            <div className="location-analysis-card">
              <div className="location-analysis-row"><span>{t.metro}</span><strong>{analysis.nearest_metro}</strong></div>
              <div className="location-analysis-row"><span>{t.distance}</span><strong>{amenityDistance(analysis, language)}</strong></div>
              <div className="location-analysis-row"><span>{t.accessibility}</span><strong>{t.ratings[analysis.accessibility]}</strong></div>
              <div className="location-analysis-row"><span>{t.score}</span><strong>{score} / 100</strong></div>
              <div className="location-score-progress" aria-hidden="true">
                <div className="location-score-progress-fill" style={{ width: `${Math.max(0, Math.min(100, score ?? 0))}%` }} />
              </div>
              <p className="location-analysis-note">{labels.reference} {t.distanceNote}</p>
            </div>
          )}
          <AmenityTabs language={language} results={results} pending={!currentAmenities}
            hiddenCategories={hiddenCategories} selected={selected} onSelect={selectAmenity}
            onToggle={toggleAmenity} onRetry={() => {
              setSelected(null);
              setAmenityAttempt(attempt => attempt + 1);
            }} />
        </>
      )}
    </section>
  );
}
