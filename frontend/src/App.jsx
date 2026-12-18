import rentwiseIcon from "./assets/rentwise-icon.svg";
import { useEffect, useLayoutEffect, useState } from "react";
import ApartmentMap from "./components/ApartmentMap";
import PublicListingsAvailability from "./components/PublicListingsAvailability.jsx";
import PriceIndex from "./components/PriceIndex";
import SyntheticResearch from "./components/SyntheticResearch.jsx";
import WseEstimator from "./components/WseEstimator.jsx";
import { integrationLabels } from "./research/integrationLabels.js";
import { productLabels, workspaceLinks } from "./research/productLabels.js";
import { groupedViews, workspaceRoute } from "./research/workspaceNavigation.js";
import "./App.css";
import "./research/research.css";

const publicTools = new Set(['sr-estimate-title', 'map-context', 'sr-stat-title']);
const languages = [["hy", "ՀՅ", "Հայերեն"], ["en", "EN", "English"], ["ru", "RU", "Русский"]];

function App() {
  const [mapMode3D, setMapMode3D] = useState(false);
  const [selectedCoords, setSelectedCoords] = useState(null);
  const [language, setLanguage] = useState(() => {
    try {
      const saved = localStorage.getItem("rentwise-language");
      return languages.some(([code]) => code === saved) ? saved : "hy";
    } catch {
      return "hy";
    }
  });
  const [navigation, setNavigation] = useState(() => {
    const current = workspaceRoute(window.location.hash);
    return { current, visited: [current.view] };
  });
  const { current, visited } = navigation;
  const ui = integrationLabels[language];
  const copy = productLabels[language];

  useEffect(() => {
    document.documentElement.lang = language;
    document.title = "RentWise Yerevan";
    try {
      localStorage.setItem("rentwise-language", language);
    } catch {
      // The selected language still works when browser storage is unavailable.
    }
  }, [language]);

  useEffect(() => {
    function followHash() {
      const next = workspaceRoute(window.location.hash);
      setNavigation(previous => ({
        current: next,
        visited: previous.visited.includes(next.view) ? previous.visited : [...previous.visited, next.view],
      }));
    }
    window.addEventListener("hashchange", followHash);
    return () => window.removeEventListener("hashchange", followHash);
  }, []);

  useLayoutEffect(() => {
    if (!current.anchor) {
      window.scrollTo({ top: 0, behavior: "instant" });
      return;
    }
    const target = document.getElementById(current.anchor);
    if (!target) return;
    target.focus({ preventScroll: true });
    if (["real-listing-data", "published-aggregates", "price-index", "sr-result-title", "how-it-works"].includes(current.anchor)) {
      target.scrollIntoView({ block: "start", behavior: "instant" });
    } else {
      window.scrollTo({ top: 0, behavior: "instant" });
    }
  }, [current]);

  const groupIndex = workspaceLinks.findIndex(link => link.id === current.group);
  const subviews = groupedViews[current.group];
  const subviewLabel = id => ui.links.find(([target]) => target === id)?.[1];
  const overview = current.view === "overview";

  return (
    <div className="app">
      <a className="integration-skip" href="#main-content" onClick={event => {
        if (!overview) {
          event.preventDefault();
          document.getElementById("main-content").focus();
        }
      }}>{ui.skip}</a>
      <header className="app-header">
        <div className="navbar">
          <a className="brand" href="#main-content">
            <img className="brand-icon rentwise-logo-icon" src={rentwiseIcon} alt="" />
            <span>Rent<span className="brand-accent">Wise</span><small>YEREVAN</small></span>
          </a>
          <div className="language-switcher" role="group" aria-label={ui.language}>
            {languages.map(([code, short, name]) => (
              <button key={code} type="button" lang={code} aria-label={name}
                className={language === code ? "lang-btn active" : "lang-btn"}
                onClick={() => setLanguage(code)} aria-pressed={language === code}>{short}</button>
            ))}
          </div>
        </div>
        <nav className="integration-nav" aria-label={ui.navigation}>
          <a href="#main-content" aria-current={overview ? "page" : undefined}>{copy.overview}</a>
          <a href="#real-listing-data">{copy.exploreMarket}</a>
          <a href="#how-it-works">{copy.howWorks}</a>
          <a href="/research-demo/">RentWise Lab</a>
          <a
            className="rw-admin-access"
            href="/admin/"
            target="_blank"
            rel="noopener noreferrer"
          >
            <svg
              width="17"
              height="17"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.8"
              aria-hidden="true"
            >
              <path d="M12 22s8-4 8-11V5l-8-3-8 3v6c0 7 8 11 8 11z"/>
              <path d="m9 12 2 2 4-4"/>
            </svg>
            {{
              hy: "Կառավարման վահանակ",
              en: "Admin Panel",
              ru: "Панель управления"
            }[language]}
          </a>

          {workspaceLinks.map(({ id }, index) => publicTools.has(id) && (
            <a key={id} href={id === "sr-stat-title" ? "#published-aggregates" : id === "sr-estimate-title" ? "#rw-real-estimator" : id === "map-context" ? "#rw-unified-map" : `#${id}`} aria-current={current.group === id ? "page" : undefined}>
              {copy.navigation[index]}
            </a>
          ))}
        </nav>
      </header>

      <main className="main" id="main-content" tabIndex={-1}>
        <div hidden={!overview}>
          <section className="hero" aria-labelledby="hero-title">
            <div className="hero-content">
              <p className="nav-label">{copy.location}</p>
              <h1 id="hero-title">{copy.headline}<span>{copy.headlineAccent}</span></h1>
              <p className="hero-description">{copy.description}</p>
              <div className="hero-actions">
                <a className="hero-action" href="#rw-real-estimator">{copy.estimateAction}<span aria-hidden="true">↗</span></a>
                <a className="hero-action hero-action-secondary" href="#rw-unified-map">{copy.mapAction}</a>
              </div>
              <p className="hero-features"><span aria-hidden="true" />{copy.demo}</p>
            </div>
          </section>

          <section className="workspace-overview" aria-labelledby="workspace-title">
            <h2 id="workspace-title">{copy.workspace}</h2>
            <nav className="workspace-grid" aria-labelledby="workspace-title">
              {workspaceLinks.map(({ id, mark }, index) => publicTools.has(id) && (
                <a className="workspace-link" key={id} href={id === "sr-stat-title" ? "#published-aggregates" : id === "sr-estimate-title" ? "#rw-real-estimator" : id === "map-context" ? "#rw-unified-map" : `#${id}`}>
                  <span className="workspace-icon" aria-hidden="true">{mark}</span>
                  <span><strong>{copy.tools[index][0]}</strong><small>{copy.tools[index][1]}</small></span>
                  <span className="workspace-arrow" aria-hidden="true">↗</span>
                </a>
              ))}
            </nav>
          </section>

          <section id="how-it-works" tabIndex={-1} className="integration-notice">
            <h2>{copy.howWorks}</h2><p>{copy.howSummary}</p>
            <a href="/research-demo/">RentWise Lab</a>
          </section>
          <div className="source-grid">
            <section id="real-listing-data" tabIndex={-1} aria-labelledby="real-listing-data-title" className="integration-notice">
              <h2 id="real-listing-data-title">{ui.realDataTitle}</h2>
              <PublicListingsAvailability language={language} fallback={ui.realDataUnavailable} externalCoords={selectedCoords} />
              <a href="https://wse.am/snyat/kvartiru/erevan" target="_blank" rel="noopener noreferrer">WSE.AM · {copy.rentalCatalog} ↗</a>
            </section>
            <section id="published-aggregates" tabIndex={-1} aria-label={ui.published}><PriceIndex language={language} /></section>
          </div>
        </div>

        {!overview && <header className="feature-heading">
          <h1>{copy.tools[groupIndex][0]}</h1>
          <p>{copy.tools[groupIndex][1]}</p>
          {subviews && <nav className="feature-subnav" aria-label={ui.sections}>
            {subviews.map(id => <a key={id} href={id === "sr-stat-title" ? "#published-aggregates" : id === "sr-estimate-title" ? "#rw-real-estimator" : id === "map-context" ? "#rw-unified-map" : `#${id}`}
              aria-current={current.view === id ? "page" : undefined}>{subviewLabel(id)}</a>)}
          </nav>}
        </header>}
        {/* Keep visited views mounted so Back preserves form results, filters and map state. */}
        {visited.filter(id => id !== "overview").map(id => (
          <div key={id} hidden={current.view !== id} className="integrated-research">
            {id === "map-context" ? (
              <section id="map-context" tabIndex={-1} aria-label={ui.map}>
                <p className="integration-notice map-reference">{ui.mapNotice}</p>
                <div className="map-mode-card">
                  <div className="map-mode-group" role="group" aria-label={copy.mapMode}>
                    <button type="button" className={!mapMode3D ? "map-mode-active" : ""} onClick={() => setMapMode3D(false)} aria-pressed={!mapMode3D}>2D</button>
                    <button type="button" className={mapMode3D ? "map-mode-active" : ""} onClick={() => setMapMode3D(true)} aria-pressed={mapMode3D}>3D</button>
                  </div>
                  <p id="map-mode-note">
                    {mapMode3D
                      ? (language === "hy" ? "3D ռելիեֆային և հեռանկարային տեսքը միացված է (Երևանի բարձրությունների քարտեզ)։" : language === "ru" ? "Включён 3D-рельеф и перспективный режим карты Еревана." : "3D terrain & perspective tilt mode active for Yerevan.")
                      : (language === "hy" ? "Ստանդարտ 2D քարտեզ։ Սեղմեք 3D՝ ռելիեֆային և հեռանկարային տեսքի համար։" : language === "ru" ? "Стандартная 2D-карта. Нажмите 3D для рельефного режима." : "Standard 2D map. Switch to 3D for terrain & perspective view.")}
                  </p>
                </div>
                <div className={mapMode3D ? "rw-map-3d-stage" : ""}>
                  <ApartmentMap language={language} active={current.view === id} mode3d={mapMode3D} onSelectLocation={setSelectedCoords} />
                </div>
                <aside className="integration-notice map-valuation-link">
                  <a href="#rw-real-estimator">
                    {language === "hy" ? "Գնահատել բնակարանի վարձակալության գինը (WSE.AM ML) ↗" : language === "ru" ? "Оценить стоимость аренды квартиры ↗" : "Estimate apartment rent with ML ↗"}
                  </a>
                  <p>
                    {selectedCoords
                      ? `${selectedCoords.latitude.toFixed(5)}, ${selectedCoords.longitude.toFixed(5)} — ${language === "hy" ? "ընտրված կետի կոորդինատները։ Դրանք ավտոմատ կփոխանցվեն գնահատիչին։" : language === "ru" ? "выбранные координаты автоматически передаются в калькулятор." : "selected coordinates will be transferred to the estimator."}`
                      : (language === "hy" ? "Նշեք կետ քարտեզի վրա՝ տեղանքի ուսումնասիրության համար։" : language === "ru" ? "Выберите точку на карте для изучения местоположения." : "Click a point on the map to explore the location.")}
                  </p>
                </aside>
              </section>
            ) : (
              id === "sr-estimate-title" ? (
                <WseEstimator language={language} externalCoords={selectedCoords} />
              ) : (
                <SyntheticResearch embedded language={language} view={id} />
              )
            )}
          </div>
        ))}
      </main>

      <footer className="footer">
        <span className="footer-brand">
          <img src={rentwiseIcon} alt="" />
          © 2026 RentWise Yerevan
        </span>
        <span className="bottom-note">{copy.demo}</span>
      </footer>
    </div>
  );
}

export default App;
