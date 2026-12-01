import { useEffect, useState } from "react";
import { valueTierLabel } from "./valueTierLabels";
import "./PriceIndex.css";

const translations = {
  hy: {
    title: "Երևանի վարձակալության շուկա",
    subtitle: "Վարձակալության շուկայի տվյալների վերլուծություն",
    total: "Հայտարարություններ",
    average: "Միջին ամսական վարձ",
    median: "Մեդիանային վարձ",
    sqm: "Մեդիանային գին / մ²",
    coverage: "Ընդգրկված շրջաններ",
    stddev: "Ստանդարտ շեղում",
    district: "Վարչական շրջան",
    count: "Քանակ",
    index: "Գնային ինդեքս",
    tier: "Արժեքային դաս",
    rooms: "սենյակ",
    roomChart: "Բաշխումն ըստ սենյակների",
    rentChart: "Վարձավճարներն ըստ շրջանների",
    indexChart: "Շրջանների գնային ինդեքս",
    comparison: "Վարչական շրջանների համեմատություն",
    loading: "Տվյալները բեռնվում են...",
    error: "Վիճակագրությունը հասանելի չէ։",
    insufficient: "Անբավարար տվյալներ",
    baseline: "Բազային արժեք",
    minSample: "Նվազագույն դիտարկումներ",
    retry: "Կրկին փորձել",
    meanMode: "Միջին",
    medianMode: "Մեդիան",
    note: "Փորձնական կրթական վերլուծություն՝ սահմանափակ ընտրանքի հիման վրա։ Գները առաջարկվող վարձավճարներն են, ոչ թե հաստատված գործարքների արժեքները։"
  },
  en: {
    title: "Yerevan Rental Market",
    subtitle: "Data-driven rental market analytics",
    total: "Listings",
    average: "Average monthly rent",
    median: "Median rent",
    sqm: "Median price / m²",
    coverage: "District coverage",
    stddev: "Standard deviation",
    district: "District",
    count: "Count",
    index: "Price index",
    tier: "Value tier",
    rooms: "rooms",
    roomChart: "Distribution by room count",
    rentChart: "Rental prices by district",
    indexChart: "Neighborhood Price Index",
    comparison: "District comparison",
    loading: "Loading analytics...",
    error: "Analytics unavailable.",
    insufficient: "Insufficient data",
    baseline: "Baseline",
    minSample: "Minimum observations",
    retry: "Try again",
    meanMode: "Mean",
    medianMode: "Median",
    note: "Experimental educational analysis based on a limited sample. Prices are advertised rents, not verified transaction values."
  },
  ru: {
    title: "Рынок аренды Еревана",
    subtitle: "Аналитика рынка аренды жилья",
    total: "Объявления",
    average: "Средняя месячная аренда",
    median: "Медианная аренда",
    sqm: "Медианная цена / м²",
    coverage: "Охват районов",
    stddev: "Стандартное отклонение",
    district: "Район",
    count: "Количество",
    index: "Индекс цен",
    tier: "Ценовая категория",
    rooms: "комн.",
    roomChart: "Распределение по комнатам",
    rentChart: "Стоимость аренды по районам",
    indexChart: "Индекс цен районов",
    comparison: "Сравнение районов",
    loading: "Загрузка аналитики...",
    error: "Аналитика недоступна.",
    insufficient: "Недостаточно данных",
    baseline: "Базовое значение",
    minSample: "Минимум наблюдений",
    retry: "Повторить",
    meanMode: "Среднее",
    medianMode: "Медиана",
    note: "Учебный экспериментальный анализ на ограниченной выборке. Цены отражают предложения, а не подтверждённые сделки."
  }
};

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

export default function PriceIndex({ language = "hy" }) {
  const t = translations[language] || translations.hy;

  const langIndex = { hy: 0, en: 1, ru: 2 }[language] ?? 0;
  const locale = {
    hy: "hy-AM",
    en: "en-US",
    ru: "ru-RU"
  }[language] || "hy-AM";

  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(false);
  const [retry, setRetry] = useState(0);
  const [metric, setMetric] = useState("average");

  useEffect(() => {
    const controller = new AbortController();

    setLoading(true);
    setError(false);
    setData(null);

    async function load() {
      try {
        const response = await fetch("/api/public/analytics", {
          signal: controller.signal,
          cache: "no-store"
        });

        if (!response.ok) throw new Error();

        const result = await response.json();

        if (
          result.status !== "available" ||
          !Array.isArray(result.byDistrict) ||
          !Array.isArray(result.byRooms)
        ) throw new Error();

        if (!controller.signal.aborted) setData(result);
      } catch {
        if (!controller.signal.aborted) setError(true);
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    }

    load();

    return () => controller.abort();
  }, [retry]);

  const name = district =>
    districts.find(d => d[0] === district)?.[langIndex] || district;

  const format = (value, digits = 0) =>
    Number.isFinite(value)
      ? new Intl.NumberFormat(locale, {
          maximumFractionDigits: digits
        }).format(value)
      : "—";

  const money = value =>
    Number.isFinite(value) ? `${format(value)} ֏` : "—";

  const chartData = (data?.byDistrict || [])
    .filter(row => Number.isFinite(row[metric]))
    .sort((a, b) => b[metric] - a[metric]);

  const indexed = (data?.byDistrict || [])
    .filter(row => Number.isFinite(row.price_index))
    .sort((a, b) => b.price_index - a.price_index);

  const maxRent = Math.max(
    1, ...chartData.map(row => row[metric])
  );

  const maxIndex = Math.max(
    125, ...indexed.map(row => row.price_index)
  );

  return (
    <section className="rw-market" id="price-index">

      <header className="rw-market-heading">
        <span>RENTWISE · MARKET INTELLIGENCE</span>
        <h2>{t.title}</h2>
        <p>{t.subtitle}</p>
      </header>

      {loading && <p role="status">{t.loading}</p>}

      {error && (
        <div role="alert">
          <p>{t.error}</p>
          <button onClick={() => setRetry(r => r + 1)}>
            {t.retry}
          </button>
        </div>
      )}

      {data && (
        <>
          <div className="rw-market-kpis">
            {[
              [t.total, data.total],
              [t.average, money(data.average)],
              [t.median, money(data.median)],
              [t.sqm, money(data.median_per_sqm)],
              [t.coverage, `${data.districts_covered} / 12`],
              [t.stddev, money(data.stddev)]
            ].map(([label, value]) => (
              <article className="rw-market-kpi" key={label}>
                <small>{label}</small>
                <strong>{value}</strong>
              </article>
            ))}
          </div>

          <div className="rw-market-charts">

            <article className="rw-market-panel">
              <h3>{t.rentChart}</h3>

              <div className="rw-market-toggle">
                {[
                  ["average", t.meanMode],
                  ["median", t.medianMode]
                ].map(([value, label]) => (
                  <button
                    key={value}
                    type="button"
                    aria-pressed={metric === value}
                    className={metric === value ? "active" : ""}
                    onClick={() => setMetric(value)}
                  >
                    {label}
                  </button>
                ))}
              </div>

              {chartData.map(row => (
                <div className="rw-market-bar" key={row.district}>
                  <div className="rw-market-bar-label">
                    <span>{name(row.district)}</span>
                    <strong>{money(row[metric])}</strong>
                  </div>
                  <div className="rw-market-track">
                    <div style={{
                      width: `${row[metric] / maxRent * 100}%`
                    }} />
                  </div>
                </div>
              ))}
            </article>

            <article className="rw-market-panel">
              <h3>{t.indexChart}</h3>

              <p>{t.baseline}: {money(
                data.index_baseline_amd_per_sqm
              )}/m²</p>

              <p>{t.minSample}: {
                data.minimum_index_observations
              }</p>

              {indexed.map(row => (
                <div className="rw-market-bar" key={row.district}>
                  <div className="rw-market-bar-label">
                    <span>{name(row.district)}</span>
                    <strong>{format(row.price_index, 2)}</strong>
                  </div>

                  <div className="rw-market-track rw-index-track">
                    <div style={{
                      width: `${row.price_index / maxIndex * 100}%`
                    }} />
                    <i style={{
                      left: `${100 / maxIndex * 100}%`
                    }} />
                  </div>

                  <small>{valueTierLabel(
                    row.value_tier, language
                  )}</small>
                </div>
              ))}

              {!indexed.length && <p>{t.insufficient}</p>}

              <p>100 = {t.baseline}</p>
            </article>

            <article className="rw-market-panel">
              <h3>{t.roomChart}</h3>

              {data.byRooms.map(row => (
                <div className="rw-market-bar" key={row.rooms}>
                  <div className="rw-market-bar-label">
                    <span>{row.rooms} {t.rooms}</span>
                    <strong>
                      {row.count} · {format(row.percentage, 2)}%
                    </strong>
                  </div>
                  <div className="rw-market-track rw-room-track">
                    <div style={{
                      width: `${row.percentage}%`
                    }} />
                  </div>
                </div>
              ))}
            </article>

          </div>

          <article className="rw-market-panel">
            <h3>{t.comparison}</h3>

            <div className="rw-market-table-wrap" tabIndex={0}>
              <table className="rw-market-table">
                <thead>
                  <tr>
                    <th>{t.district}</th>
                    <th>{t.count}</th>
                    <th>{t.meanMode}</th>
                    <th>{t.medianMode}</th>
                    <th>{t.sqm}</th>
                    <th>{t.stddev}</th>
                    <th>{t.index}</th>
                    <th>{t.tier}</th>
                  </tr>
                </thead>
                <tbody>
                  {data.byDistrict.map(row => (
                    <tr key={row.district}>
                      <th scope="row">{name(row.district)}</th>
                      <td>{row.count}</td>
                      <td>{money(row.average)}</td>
                      <td>{money(row.median)}</td>
                      <td>{money(row.median_per_sqm)}</td>
                      <td>{money(row.stddev)}</td>
                      <td>{format(row.price_index, 2)}</td>
                      <td>
                        <span className={
                          `rw-market-tier ${row.value_tier}`
                        }>
                          {valueTierLabel(row.value_tier, language)}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </article>

          <footer className="rw-market-footer">
            <strong>WSE.AM · Educational Snapshot</strong>
            <p>{t.note}</p>
          </footer>
        </>
      )}

    </section>
  );
}
