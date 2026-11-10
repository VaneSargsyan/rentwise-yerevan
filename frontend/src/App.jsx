
import { useEffect, useState } from "react";
import "./App.css";
import ApartmentMap from "./components/ApartmentMap";
import PriceIndex from "./components/PriceIndex";

const API_URL = "http://127.0.0.1:8000/api/predict";

const districts = [
  "Kentron", "Arabkir", "Davtashen", "Ajapnyak",
  "Nor Nork", "Shengavit", "Malatia-Sebastia",
  "Erebuni", "Avan", "Kanaker-Zeytun",
  "Nork-Marash", "Nubarashen"
];

const conditions = [
  "designer_renovated",
  "capital_renovated",
  "euro_renovated"
];

const translations = {
  hy: {
    brand: "RentWise",
    location: "ԵՐԵՎԱՆ · ՀԱՅԱՍՏԱՆ",
    nav: "AI գնագնահատում",
    badge: "ԽԵԼԱՑԻ ՎԱՐՁԱԿԱԼՈՒԹՅԱՆ ՎԵՐԼՈՒԾՈՒԹՅՈՒՆ",
    hero1: "Իմացիր իրական արժեքը։",
    hero2: "Վարձակալիր խելամիտ։",
    description: "Գնահատիր Երևանի բնակարանների ամսական վարձավճարը՝ մեքենայական ուսուցման և անշարժ գույքի տվյալների օգնությամբ։",
    feature1: "Մեքենայական ուսուցում",
    feature2: "Երևանի վարչական շրջաններ",
    feature3: "Արագ գնահատում",
    details: "ԲՆԱԿԱՐԱՆԻ ՏՎՅԱԼՆԵՐ",
    formTitle: "Պատմիր բնակարանի մասին",
    formDescription: "Լրացրու տվյալները՝ ամսական վարձավճարի կանխատեսում ստանալու համար։",
    district: "Վարչական շրջան",
    area: "Մակերես (մ²)",
    rooms: "Սենյակների քանակ",
    floor: "Հարկ",
    totalFloors: "Ընդհանուր հարկեր",
    condition: "Բնակարանի վիճակ",
    askingRent: "Պահանջվող ամսական վարձավճար (AMD)",
    estimate: "Գնահատել վարձավճարը",
    calculating: "Հաշվարկվում է...",
    valuation: "ՎԱՐՁԱՎՃԱՐԻ ԳՆԱՀԱՏՈՒՄ",
    emptyTitle: "Սկսիր բնակարանի գնահատումը",
    emptyDescription: "Լրացրու բնակարանի տվյալները և սեղմիր գնահատման կոճակը՝ կանխատեսված վարձավճարը տեսնելու համար։",
    estimatedRent: "ԿԱՆԽԱՏԵՍՎՈՂ ԱՄՍԱԿԱՆ ՎԱՐՁԱՎՃԱՐ",
    priceComparison: "ԳՆԵՐԻ ՀԱՄԵՄԱՏՈՒԹՅՈՒՆ",
    askingPrice: "Պահանջվող գին",
    priceDifference: "Տարբերություն",
    potentially_overpriced: "Հնարավոր գերագնահատում",
    potentially_underpriced: "Հնարավոր թերագնահատում",
    within_experimental_range: "Փորձնական միջակայքում",
    perMonth: "ամսական · Երևան, Հայաստան",
    notice: "Սա փորձնական ML գնահատում է։ Տվյալների բազան դեռ փոքր է, ուստի արդյունքը չի կարելի համարել շուկայական վստահելի գին։",
    invalid: "Խնդրում ենք լրացնել բնակարանի ճիշտ տվյալներ։",
    fetchError: "Չհաջողվեց կապ հաստատել սերվերի հետ։",
    serverError: "Չհաջողվեց հաշվարկել վարձավճարը։",
    intelligence: "RENTWISE ՎԵՐԼՈՒԾՈՒԹՅՈՒՆ",
    powered: "Մեքենայական ուսուցում · Փորձնական գնահատումներ",
    footer: "Ավելի խելամիտ վարձակալության որոշումների համար։",
    districts: [
      "Կենտրոն", "Արաբկիր", "Դավթաշեն", "Աջափնյակ",
      "Նոր Նորք", "Շենգավիթ", "Մալաթիա-Սեբաստիա",
      "Էրեբունի", "Ավան", "Քանաքեռ-Զեյթուն",
      "Նորք-Մարաշ", "Նուբարաշեն"
    ],
    conditions: [
      "Դիզայներական վերանորոգում",
      "Կապիտալ վերանորոգում",
      "Եվրովերանորոգում"
    ]
  },
  en: {
    brand: "RentWise",
    location: "YEREVAN · ARMENIA",
    nav: "AI Price Estimator",
    badge: "SMART RENTAL ANALYTICS",
    hero1: "Know the value.",
    hero2: "Rent smarter.",
    description: "Discover estimated monthly rental prices in Yerevan using machine learning and property data.",
    feature1: "Machine Learning",
    feature2: "Yerevan Districts",
    feature3: "Instant Estimates",
    details: "PROPERTY DETAILS",
    formTitle: "Tell us about the apartment",
    formDescription: "Enter the property information to generate a rental price estimate.",
    district: "District",
    area: "Area (m²)",
    rooms: "Rooms",
    floor: "Floor",
    totalFloors: "Total Floors",
    condition: "Apartment Condition",
    askingRent: "Asking Monthly Rent (AMD)",
    estimate: "Estimate Rental Price",
    calculating: "Calculating...",
    valuation: "RENTAL VALUATION",
    emptyTitle: "Your estimate starts here",
    emptyDescription: "Fill in the apartment details and click the estimate button to see the predicted monthly rental price.",
    estimatedRent: "ESTIMATED MONTHLY RENT",
    perMonth: "per month · Yerevan, Armenia",
    notice: "Experimental ML estimate. The current dataset is small, so this value should not be treated as a reliable market price.",
    invalid: "Please enter valid apartment details.",
    fetchError: "Could not connect to the server.",
    serverError: "Unable to calculate rental price.",
    intelligence: "RENTWISE INTELLIGENCE",
    powered: "Machine learning · Experimental estimates",
    footer: "Built for smarter rental decisions.",
    districts,
    conditions: [
      "Designer Renovated",
      "Capital Renovated",
      "Euro Renovated"
    ]
  },
  ru: {
    brand: "RentWise",
    location: "ЕРЕВАН · АРМЕНИЯ",
    nav: "AI-оценка аренды",
    badge: "УМНАЯ АНАЛИТИКА АРЕНДЫ",
    hero1: "Узнай реальную стоимость.",
    hero2: "Арендуй разумно.",
    description: "Оценивай ежемесячную аренду квартир в Ереване с помощью машинного обучения и данных о недвижимости.",
    feature1: "Машинное обучение",
    feature2: "Районы Еревана",
    feature3: "Быстрая оценка",
    details: "ДАННЫЕ КВАРТИРЫ",
    formTitle: "Расскажи о квартире",
    formDescription: "Укажи характеристики квартиры для расчёта примерной стоимости аренды.",
    district: "Район",
    area: "Площадь (м²)",
    rooms: "Количество комнат",
    floor: "Этаж",
    totalFloors: "Всего этажей",
    condition: "Состояние квартиры",
    askingRent: "Запрашиваемая месячная аренда (AMD)",
    estimate: "Оценить стоимость аренды",
    calculating: "Расчёт...",
    valuation: "ОЦЕНКА АРЕНДЫ",
    emptyTitle: "Начни оценку квартиры",
    emptyDescription: "Заполни данные квартиры и нажми кнопку, чтобы увидеть прогноз ежемесячной аренды.",
    estimatedRent: "ПРОГНОЗ ЕЖЕМЕСЯЧНОЙ АРЕНДЫ",
    perMonth: "в месяц · Ереван, Армения",
    notice: "Это экспериментальная ML-оценка. Набор данных пока небольшой, поэтому результат нельзя считать надёжной рыночной ценой.",
    invalid: "Пожалуйста, введи корректные данные квартиры.",
    fetchError: "Не удалось подключиться к серверу.",
    serverError: "Не удалось рассчитать стоимость аренды.",
    intelligence: "АНАЛИТИКА RENTWISE",
    powered: "Машинное обучение · Экспериментальные оценки",
    footer: "Для более разумных решений об аренде.",
    districts: [
      "Кентрон", "Арабкир", "Давташен", "Ачапняк",
      "Нор Норк", "Шенгавит", "Малатия-Себастия",
      "Эребуни", "Аван", "Канакер-Зейтун",
      "Норк-Мараш", "Нубарашен"
    ],
    conditions: [
      "Дизайнерский ремонт",
      "Капитальный ремонт",
      "Евроремонт"
    ]
  }
};

const initialForm = {
  district: "Arabkir",
  area_sqm: "75",
  rooms: "3",
  floor: "5",
  total_floors: "12",
  condition: "designer_renovated",
  asking_rent_amd: ""
};

function App() {
  const [language, setLanguage] = useState(() => {
    try {
      const saved = localStorage.getItem("rentwise-language");
      return translations[saved] ? saved : "hy";
    } catch {
      return "hy";
    }
  });

  const [form, setForm] = useState(initialForm);
  const [prediction, setPrediction] = useState(null);
  const [submittedForm, setSubmittedForm] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const t = translations[language];

  useEffect(() => {
    document.documentElement.lang = language;
    document.title = "RentWise Yerevan";

    try {
      localStorage.setItem("rentwise-language", language);
    } catch {
      return;
    }
  }, [language]);

  const updateField = (field, value) => {
    setForm((previous) => ({ ...previous, [field]: value }));
    setPrediction(null);
    setSubmittedForm(null);
    setError("");
  };

  const handleSubmit = async (event) => {
    event.preventDefault();

    const payload = {
      district: form.district,
      area_sqm: Number(form.area_sqm),
      rooms: Number(form.rooms),
      floor: Number(form.floor),
      total_floors: Number(form.total_floors),
      condition: form.condition
    };

    if (
      !form.area_sqm ||
      !form.rooms ||
      !form.floor ||
      !form.total_floors ||
      !Number.isFinite(payload.area_sqm) ||
      payload.area_sqm <= 0 ||
      !Number.isInteger(payload.rooms) ||
      payload.rooms < 1 ||
      !Number.isInteger(payload.floor) ||
      payload.floor < 0 ||
      !Number.isInteger(payload.total_floors) ||
      payload.total_floors < 1 ||
      payload.floor > payload.total_floors
    ) {
      setError("invalid");
      return;
    }

    setLoading(true);
    setError("");
    setPrediction(null);

    try {
      const askingRent = form.asking_rent_amd.trim();
      const hasAskingRent = askingRent !== "";

      if (
        hasAskingRent &&
        (!Number.isSafeInteger(Number(askingRent)) || Number(askingRent) <= 0)
      ) {
        setError("invalid");
        setLoading(false);
        return;
      }

      const endpoint = hasAskingRent
        ? "http://127.0.0.1:8000/api/analyze-price"
        : API_URL;

      const requestPayload = hasAskingRent
        ? { ...payload, asking_rent_amd: Number(askingRent) }
        : payload;

      const response = await fetch(endpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(requestPayload)
      });

      if (!response.ok) {
        throw new Error("serverError");
      }

      const data = await response.json();

      if (!Number.isFinite(data.predicted_rent_amd)) {
        throw new Error("serverError");
      }

      setPrediction(data);
      setSubmittedForm({ ...form });
    } catch (err) {
      setError(err instanceof TypeError ? "fetchError" : "serverError");
    } finally {
      setLoading(false);
    }
  };

  const districtName = (value) => {
    const index = districts.indexOf(value);
    return index >= 0 ? t.districts[index] : value;
  };

  const formattedPrice = prediction
    ? new Intl.NumberFormat(
        language === "hy" ? "hy-AM" : language === "ru" ? "ru-RU" : "en-US"
      ).format(prediction.predicted_rent_amd)
    : "";

  return (
    <div className="app">
      <header className="navbar">
        <a className="brand" href="/">
          <span className="brand-icon">R</span>
          <span>Rent<span className="brand-accent">Wise</span></span>
        </a>

        <span className="nav-label">{t.location}</span>

        <div className="nav-actions">
          <span className="nav-status">
            <span className="status-dot"></span>
            {t.nav}
          </span>

          <div className="language-switcher" aria-label="Language">
            {["hy", "en", "ru"].map((lang) => (
              <button
                key={lang}
                type="button"
                className={language === lang ? "lang-btn active" : "lang-btn"}
                onClick={() => setLanguage(lang)}
                aria-pressed={language === lang}
              >
                {lang === "hy" ? "ՀՅ" : lang.toUpperCase()}
              </button>
            ))}
          </div>
        </div>
      </header>

      <main className="main">
        <section className="hero">
          <div className="hero-badge">
            <span className="badge-dot"></span>
            {t.badge}
          </div>

          <h1>
            {t.hero1}
            <br />
            <span>{t.hero2}</span>
          </h1>

          <p className="hero-description">{t.description}</p>

          <div className="hero-features">
            <span>✦ {t.feature1}</span>
            <span>✦ {t.feature2}</span>
            <span>✦ {t.feature3}</span>
          </div>
        </section>

        <section className="workspace">
          <div className="form-card">
            <div className="card-header">
              <div>
                <span className="section-label">{t.details}</span>
                <h2>{t.formTitle}</h2>
                <p>{t.formDescription}</p>
              </div>
              <span className="step-number">01 / 02</span>
            </div>

            <form onSubmit={handleSubmit}>
              <div className="field">
                <label htmlFor="district">{t.district}</label>
                <select
                  id="district"
                  value={form.district}
                  onChange={(e) => updateField("district", e.target.value)}
                >
                  {districts.map((district, index) => (
                    <option key={district} value={district}>
                      {t.districts[index]}
                    </option>
                  ))}
                </select>
              </div>

              <div className="field-grid">
                {[
                  ["area_sqm", "area", "0.1", "0.1"],
                  ["rooms", "rooms", "1", "1"],
                  ["floor", "floor", "1", "0"],
                  ["total_floors", "totalFloors", "1", "1"]
                ].map(([key, label, step, min]) => (
                  <div className="field" key={key}>
                    <label htmlFor={key}>{t[label]}</label>
                    <input
                      id={key}
                      type="number"
                      min={min}
                      step={step}
                      required
                      value={form[key]}
                      onChange={(e) => updateField(key, e.target.value)}
                    />
                  </div>
                ))}
              </div>

              <div className="field">
                <label htmlFor="condition">{t.condition}</label>
                <select
                  id="condition"
                  value={form.condition}
                  onChange={(e) => updateField("condition", e.target.value)}
                >
                  {conditions.map((condition, index) => (
                    <option key={condition} value={condition}>
                      {t.conditions[index]}
                    </option>
                  ))}
                </select>
              </div>


              <div className="field">
                <label htmlFor="asking_rent_amd">{t.askingRent}</label>
                <input
                  id="asking_rent_amd"
                  type="number"
                  min="1"
                  step="1"
                  placeholder="450000"
                  value={form.asking_rent_amd}
                  onChange={(e) => updateField("asking_rent_amd", e.target.value)}
                />
              </div>

              {error && (
                <div className="error-message" role="alert">
                  {t[error]}
                </div>
              )}

              <button
                className="estimate-button"
                type="submit"
                disabled={loading}
              >
                {loading ? t.calculating : t.estimate}
                <span aria-hidden="true">→</span>
              </button>
            </form>
          </div>

          <div className="result-card">
            <div className="result-header">
              <span className="section-label">{t.valuation}</span>
              <span className="step-number">02 / 02</span>
            </div>

            {prediction && submittedForm ? (
              <div className="result-content">
                <div className="result-symbol">✦</div>

                <span className="result-caption">
                  {t.estimatedRent}
                </span>

                <div className="price">
                  {formattedPrice}
                  <span> AMD</span>
                </div>

                <p className="price-subtitle">{t.perMonth}</p>


                {prediction.status && (
                  <div className={`price-comparison ${prediction.status}`}>
                    <h3>{t.priceComparison}</h3>
                    <div className="result-detail">
                      <span>{t.askingPrice}</span>
                      <strong>{new Intl.NumberFormat().format(prediction.asking_rent_amd)} AMD</strong>
                    </div>
                    <div className="result-detail">
                      <span>{t.priceDifference}</span>
                      <strong>
                        {prediction.difference_amd > 0 ? "+" : ""}
                        {new Intl.NumberFormat().format(prediction.difference_amd)} AMD
                        {" ("}{prediction.difference_percent > 0 ? "+" : ""}
                        {prediction.difference_percent}%{")"}
                      </strong>
                    </div>
                    <div className="price-comparison-status">
                      {t[prediction.status]}
                    </div>
                    <div className="model-notice">{t.notice}</div>
                  </div>
                )}

                <div className="result-divider"></div>

                <div className="result-detail">
                  <span>{t.district}</span>
                  <strong>{districtName(submittedForm.district)}</strong>
                </div>

                <div className="result-detail">
                  <span>{t.area}</span>
                  <strong>{submittedForm.area_sqm} մ²</strong>
                </div>

                <div className="result-detail">
                  <span>{t.rooms}</span>
                  <strong>{submittedForm.rooms}</strong>
                </div>

                <div className="result-detail">
                  <span>{t.floor}</span>
                  <strong>
                    {submittedForm.floor} / {submittedForm.total_floors}
                  </strong>
                </div>

                <div className="model-notice">{t.notice}</div>
              </div>
            ) : (
              <div className="empty-result">
                <div className="empty-icon">⌁</div>
                <h3>{t.emptyTitle}</h3>
                <p>{t.emptyDescription}</p>

                <div className="empty-decoration">
                  <span></span>
                  <span></span>
                  <span></span>
                </div>
              </div>
            )}
          </div>
        </section>
<ApartmentMap language={language} />
        <div className="bottom-note">
          <span>{t.intelligence}</span>
          <p>{t.powered}</p>
        </div>
        <PriceIndex language={language} />
</main>

      <footer className="footer">
        <span>© 2026 RentWise Yerevan</span>
        <span>{t.footer}</span>
      </footer>
    </div>
  );
}

export default App;
