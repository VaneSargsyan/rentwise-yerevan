import { useEffect, useState } from "react";
import "./PriceIndex.css";

const labels = {
  hy: {
    eyebrow: "ՇՈՒԿԱՅԻ ՎԵՐԼՈՒԾՈՒԹՅՈՒՆ",
    title: "Երևանի վարձավճարները՝ ըստ վարչական շրջանների",
    subtitle: "Համեմատիր WSE.AM-ի հրապարակված ամսական վարձակալության ցուցանիշները։",
    comparison: "Վարչական շրջանների համեմատություն",
    select: "Ընտրիր վարչական շրջանը",
    type: "Բնակարանի տեսակ",
    rent: "Հրապարակված ամսական վարձավճար",
    source: "Աղբյուր",
    date: "Տվյալների ամսաթիվ",
    loading: "Տվյալները բեռնվում են...",
    error: "Չհաջողվեց ստանալ տվյալները։",
    empty: "Տվյալներ դեռ չկան։",
    unavailable: "Տվյալ չկա",
    note: "Սրանք հրապարակված շուկայական ցուցանիշներ են, ոչ թե մեր կողմից հաշվարկված մեդիաններ։",
    amd: "դրամ",
    types: {
      all_apartments: "Բոլոր բնակարանները",
      one_room: "1 սենյականոց",
      two_rooms: "2 սենյականոց",
      three_rooms: "3 սենյականոց"
    }
  },
  en: {
    eyebrow: "MARKET ANALYTICS",
    title: "Rental prices across Yerevan districts",
    subtitle: "Compare monthly rental figures published by WSE.AM.",
    comparison: "District comparison",
    select: "Select a district",
    type: "Apartment type",
    rent: "Published monthly rent",
    source: "Source",
    date: "Reference date",
    loading: "Loading data...",
    error: "Unable to load price data.",
    empty: "No data available.",
    unavailable: "Not available",
    note: "These are published market figures, not medians calculated by RentWise.",
    amd: "AMD",
    types: {
      all_apartments: "All apartments",
      one_room: "1 room",
      two_rooms: "2 rooms",
      three_rooms: "3 rooms"
    }
  },
  ru: {
    eyebrow: "АНАЛИТИКА РЫНКА",
    title: "Арендные цены по районам Еревана",
    subtitle: "Сравни опубликованные WSE.AM показатели месячной аренды.",
    comparison: "Сравнение районов",
    select: "Выбери район",
    type: "Тип квартиры",
    rent: "Опубликованная месячная аренда",
    source: "Источник",
    date: "Дата данных",
    loading: "Загрузка данных...",
    error: "Не удалось загрузить данные.",
    empty: "Данных пока нет.",
    unavailable: "Нет данных",
    note: "Это опубликованные рыночные показатели, а не медианы, рассчитанные RentWise.",
    amd: "AMD",
    types: {
      all_apartments: "Все квартиры",
      one_room: "1-комнатная",
      two_rooms: "2-комнатная",
      three_rooms: "3-комнатная"
    }
  }
};

const districtNames = {
  Kentron: ["Կենտրոն", "Kentron", "Кентрон"],
  Arabkir: ["Արաբկիր", "Arabkir", "Арабкир"],
  Erebuni: ["Էրեբունի", "Erebuni", "Эребуни"],
  "Kanaker-Zeytun": ["Քանաքեռ-Զեյթուն", "Kanaker-Zeytun", "Канакер-Зейтун"],
  "Malatia-Sebastia": ["Մալաթիա-Սեբաստիա", "Malatia-Sebastia", "Малатия-Себастия"],
  Avan: ["Ավան", "Avan", "Аван"],
  Ajapnyak: ["Աջափնյակ", "Ajapnyak", "Ачапняк"],
  Davtashen: ["Դավթաշեն", "Davtashen", "Давташен"],
  "Nor Nork": ["Նոր Նորք", "Nor Nork", "Нор Норк"],
  "Nork-Marash": ["Նորք-Մարաշ", "Nork-Marash", "Норк-Мараш"],
  Shengavit: ["Շենգավիթ", "Shengavit", "Шенгавит"],
  Nubarashen: ["Նուբարաշեն", "Nubarashen", "Нубарашен"]
};

const languageIndex = { hy: 0, en: 1, ru: 2 };

function PriceIndex({ language = "hy" }) {
  const [source, setSource] = useState("wse");
  const [data, setData] = useState([]);
  const [selected, setSelected] = useState("");
  const [apartmentType, setApartmentType] = useState("all_apartments");
  const [metadata, setMetadata] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const t = labels[language] || labels.hy;

  const format = (value) =>
    new Intl.NumberFormat(
      language === "hy" ? "hy-AM" : language === "ru" ? "ru-RU" : "en-US",
      { maximumFractionDigits: 0 }
    ).format(value);

  const name = (district) =>
    districtNames[district]?.[languageIndex[language] ?? 0] || district;

  useEffect(() => {
    const controller = new AbortController();

    async function load() {
      setLoading(true);
      setError("");
      setData([]);
      setMetadata(null);

      try {
        const endpoint = source === "wse"
          ? "http://127.0.0.1:8000/api/price-index"
          : "http://127.0.0.1:8000/api/yerevanestate-price-index";

        const response = await fetch(endpoint, {
          signal: controller.signal
        });

        if (!response.ok) throw new Error("Request failed");

        const result = await response.json();

        if (!controller.signal.aborted) {
          setData(Array.isArray(result.districts) ? result.districts : []);
          setMetadata({
            source: result.source,
            referenceDate: result.reference_date || result.reference_month,
            currency: result.currency
          });
          setError("");
        }
      } catch (err) {
        if (err.name !== "AbortError" && !controller.signal.aborted) {
          setError("fetch");
        }
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    }

    load();
    return () => controller.abort();
  }, [source]);

  useEffect(() => {
    if (data.length && !data.some((item) => item.district === selected)) {
      setSelected(data[0].district);
    }
  }, [data, selected]);

  const getRent = (item) =>
    source === "wse"
      ? item?.published_rent_amd?.[apartmentType]
      : item?.median_rent_usd?.[apartmentType];

  const currency = metadata?.currency || (source === "wse" ? "AMD" : "USD");

  const current = data.find((item) => item.district === selected);
  const currentRent = getRent(current);

  const chartData = data
    .filter((item) => Number.isFinite(getRent(item)))
    .sort((a, b) => getRent(b) - getRent(a));

  const maxRent = Math.max(
    ...chartData.map((item) => getRent(item)),
    1
  );

  return (
    <section className="price-index" id="price-index">
      <div className="price-index-heading">
        <span className="price-index-eyebrow">{t.eyebrow}</span>
        <h2>{t.title}</h2>
        <p>
          {source === "wse"
            ? t.subtitle
            : {
                hy: "YerevanEstate-ի տվյալներով ներկայացված ամսական վարձավճարների մեդիանները՝ USD-ով։",
                en: "Monthly median asking rents attributed to YerevanEstate, in USD.",
                ru: "Медианные месячные цены аренды по данным, приписываемым YerevanEstate, в USD."
              }[language] || "Monthly median asking rents in USD."}
        </p>
      </div>

      <div className="price-index-toolbar">
            <label htmlFor="price-source">{t.source}</label>
            <select
              id="price-source"
              value={source}
              onChange={(event) => {
                setSource(event.target.value);
                setError("");
                setSelected("");
                setApartmentType(
                  event.target.value === "wse" ? "all_apartments" : "1"
                );
              }}
            >
              <option value="wse">WSE.AM (AMD)</option>
              <option value="yerevanestate">YerevanEstate (USD)</option>
            </select>

      </div>

      {loading && <p className="price-index-message">{t.loading}</p>}
      {!loading && error && <p className="price-index-message">{t.error}</p>}
      {!loading && !error && !data.length && (
        <p className="price-index-message">{t.empty}</p>
      )}

      {!loading && !error && data.length > 0 && (
        <>
          <div className="price-index-toolbar">
            <label htmlFor="price-district">{t.select}</label>
            <select
              id="price-district"
              value={selected}
              onChange={(event) => setSelected(event.target.value)}
            >
              {data.map((item) => (
                <option key={item.district} value={item.district}>
                  {name(item.district)}
                </option>
              ))}
            </select>

            <label htmlFor="price-apartment-type">{t.type}</label>
            <select
              id="price-apartment-type"
              value={apartmentType}
              onChange={(event) => setApartmentType(event.target.value)}
            >
              {Object.entries(
                source === "wse"
                  ? t.types
                  : {
                      "1": t.types.one_room,
                      "2": t.types.two_rooms,
                      "3": t.types.three_rooms,
                      "4+": {
                        hy: "4 և ավելի սենյակ",
                        en: "4+ rooms",
                        ru: "4+ комнаты"
                      }[language] || "4+ rooms"
                    }
              ).map(([key, value]) => (
                <option key={key} value={key}>
                  {value}
                </option>
              ))}
            </select>
          </div>

          {current && (
            <div className="price-index-stats">
              <div className="price-index-stat">
                <span>{t.rent}</span>
                <strong>
                  {currentRent == null
                    ? t.unavailable
                    : `${format(currentRent)} ${currency}`}
                </strong>
              </div>

              <div className="price-index-stat">
                <span>{t.source}</span>
                <strong>{metadata?.source || "WSE.AM"}</strong>
              </div>

              <div className="price-index-stat">
                <span>{t.date}</span>
                <strong>{metadata?.referenceDate || t.unavailable}</strong>
              </div>
            </div>
          )}

          <div className="price-index-chart">
            <h3>{t.comparison} — {source === "wse" ? t.types[apartmentType] : ({
  "1": t.types.one_room,
  "2": t.types.two_rooms,
  "3": t.types.three_rooms,
  "4+": {
    hy: "4 և ավելի սենյականոց",
    en: "4+ rooms",
    ru: "4+ комнаты"
  }[language] || "4+ rooms"
}[apartmentType])}</h3>

            {chartData.length === 0 && (
              <p className="price-index-message">{t.empty}</p>
            )}

            {chartData.map((item) => {
              const rent = getRent(item);

              return (
                <div className="price-index-bar-row" key={item.district}>
                  <div className="price-index-bar-label">
                    <span>{name(item.district)}</span>
                    <strong>{format(rent)} {currency}</strong>
                  </div>
                  <div className="price-index-track">
                    <div
                      className={`price-index-fill ${item.district === selected ? "active" : ""}`}
                      style={{ width: `${(rent / maxRent) * 100}%` }}
                    />
                  </div>
                </div>
              );
            })}
          </div>

          <p className="price-index-warning">
            {source === "wse"
              ? t.note
              : {
                  hy: "YerevanEstate-ի տվյալների սկզբնաղբյուրն ու մեդիանների հաշվարկման մեթոդաբանությունը դեռ անկախ հաստատված չեն։ Այս թվերը ներկայացված են փորձնական նպատակով։",
                  en: "The YerevanEstate data source and median calculation methodology have not been independently verified. Figures are shown for experimental purposes.",
                  ru: "Источник данных YerevanEstate и методика расчёта медиан пока не подтверждены независимо. Показатели представлены в экспериментальных целях."
                }[language]}
          </p>
        </>
      )}
    </section>
  );
}

export default PriceIndex;
