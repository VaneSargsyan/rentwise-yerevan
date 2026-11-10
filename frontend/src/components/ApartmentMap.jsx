const amenityModules = import.meta.glob(
  "../data/amenity_name_overrides.json",
  { eager: true, import: "default" }
);

const amenityNameOverrides =
  amenityModules["../data/amenity_name_overrides.json"] ?? {};

import { useEffect, useRef, useState } from "react";
import {
  MapContainer,
  TileLayer,
  Marker,
  Popup,
  Polyline,
  useMapEvents,
  useMap
} from "react-leaflet";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import "./ApartmentMap.css";

const API_URL = "http://127.0.0.1:8000/api/location/analyze";
const SCHOOLS_API_URL = "http://127.0.0.1:8000/api/amenities/schools";
const KINDERGARTENS_API_URL = "http://127.0.0.1:8000/api/amenities/kindergartens";
const PHARMACIES_API_URL = "http://127.0.0.1:8000/api/amenities/pharmacies";
const UNIVERSITIES_API_URL = "http://127.0.0.1:8000/api/amenities/universities";
const YEREVAN_CENTER = [40.1811, 44.5136];

const apartmentIcon = L.divIcon({
  className: "rentwise-marker",
  html: '<div class="rentwise-pin"></div>',
  iconSize: [24, 24],
  iconAnchor: [12, 12]
});

const metroIcon = L.divIcon({
  className: "rentwise-metro-marker",
  html: '<div class="rentwise-metro-pin">M</div>',
  iconSize: [30, 30],
  iconAnchor: [15, 15]
});

const schoolIcon = L.divIcon({
  className: "rentwise-school-marker",
  html: '<div class="rentwise-school-pin">S</div>',
  iconSize: [30, 30],
  iconAnchor: [15, 15]
});

const kindergartenIcon = L.divIcon({
  className: "rentwise-kindergarten-marker",
  html: '<div class="rentwise-kindergarten-pin">K</div>',
  iconSize: [30, 30],
  iconAnchor: [15, 15]
});


const universityIcon = L.divIcon({
  className: "rentwise-university-marker",
  html: '<div class="rentwise-university-pin">U</div>',
  iconSize: [30, 30],
  iconAnchor: [15, 15]
});

const universityLabels = {
  hy: { show: "Ցուցադրել համալսարանները", title: "Մոտակա համալսարաններ", distance: "Հեռավորություն", error: "Չհաջողվեց բեռնել համալսարանները։" },
  en: { show: "Show universities", title: "Nearby universities", distance: "Distance", error: "Could not load universities." },
  ru: { show: "Показать университеты", title: "Ближайшие университеты", distance: "Расстояние", error: "Не удалось загрузить университеты." }
};

const schoolLabels = {
  hy: { show: "Ցուցադրել դպրոցները", title: "Մոտակա դպրոցներ", distance: "Հեռավորություն", error: "Չհաջողվեց բեռնել դպրոցները։" },
  en: { show: "Show schools", title: "Nearby schools", distance: "Distance", error: "Could not load schools." },
  ru: { show: "Показать школы", title: "Ближайшие школы", distance: "Расстояние", error: "Не удалось загрузить школы." }
};

const pharmacyIcon = L.divIcon({
  className: "rentwise-pharmacy-marker",
  html: '<div class="rentwise-pharmacy-pin">P</div>',
  iconSize: [30, 30],
  iconAnchor: [15, 15]
});

const pharmacyLabels = {
  hy: { show: "Ցուցադրել դեղատները", title: "Մոտակա դեղատներ", distance: "Հեռավորություն", error: "Չհաջողվեց բեռնել դեղատները։" },
  en: { show: "Show pharmacies", title: "Nearby pharmacies", distance: "Distance", error: "Could not load pharmacies." },
  ru: { show: "Показать аптеки", title: "Ближайшие аптеки", distance: "Расстояние", error: "Не удалось загрузить аптеки." }
};

const kindergartenLabels = {
  hy: { show: "Ցուցադրել մանկապարտեզները", title: "Մոտակա մանկապարտեզներ", distance: "Հեռավորություն", error: "Չհաջողվեց բեռնել մանկապարտեզները։" },
  en: { show: "Show kindergartens", title: "Nearby kindergartens", distance: "Distance", error: "Could not load kindergartens." },
  ru: { show: "Показать детские сады", title: "Ближайшие детские сады", distance: "Расстояние", error: "Не удалось загрузить детские сады." }
};

const amenityTabLabels = {
  hy: {
    title: "Մոտակա հաստատություններ",
    schools: "Դպրոցներ",
    kindergartens: "Մանկապարտեզներ",
    pharmacies: "Դեղատներ",
    universities: "Համալսարաններ"
  },
  en: {
    title: "Nearby amenities",
    schools: "Schools",
    kindergartens: "Kindergartens",
    pharmacies: "Pharmacies",
    universities: "Universities"
  },
  ru: {
    title: "Ближайшие объекты",
    schools: "Школы",
    kindergartens: "Детские сады",
    pharmacies: "Аптеки",
    universities: "Университеты"
  }
};

const translations = {
  hy: {
    title: "Ընտրիր բնակարանի տեղադրությունը",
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

function LocationPicker({ onSelect }) {
  useMapEvents({
    click(event) {
      onSelect({
        latitude: event.latlng.lat,
        longitude: event.latlng.lng
      });
    }
  });

  return null;
}

function MapFocus({ location }) {
  const map = useMap();

  useEffect(() => {
    if (location) {
      map.flyTo(
        [location.latitude, location.longitude],
        15,
        { duration: 1.2 }
      );
    }
  }, [location, map]);

  return null;
}

function SchoolFocus({ school, markerRefs }) {
  const map = useMap();

  useEffect(() => {
    if (!school) return;

    const position = [school.latitude, school.longitude];

    map.flyTo(position, 17, { duration: 1.2 });

    const openPopup = () => {
      markerRefs.current[school.id]?.openPopup();
    };

    map.once("moveend", openPopup);

    return () => {
      map.off("moveend", openPopup);
    };
  }, [school, map, markerRefs]);

  return null;
}

function KindergartenFocus({ kindergarten, markerRefs }) {
  const map = useMap();

  useEffect(() => {
    if (!kindergarten) return;

    map.flyTo(
      [kindergarten.latitude, kindergarten.longitude],
      17,
      { duration: 1.2 }
    );

    const openPopup = () => {
      markerRefs.current[kindergarten.id]?.openPopup();
    };

    map.once("moveend", openPopup);

    return () => map.off("moveend", openPopup);
  }, [kindergarten, map, markerRefs]);

  return null;
}

function PharmacyFocus({ pharmacy, markerRefs }) {
  const map = useMap();

  useEffect(() => {
    if (!pharmacy) return;

    map.flyTo(
      [pharmacy.latitude, pharmacy.longitude],
      17,
      { duration: 1.2 }
    );

    const openPopup = () => {
      markerRefs.current[pharmacy.id]?.openPopup();
    };

    map.once("moveend", openPopup);

    return () => map.off("moveend", openPopup);
  }, [pharmacy, map, markerRefs]);

  return null;
}


function UniversityFocus({ university, markerRefs }) {
  const map = useMap();

  useEffect(() => {
    if (!university) return;

    map.flyTo(
      [university.latitude, university.longitude],
      17,
      { duration: 1.2 }
    );

    const openPopup = () => {
      markerRefs.current[`${university.osm_type}-${university.osm_id}`]?.openPopup();
    };

    map.once("moveend", openPopup);

    return () => map.off("moveend", openPopup);
  }, [university, map, markerRefs]);

  return null;
}

function getAmenityName(item, language) {
  const override = amenityNameOverrides[item.id]?.[language];

  if (typeof override === "string" && override.trim()) {
    return override.trim();
  }

  const names = item.names || {};
  const candidates = [
    names[language],
    names.hy,
    names.en,
    names.ru,
    item.name
  ].filter(value => typeof value === "string" && value.trim());

  const labels = {
    hy: { school: "Դպրոց թիվ", kindergarten: "Մանկապարտեզ թիվ", pharmacy: "Դեղատուն" },
    en: { school: "School No.", kindergarten: "Kindergarten No.", pharmacy: "Pharmacy" },
    ru: { school: "Школа №", kindergarten: "Детский сад №", pharmacy: "Аптека" }
  };

  const current = labels[language] || labels.hy;

  const kindergartenType = "(?:kindergar(?:ten|den)|детский\\s+сад|детсад|մանկապարտեզ)";
  const schoolType = "(?:school|школа|դպրոց)";

  function findNumberedName(type) {
    const prefix = new RegExp(
      `^${type}\\s*(?:(?:no\\.?|n|№|թիվ)\\s*)?(\\d+)$`,
      "i"
    );

    const suffix = new RegExp(
      `^(?:(?:no\\.?|n|№|թիվ)\\s*)(\\d+)\\s*${type}$`,
      "i"
    );

    for (const candidate of candidates) {
      const value = candidate.trim();
      const match = value.match(prefix) || value.match(suffix);

      if (match) {
        return match[1];
      }
    }

    return null;
  }

  const kindergartenNumber = findNumberedName(kindergartenType);

  if (kindergartenNumber) {
    return `${current.kindergarten} ${kindergartenNumber}`;
  }

  const schoolNumber = findNumberedName(schoolType);

  if (schoolNumber) {
    return `${current.school} ${schoolNumber}`;
  }

  const translated = names[language];

  if (typeof translated === "string" && translated.trim()) {
    return translated.trim();
  }

  const original = (item.name || "").trim();

  if (/^(pharmacy|դեղատուն|аптека)$/i.test(original)) {
    return current.pharmacy;
  }

  return original;
}

export default function ApartmentMap({ language = "hy" }) {
  const mapSectionRef = useRef(null);

  function selectAmenity(setSelected, item) {
    setSelected({ ...item });

    mapSectionRef.current?.scrollIntoView({
      behavior: "smooth",
      block: "center"
    });
  }

  const [location, setLocation] = useState(null);
  const [schools, setSchools] = useState([]);
  const [selectedSchool, setSelectedSchool] = useState(null);
  const schoolMarkerRefs = useRef({});
  const [showSchools, setShowSchools] = useState(true);
  const [schoolsError, setSchoolsError] = useState(false);
  const [kindergartens, setKindergartens] = useState([]);
  const [selectedKindergarten, setSelectedKindergarten] = useState(null);
  const kindergartenMarkerRefs = useRef({});
  const [showKindergartens, setShowKindergartens] = useState(true);
  const [kindergartensError, setKindergartensError] = useState(false);
  const [pharmacies, setPharmacies] = useState([]);
  const [selectedPharmacy, setSelectedPharmacy] = useState(null);
  const pharmacyMarkerRefs = useRef({});
  const [showPharmacies, setShowPharmacies] = useState(true);
  const [pharmaciesError, setPharmaciesError] = useState(false);
  const [universities, setUniversities] = useState([]);
  const [selectedUniversity, setSelectedUniversity] = useState(null);
  const universityMarkerRefs = useRef({});
  const [showUniversities, setShowUniversities] = useState(true);
  const [universitiesError, setUniversitiesError] = useState(false);
  const [activeAmenityTab, setActiveAmenityTab] = useState("schools");
  const [analysis, setAnalysis] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(false);

  const t = translations[language] || translations.hy;

  useEffect(() => {
    if (!location) return;

    const controller = new AbortController();

    async function analyzeLocation() {
      setLoading(true);
      setError(false);
      setAnalysis(null);

      try {
        const response = await fetch(API_URL, {
          method: "POST",
          headers: {
            "Content-Type": "application/json"
          },
          body: JSON.stringify(location),
          signal: controller.signal
        });

        if (!response.ok) {
          throw new Error("Request failed");
        }

        const data = await response.json();

        if (!controller.signal.aborted) {
          setAnalysis(data);
        }
      } catch (err) {
        if (!controller.signal.aborted) {
          setError(true);
        }
      } finally {
        if (!controller.signal.aborted) {
          setLoading(false);
        }
      }
    }

    analyzeLocation();

    return () => controller.abort();
  }, [location]);

  useEffect(() => {
    if (!location) {
      setSchools([]);
      setSchoolsError(false);
      return;
    }

    const controller = new AbortController();

    async function loadSchools() {
      setSchools([]);
      setSchoolsError(false);

      try {
        const response = await fetch(SCHOOLS_API_URL, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(location),
          signal: controller.signal
        });

        if (!response.ok) {
          throw new Error("Schools request failed");
        }

        const data = await response.json();

        if (!controller.signal.aborted) {
          setSchools(Array.isArray(data) ? data : []);
        }
      } catch (err) {
        if (!controller.signal.aborted) {
          setSchoolsError(true);
        }
      }
    }

    loadSchools();

    return () => controller.abort();
  }, [location]);

  useEffect(() => {
    if (!location) {
      setKindergartens([]);
      setKindergartensError(false);
      setSelectedKindergarten(null);
      return;
    }

    const controller = new AbortController();

    async function loadKindergartens() {
      setKindergartens([]);
      setKindergartensError(false);
      setSelectedKindergarten(null);

      try {
        const response = await fetch(KINDERGARTENS_API_URL, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(location),
          signal: controller.signal
        });

        if (!response.ok) {
          throw new Error("Kindergartens request failed");
        }

        const data = await response.json();

        if (!controller.signal.aborted) {
          setKindergartens(Array.isArray(data) ? data : []);
        }
      } catch (err) {
        if (!controller.signal.aborted) {
          setKindergartensError(true);
        }
      }
    }

    loadKindergartens();

    return () => controller.abort();
  }, [location]);

  useEffect(() => {
    if (!location) {
      setPharmacies([]);
      setPharmaciesError(false);
      setSelectedPharmacy(null);
      return;
    }

    const controller = new AbortController();

    async function loadPharmacies() {
      setPharmacies([]);
      setPharmaciesError(false);
      setSelectedPharmacy(null);

      try {
        const response = await fetch(PHARMACIES_API_URL, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(location),
          signal: controller.signal
        });

        if (!response.ok) {
          throw new Error("Pharmacies request failed");
        }

        const data = await response.json();

        if (!controller.signal.aborted) {
          setPharmacies(Array.isArray(data) ? data : []);
        }
      } catch (err) {
        if (!controller.signal.aborted) {
          setPharmaciesError(true);
        }
      }
    }

    loadPharmacies();

    return () => controller.abort();
  }, [location]);

  useEffect(() => {
    if (!location) {
      setUniversities([]);
      setUniversitiesError(false);
      setSelectedUniversity(null);
      return;
    }

    const controller = new AbortController();

    async function loadUniversities() {
      setUniversities([]);
      setUniversitiesError(false);
      setSelectedUniversity(null);

      try {
        const response = await fetch(UNIVERSITIES_API_URL, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(location),
          signal: controller.signal
        });

        if (!response.ok) {
          throw new Error("Universities request failed");
        }

        const data = await response.json();

        if (!controller.signal.aborted) {
          setUniversities(Array.isArray(data) ? data : []);
        }
      } catch (err) {
        if (!controller.signal.aborted) {
          setUniversitiesError(true);
        }
      }
    }

    loadUniversities();

    return () => controller.abort();
  }, [location]);

  const schoolText = schoolLabels[language] || schoolLabels.hy;
  const kindergartenText = kindergartenLabels[language] || kindergartenLabels.hy;
  const pharmacyText = pharmacyLabels[language] || pharmacyLabels.hy;
  const universityText = universityLabels[language] || universityLabels.hy;
  const amenityTabText = amenityTabLabels[language] || amenityTabLabels.hy;
  const score = analysis?.location_score;

  return (
    <section className="apartment-map-card">
      <div className="apartment-map-heading">
        <h2>{t.title}</h2>
        <p>{t.description}</p>
      </div>

      <div ref={mapSectionRef} />

      <MapContainer
        center={YEREVAN_CENTER}
        zoom={12}
        scrollWheelZoom={false}
        className="apartment-map"
      >
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
          url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
        />

        <LocationPicker onSelect={setLocation} />
        <MapFocus location={location} />
        <SchoolFocus school={selectedSchool} markerRefs={schoolMarkerRefs} />
        <PharmacyFocus pharmacy={selectedPharmacy} markerRefs={pharmacyMarkerRefs} />

        {showPharmacies && pharmacies.map((pharmacy) => (
          <Marker
            key={pharmacy.id}
            position={[pharmacy.latitude, pharmacy.longitude]}
            ref={(marker) => {
              if (marker) {
                pharmacyMarkerRefs.current[pharmacy.id] = marker;
              } else {
                delete pharmacyMarkerRefs.current[pharmacy.id];
              }
            }}
            icon={pharmacyIcon}
          >
            <Popup>
              <strong>{getAmenityName(pharmacy, language)}</strong>
              <div>{pharmacyText.distance}: {pharmacy.distance_km} km</div>
            </Popup>
          </Marker>
        ))}
        <KindergartenFocus
          kindergarten={selectedKindergarten}
          markerRefs={kindergartenMarkerRefs}
        />

        {showKindergartens && kindergartens.map((kindergarten) => (
          <Marker
            key={kindergarten.id}
            position={[kindergarten.latitude, kindergarten.longitude]}
            ref={(marker) => {
              if (marker) {
                kindergartenMarkerRefs.current[kindergarten.id] = marker;
              } else {
                delete kindergartenMarkerRefs.current[kindergarten.id];
              }
            }}
            icon={kindergartenIcon}
          >
            <Popup>
              <strong>{getAmenityName(kindergarten, language)}</strong>
              <div>
                {kindergartenText.distance}: {kindergarten.distance_km} km
              </div>
            </Popup>
          </Marker>
        ))}

        {showSchools && schools.map((school) => (
          <Marker
            key={school.id}
            position={[school.latitude, school.longitude]}
            ref={(marker) => {
              if (marker) {
                schoolMarkerRefs.current[school.id] = marker;
              } else {
                delete schoolMarkerRefs.current[school.id];
              }
            }}
            icon={schoolIcon}
          >
            <Popup>
              <strong>{getAmenityName(school, language)}</strong>
              <div>{schoolText.distance}: {school.distance_km} km</div>
            </Popup>
          </Marker>
        ))}


        <UniversityFocus
          university={showUniversities ? selectedUniversity : null}
          markerRefs={universityMarkerRefs}
        />

        {showUniversities && universities.map((university) => {
          const universityId = `${university.osm_type}-${university.osm_id}`;

          return (
            <Marker
              key={universityId}
              position={[university.latitude, university.longitude]}
              icon={universityIcon}
              ref={(marker) => {
                if (marker) {
                  universityMarkerRefs.current[universityId] = marker;
                } else {
                  delete universityMarkerRefs.current[universityId];
                }
              }}
            >
              <Popup>
                <strong>{university.name}</strong>
                <div>{university.distance_km} km</div>
              </Popup>
            </Marker>
          );
        })}

        {location && (
          <Marker
            position={[location.latitude, location.longitude]}
            icon={apartmentIcon}
          >
            <Popup>{t.apartment}</Popup>
          </Marker>
        )}

        {analysis && (
          <>
            <Marker
              position={[
                analysis.station_latitude,
                analysis.station_longitude
              ]}
              icon={metroIcon}
            >
              <Popup>{analysis.nearest_metro}</Popup>
            </Marker>

            <Polyline
              positions={[
                [analysis.latitude, analysis.longitude],
                [
                  analysis.station_latitude,
                  analysis.station_longitude
                ]
              ]}
              pathOptions={{
                color: "#294b9a",
                weight: 3,
                dashArray: "7 7"
              }}
            />
          </>
        )}
      </MapContainer>





      {location && (
        <div className="amenity-visibility-controls">
          <div className="amenity-visibility-grid">
            <label className="amenity-visibility-item">
              <input
                type="checkbox"
                checked={showSchools}
                onChange={(event) => setShowSchools(event.target.checked)}
              />
              <span>{schoolText.show} ({schools.length})</span>
            </label>
            <label className="amenity-visibility-item">
              <input
                type="checkbox"
                checked={showKindergartens}
                onChange={(event) => setShowKindergartens(event.target.checked)}
              />
              <span>{kindergartenText.show} ({kindergartens.length})</span>
            </label>
            <label className="amenity-visibility-item">
              <input
                type="checkbox"
                checked={showPharmacies}
                onChange={(event) => setShowPharmacies(event.target.checked)}
              />
              <span>{pharmacyText.show} ({pharmacies.length})</span>
            </label>
            <label className="amenity-visibility-item">
              <input
                type="checkbox"
                checked={showUniversities}
                onChange={(event) => setShowUniversities(event.target.checked)}
              />
              <span>{universityText.show} ({universities.length})</span>
            </label>
          </div>
          {schoolsError && <p role="alert">{schoolText.error}</p>}
          {kindergartensError && <p role="alert">{kindergartenText.error}</p>}
          {pharmaciesError && <p role="alert">{pharmacyText.error}</p>}
          {universitiesError && <p role="alert">{universityText.error}</p>}
        </div>
      )}

      {location && (
        <div className="amenities-tabs-section">
          <h3>{amenityTabText.title}</h3>
          <div className="amenities-tabs" role="tablist">
            <button
              type="button"
              role="tab"
              aria-selected={activeAmenityTab === "schools"}
              className={`amenity-tab amenity-tab-school ${activeAmenityTab === "schools" ? "active" : ""}`}
              onClick={() => setActiveAmenityTab("schools")}
            >
              {amenityTabText.schools} ({schools.length})
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={activeAmenityTab === "kindergartens"}
              className={`amenity-tab amenity-tab-kindergarten ${activeAmenityTab === "kindergartens" ? "active" : ""}`}
              onClick={() => setActiveAmenityTab("kindergartens")}
            >
              {amenityTabText.kindergartens} ({kindergartens.length})
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={activeAmenityTab === "pharmacies"}
              className={`amenity-tab amenity-tab-pharmacy ${activeAmenityTab === "pharmacies" ? "active" : ""}`}
              onClick={() => setActiveAmenityTab("pharmacies")}
            >
              {amenityTabText.pharmacies} ({pharmacies.length})
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={activeAmenityTab === "universities"}
              className={`amenity-tab amenity-tab-university ${activeAmenityTab === "universities" ? "active" : ""}`}
              onClick={() => setActiveAmenityTab("universities")}
            >
              {amenityTabText.universities} ({universities.length})
            </button>
          </div>
      {activeAmenityTab === "schools" && showSchools && schools.length > 0 && (
        <div className="nearby-schools">
          <h3>{schoolText.title}</h3>
          <div className="nearby-schools-list">
            {[...schools]
              .sort((a, b) => a.distance_km - b.distance_km)
              .map((school) => (
                <button
                  type="button"
                  key={school.id}
                  className={`nearby-school-item nearby-school-button ${selectedSchool?.id === school.id ? "is-selected" : ""}`}
                  onClick={() => selectAmenity(setSelectedSchool, school)}
                >
                  <span className="nearby-school-icon">S</span>
                  <span className="nearby-school-name">{getAmenityName(school, language)}</span>
                  <strong>{school.distance_km} km</strong>
                </button>
              ))}
          </div>
        </div>
      )}

      {activeAmenityTab === "kindergartens" && showKindergartens && kindergartens.length > 0 && (
        <div className="nearby-schools nearby-kindergartens">
          <h3>{kindergartenText.title}</h3>
          <div className="nearby-schools-list">
            {[...kindergartens]
              .sort((a, b) => a.distance_km - b.distance_km)
              .map((kindergarten) => (
                <button
                  type="button"
                  key={kindergarten.id}
                  className={`nearby-school-item nearby-school-button nearby-kindergarten-button ${selectedKindergarten?.id === kindergarten.id ? "is-selected" : ""}`}
                  onClick={() => selectAmenity(setSelectedKindergarten, kindergarten)}
                >
                  <span className="nearby-school-icon nearby-kindergarten-icon">K</span>
                  <span className="nearby-school-name">{getAmenityName(kindergarten, language)}</span>
                  <strong>{kindergarten.distance_km} km</strong>
                </button>
              ))}
          </div>
        </div>
      )}



      {activeAmenityTab === "pharmacies" && showPharmacies && pharmacies.length > 0 && (
        <div className="nearby-schools nearby-pharmacies">
          <h3>{pharmacyText.title}</h3>
          <div className="nearby-schools-list">
            {[...pharmacies]
              .sort((a, b) => a.distance_km - b.distance_km)
              .map((pharmacy) => (
                <button
                  type="button"
                  key={pharmacy.id}
                  className={`nearby-school-item nearby-school-button nearby-pharmacy-button ${selectedPharmacy?.id === pharmacy.id ? "is-selected" : ""}`}
                  onClick={() => selectAmenity(setSelectedPharmacy, pharmacy)}
                >
                  <span className="nearby-school-icon nearby-pharmacy-icon">P</span>
                  <span className="nearby-school-name">{getAmenityName(pharmacy, language)}</span>
                  <strong>{pharmacy.distance_km} km</strong>
                </button>
              ))}
          </div>
        </div>
      )}

      {activeAmenityTab === "universities" && showUniversities && universities.length > 0 && (
        <div className="nearby-schools nearby-universities">
          <h3>{universityText.title}</h3>
          <div className="nearby-schools-list">
            {[...universities]
              .sort((a, b) => a.distance_km - b.distance_km)
              .map((university) => {
                const universityId = `${university.osm_type}-${university.osm_id}`;

                return (
                  <button
                    type="button"
                    key={universityId}
                    className={`nearby-school-item nearby-school-button nearby-university-button ${selectedUniversity?.osm_id === university.osm_id && selectedUniversity?.osm_type === university.osm_type ? "is-selected" : ""}`}
                    onClick={() => selectAmenity(setSelectedUniversity, university)}
                  >
                    <span className="nearby-school-icon nearby-university-icon">U</span>
                    <span className="nearby-school-name">{university.name}</span>
                    <strong>{university.distance_km} km</strong>
                  </button>
                );
              })}
          </div>
        </div>
      )}

        </div>
      )}

      {location && (
        <div className="location-details">
          <strong>{t.selected}</strong>
          <span>
            {location.latitude.toFixed(6)},{" "}
            {location.longitude.toFixed(6)}
          </span>
        </div>
      )}

      {loading && (
        <div className="location-analysis-message">
          {t.analyzing}
        </div>
      )}

      {error && (
        <div className="location-analysis-error" role="alert">
          {t.error}
        </div>
      )}

      {analysis && (
        <div className="location-analysis-card">
          <div className="location-analysis-row">
            <span>{t.metro}</span>
            <strong>{analysis.nearest_metro}</strong>
          </div>

          <div className="location-analysis-row">
            <span>{t.distance}</span>
            <strong>{analysis.distance_km} կմ</strong>
          </div>

          <div className="location-analysis-row">
            <span>{t.accessibility}</span>
            <strong>
              {t.ratings[analysis.accessibility]}
            </strong>
          </div>

          <div className="location-analysis-row">
            <span>{t.score}</span>
            <strong>
              {score} / 100
            </strong>
          </div>

          <div className="location-score-progress">
            <div
              className="location-score-progress-fill"
              style={{ width: `${Math.max(0, Math.min(100, score ?? 0))}%` }}
            />
          </div>

          <p className="location-analysis-note">
            {t.distanceNote}
          </p>
        </div>
      )}
    </section>
  );
}
