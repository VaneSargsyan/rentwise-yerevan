import { useState, useEffect, useRef } from "react";
import "./WseEstimator.css";
import { geographyLabel } from "./geographyLabels";
import { valueTierLabel } from "./valueTierLabels";


const districts = [
  ["Կենտրոն", "Kentron", "Кентрон"],
  ["Արաբկիր", "Arabkir", "Арабкир"],
  ["Դավթաշեն", "Davtashen", "Давташен"],
  ["Աջափնյակ", "Ajapnyak", "Ачапняк"],
  ["Նոր Նորք", "Nor Nork", "Нор Норк"],
  ["Շենգավիթ", "Shengavit", "Шенгавит"],
  ["Մալաթիա-Սեբաստիա", "Malatia-Sebastia", "Малатия-Себастия"],
  ["Էրեբունի", "Erebuni", "Эребуни"],
  ["Ավան", "Avan", "Аван"],
  ["Քանաքեռ-Զեյթուն", "Kanaker-Zeytun", "Канакер-Зейтун"],
  ["Նորք-Մարաշ", "Nork-Marash", "Норк-Мараш"],
  ["Նուբարաշեն", "Nubarashen", "Нубарашен"]
];

const copy = {
  hy: {
    title: "Վարձակալության գնի գնահատում",
    subtitle: "Մուտքագրեք բնակարանի բնութագրերը",
    district: "Վարչական շրջան",
    area_sqm: "Մակերես (մ²)",
    rooms: "Սենյակների քանակ",
    floor: "Հարկ",
    total_floors: "Շենքի հարկերի քանակ",
    calculate: "Գնահատել գինը",
    loading: "Հաշվարկվում է...",
    result: "Գնահատված ամսական վարձ",
    sqm: "Գին մեկ մ²-ի համար",
    sample: "Ուսուցման հայտարարություններ",
    error: "Գնահատումը հասանելի չէ։",
    invalid: "Ստուգեք մուտքագրված տվյալները։",
    notice: "Կրթական գնահատում՝ փոքր ընտրանքի հիման վրա։ Չի երաշխավորում շուկայական ճշգրտություն։",
    location: "Գնահատումը հիմնված է վարչական շրջանի, ոչ թե ճշգրիտ կոորդինատների վրա։"
  },
  en: {
    title: "Rental price estimation",
    subtitle: "Enter apartment characteristics",
    district: "District",
    area_sqm: "Area (m²)",
    rooms: "Rooms",
    floor: "Floor",
    total_floors: "Total floors",
    calculate: "Estimate price",
    loading: "Calculating...",
    result: "Estimated monthly rent",
    sqm: "Price per m²",
    sample: "Training listings",
    error: "Estimation is unavailable.",
    invalid: "Check the entered values.",
    notice: "Educational estimate based on a small sample. Market accuracy is not guaranteed.",
    location: "Estimation uses the district, not exact coordinates."
  },
  ru: {
    title: "Оценка стоимости аренды",
    subtitle: "Введите характеристики квартиры",
    district: "Район",
    area_sqm: "Площадь (м²)",
    rooms: "Количество комнат",
    floor: "Этаж",
    total_floors: "Этажность здания",
    calculate: "Рассчитать стоимость",
    loading: "Расчёт...",
    result: "Оценка месячной аренды",
    sqm: "Цена за м²",
    sample: "Объявления для обучения",
    error: "Оценка недоступна.",
    invalid: "Проверьте введённые данные.",
    notice: "Учебная оценка на небольшой выборке. Рыночная точность не гарантируется.",
    location: "Оценка учитывает район, а не точные координаты."
  }
};


const valueCopy = {
  hy: {
    tier: "Շրջանի արժեքային դաս",
    index: "Շրջանի գնային ինդեքս",
    geographicNote: "Հեռավորությունները հաշվարկված են ուղիղ գծով՝ չհաստատված հղումային կոորդինատներից։",
    baselineNote: "Ինդեքսի պայմանական հիմքը՝ 6,000 դրամ/մ², նվազագույնը՝ 5 դիտարկում։",
    mapNote: "Վարչական շրջանը որոշվում է մոտակա կենտրոնակետի միջոցով։"
  },
  en: {
    tier: "District value tier",
    index: "District price index",
    geographicNote: "Straight-line distances based on unverified reference coordinates.",
    baselineNote: "Experimental baseline: 6,000 AMD/m², minimum 5 observations.",
    mapNote: "District is approximated using the nearest district centroid."
  },
  ru: {
    tier: "Ценовая категория района",
    index: "Индекс цен района",
    geographicNote: "Расстояния по прямой на основе непроверенных координат.",
    baselineNote: "Условная база: 6 000 AMD/м², минимум 5 наблюдений.",
    mapNote: "Район определяется приблизительно по ближайшему центроиду."
  }
};

const extra = {
  hy: {
    districtMode: "Վարչական շրջանով",
    mapMode: "Քարտեզով",
    selectMap: "Ընտրել տեղանքը քարտեզից",
    latitude: "Լայնություն",
    longitude: "Երկայնություն",
    mean: "Շրջանի միջին գին",
    median: "Շրջանի մեդիանային գին",
    std: "Ստանդարտ շեղում",
    range: "Նկարագրական գնային միջակայք",
    metro: "Մոտակա մետրո",
    university: "Մոտակա համալսարան",
    center: "Քաղաքի կենտրոն",
    observations: "Շրջանի հայտարարություններ",
    resolved: "Մոտավոր վարչական շրջան",
    insufficient: "Տվյալները բավարար չեն այս տեղանքի գնահատման համար։",
    km: "կմ"
  },
  en: {
    districtMode: "By district",
    mapMode: "By location",
    selectMap: "Choose location on map",
    latitude: "Latitude",
    longitude: "Longitude",
    mean: "District mean",
    median: "District median",
    std: "Standard deviation",
    range: "Descriptive price range",
    metro: "Nearest metro",
    university: "Nearest university",
    center: "City center",
    observations: "District observations",
    resolved: "Approximate district",
    insufficient: "Insufficient data for this location.",
    km: "km"
  },
  ru: {
    districtMode: "По району",
    mapMode: "По карте",
    selectMap: "Выбрать место на карте",
    latitude: "Широта",
    longitude: "Долгота",
    mean: "Средняя цена района",
    median: "Медианная цена",
    std: "Стандартное отклонение",
    range: "Описательный диапазон цен",
    metro: "Ближайшее метро",
    university: "Ближайший университет",
    center: "Центр города",
    observations: "Объявления района",
    resolved: "Приблизительный район",
    insufficient: "Недостаточно данных для оценки.",
    km: "км"
  }
};

export default function WseEstimator({
  language = "hy",
  externalCoords = null
}) {
  const t = copy[language] || copy.hy;
  const x = extra[language] || extra.hy;
  const v = valueCopy[language] || valueCopy.hy;

  const langIndex = { hy: 0, en: 1, ru: 2 }[language] ?? 0;

  const [mode, setMode] = useState(
    externalCoords ? "map" : "district"
  );

  const [form, setForm] = useState({
    district: "Արաբկիր",
    latitude: externalCoords?.latitude ?? 40.1811,
    longitude: externalCoords?.longitude ?? 44.5136,
    area_sqm: 75,
    rooms: 3,
    floor: 5,
    total_floors: 12
  });

  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const requestRef = useRef(null);

  useEffect(() => {
    if (
      Number.isFinite(externalCoords?.latitude) &&
      Number.isFinite(externalCoords?.longitude)
    ) {
      requestRef.current?.abort();

      setMode("map");
      setForm(previous => ({
        ...previous,
        latitude: externalCoords.latitude.toFixed(5),
        longitude: externalCoords.longitude.toFixed(5)
      }));

      setResult(null);
      setError("");
      setLoading(false);
    }
  }, [externalCoords]);

  useEffect(() => {
    return () => requestRef.current?.abort();
  }, []);

  function update(key, value) {
    setForm(previous => ({
      ...previous,
      [key]: value
    }));

    setResult(null);
    setError("");
  }

  function changeMode(value) {
    setMode(value);
    setResult(null);
    setError("");
  }

  async function calculate(event) {
    event.preventDefault();

    setResult(null);
    setError("");

    const payload = {
      area_sqm: Number(form.area_sqm),
      rooms: Number(form.rooms),
      floor: Number(form.floor),
      total_floors: Number(form.total_floors)
    };

    if (payload.floor > payload.total_floors) {
      setError("invalid");
      return;
    }

    const endpoint = mode === "map"
      ? "/api/public/valuate-coordinates"
      : "/api/wse/predict";

    if (mode === "map") {
      payload.latitude = Number(form.latitude);
      payload.longitude = Number(form.longitude);
    } else {
      payload.district = form.district;
    }

    requestRef.current?.abort();

    const controller = new AbortController();
    requestRef.current = controller;

    setLoading(true);

    try {
      const response = await fetch(endpoint, {
        method: "POST",
        cache: "no-store",
        signal: controller.signal,
        headers: {
          "Content-Type": "application/json"
        },
        body: JSON.stringify(payload)
      });

      if (response.status === 422) {
        setError(mode === "map" ? "insufficient" : "invalid");
        return;
      }

      if (!response.ok) throw new Error();

      const data = await response.json();

      const estimate = mode === "map"
        ? data.estimated_fair_rent_amd
        : data.estimated_monthly_rent_amd;

      if (!Number.isFinite(estimate)) throw new Error();

      if (!controller.signal.aborted) {
        setResult({
          ...data,
          estimate,
          mode
        });
      }
    } catch {
      if (!controller.signal.aborted) setError("error");
    } finally {
      if (requestRef.current === controller) {
        setLoading(false);
      }
    }
  }

  const money = value =>
    Number.isFinite(value)
      ? new Intl.NumberFormat(
          {
            hy: "hy-AM",
            en: "en-US",
            ru: "ru-RU"
          }[language] || "hy-AM",
          { maximumFractionDigits: 0 }
        ).format(value) + " ֏"
      : "—";

  const distance = value =>
    Number.isFinite(value)
      ? value + " " + x.km
      : "—";

  return (
    <section
      className="wse-estimator"
      id="rw-real-estimator"
      tabIndex={-1}
    >
      <div className="wse-estimator-heading">
        <span>RentWise AI · WSE.AM</span>
        <h2>{t.title}</h2>
        <p>{t.subtitle}</p>
      </div>

      <div className="wse-mode-switch">
        {[
          ["district", x.districtMode],
          ["map", x.mapMode]
        ].map(([value, label]) => (
          <button
            key={value}
            type="button"
            disabled={loading}
            className={mode === value ? "active" : ""}
            aria-pressed={mode === value}
            onClick={() => changeMode(value)}
          >
            {label}
          </button>
        ))}
      </div>

      <form onSubmit={calculate}>
        <fieldset disabled={loading}>

          {mode === "district" ? (
            <label className="wse-full">
              {t.district}
              <select
                value={form.district}
                onChange={e => update("district", e.target.value)}
              >
                {districts.map(d => (
                  <option key={d[0]} value={d[0]}>
                    {d[langIndex]}
                  </option>
                ))}
              </select>
            </label>
          ) : (
            <>
              <a className="wse-map-link wse-full" href="#map-context">
                {x.selectMap} ↗
              </a>

              <label>
                {x.latitude}
                <input
                  type="number"
                  step="any"
                  min="40.05"
                  max="40.26"
                  required
                  value={form.latitude}
                  onChange={e => update("latitude", e.target.value)}
                />
              </label>

              <label>
                {x.longitude}
                <input
                  type="number"
                  step="any"
                  min="44.40"
                  max="44.62"
                  required
                  value={form.longitude}
                  onChange={e => update("longitude", e.target.value)}
                />
              </label>
            </>
          )}

          {[
            ["area_sqm", 15, 400, "any"],
            ["rooms", 1, 8, 1],
            ["floor", 0, 30, 1],
            ["total_floors", 1, 35, 1]
          ].map(([key, min, max, step]) => (
            <label key={key}>
              {t[key]}
              <input
                type="number"
                required
                min={min}
                max={max}
                step={step}
                value={form[key]}
                onChange={e => update(key, e.target.value)}
              />
            </label>
          ))}

          <button className="wse-calculate" type="submit">
            {loading ? t.loading : t.calculate}
          </button>

        </fieldset>
      </form>

      <div aria-live="polite">

        {error && (
          <p role="alert" className="wse-error">
            {x[error] || t[error]}
          </p>
        )}

        {result && (
          <>
            <div className="wse-estimator-result">
              <span>{t.result}</span>
              <strong>{money(result.estimate)}</strong>
              <p>
                {t.sqm}: {money(
                  result.estimated_amd_per_sqm ??
                  result.estimated_price_per_sqm_amd
                )}
              </p>
              <small>
                {t.sample}: {result.training_observations}
              </small>
              <small>WSE.AM · {result.model}</small>
            </div>

            {result.mode === "map" && (
              <div className="wse-result-grid">
                {[
                  [
                    x.resolved,
                    districts.find(
                      d => d[0] === result.resolved_district
                    )?.[langIndex] || result.resolved_district
                  ],
                  [x.observations, result.district_observations],
                  [x.mean, money(result.district_mean_amd)],
                  [x.median, money(result.district_median_amd)],
                  [x.std, money(result.district_stddev_amd)],
                  [
                    x.range,
                    (result.descriptive_range_amd || [])
                      .map(money).join(" – ")
                  ],
                  [
                    x.metro,
                    geographyLabel(result.nearest_metro, language) + " · " +
                    distance(result.nearest_metro_km)
                  ],
                  [
                    x.university,
                    geographyLabel(result.nearest_university, language) + " · " +
                    distance(result.nearest_university_km)
                  ],
                  [
                    x.center,
                    distance(result.republic_square_km)
                  ],
                  [
                    v.tier,
                    valueTierLabel(result.ontology_tier, language)
                  ],
                  [
                    v.index,
                    Number.isFinite(result.price_index)
                      ? result.price_index.toFixed(2)
                      : valueTierLabel("unassessed", language)
                  ]
                ].map(([label, value]) => (
                  <div key={label} className="wse-result-metric">
                    <small>{label}</small>
                    <strong>{value ?? "—"}</strong>
                  </div>
                ))}
              </div>
            )}
          </>
        )}
      </div>

      <p className="wse-estimator-note">{t.notice}</p>
      <p className="wse-estimator-note">
        {mode === "map" ? v.mapNote : t.location}
      </p>

      {result?.mode === "map" && (
        <>
          <p className="wse-estimator-note">
            {v.baselineNote}
          </p>
          <p className="wse-estimator-note">
            {v.geographicNote}
          </p>
        </>
      )}
    </section>
  );
}
