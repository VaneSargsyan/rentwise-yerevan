import { integrationLabels } from "../research/integrationLabels.js";
import { useEffect, useState } from "react";
import "./PriceIndex.css";

const wsePublishedNov2026 = [
  { district: "Whole Yerevan", amd: { all_apartments: 410000, one_room: 265000, two_rooms: 400000, three_rooms: 500000 }, usd: { all_apartments: 1138, one_room: 736, two_rooms: 1111, three_rooms: 1388 } },
  { district: "Kentron", amd: { all_apartments: 550000, one_room: 320000, two_rooms: 502098, three_rooms: 620000 }, usd: { all_apartments: 1527, one_room: 889, two_rooms: 1394, three_rooms: 1722 } },
  { district: "Arabkir", amd: { all_apartments: 430000, one_room: 300000, two_rooms: 400000, three_rooms: 470000 }, usd: { all_apartments: 1194, one_room: 833, two_rooms: 1111, three_rooms: 1305 } },
  { district: "Nork-Marash", amd: { all_apartments: 425000, one_room: null, two_rooms: 400000, three_rooms: 500000 }, usd: { all_apartments: 1180, one_room: null, two_rooms: 1111, three_rooms: 1388 } },
  { district: "Davtashen", amd: { all_apartments: 400000, one_room: null, two_rooms: 350000, three_rooms: 500000 }, usd: { all_apartments: 1111, one_room: null, two_rooms: 972, three_rooms: 1388 } },
  { district: "Avan", amd: { all_apartments: 380000, one_room: null, two_rooms: 350000, three_rooms: 390000 }, usd: { all_apartments: 1055, one_room: null, two_rooms: 972, three_rooms: 1083 } },
  { district: "Ajapnyak", amd: { all_apartments: 380000, one_room: 230000, two_rooms: 350000, three_rooms: 420000 }, usd: { all_apartments: 1055, one_room: 639, two_rooms: 972, three_rooms: 1166 } },
  { district: "Kanaker-Zeytun", amd: { all_apartments: 350000, one_room: 250000, two_rooms: 360000, three_rooms: 370000 }, usd: { all_apartments: 972, one_room: 694, two_rooms: 1000, three_rooms: 1027 } },
  { district: "Malatia-Sebastia", amd: { all_apartments: 350000, one_room: null, two_rooms: 330000, three_rooms: 350000 }, usd: { all_apartments: 972, one_room: null, two_rooms: 916, three_rooms: 972 } },
  { district: "Shengavit", amd: { all_apartments: 320000, one_room: 250000, two_rooms: 315000, three_rooms: 360000 }, usd: { all_apartments: 889, one_room: 694, two_rooms: 875, three_rooms: 1000 } },
  { district: "Nor Nork", amd: { all_apartments: 300000, one_room: 250000, two_rooms: 310000, three_rooms: 320000 }, usd: { all_apartments: 833, one_room: 694, two_rooms: 861, three_rooms: 889 } },
  { district: "Erebuni", amd: { all_apartments: 270000, one_room: 250000, two_rooms: 280000, three_rooms: 400000 }, usd: { all_apartments: 750, one_room: 694, two_rooms: 777, three_rooms: 1111 } },
];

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
    note: "Սրանք հրապարակված շուկայական ցուցանիշներ են (WSE.AM, 01.11.2026, CC-BY-4.0)։",
    amd: "դրամ",
    districtCol: "Վարչական շրջան",
    attribution: "Աղբյուր՝ WSE.AM («Ինդեքս Երևանի վարձակալության», 01.11.2026, լիցենզիա՝ CC-BY-4.0)",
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
    note: "These are published market figures (WSE.AM, 2026-11-01, CC-BY-4.0).",
    amd: "AMD",
    districtCol: "District",
    attribution: "Source: WSE.AM (Yerevan Rent Index, 2026-11-01, CC-BY-4.0)",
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
    note: "Это опубликованные рыночные показатели (WSE.AM, 01.11.2026, CC-BY-4.0).",
    amd: "AMD",
    districtCol: "Район",
    attribution: "Источник: WSE.AM (Индекс аренды Еревана, 01.11.2026, CC-BY-4.0)",
    types: {
      all_apartments: "Все квартиры",
      one_room: "1-комнатная",
      two_rooms: "2-комнатная",
      three_rooms: "3-комнатная"
    }
  }
};

const districtNames = {
  "Whole Yerevan": ["Ամբողջ Երևան", "Whole Yerevan", "Весь Ереван"],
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

function PriceIndex({ language = "hy", blocked = false }) {
  const [source, setSource] = useState("wse");
  const [data, setData] = useState([]);
  const [selectedDistrict, setSelected] = useState("");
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
    if (blocked) return;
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
  }, [source, blocked]);

  const selected = data.some(item => item.district === selectedDistrict)
    ? selectedDistrict : (data[0]?.district ?? "");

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

  if (blocked) return <section className="price-index" id="price-index">
        <h2>{t.title}</h2>
        <p role="status" className="integration-notice">{integrationLabels[language].publishedNotice}</p>
        <p className="price-index-subtitle">{t.attribution}</p>
        <div className="wse-stat-scroll" tabIndex={0} role="region" aria-label={t.title}>
          <table>
            <thead>
              <tr>
                <th scope="col">{t.districtCol}</th>
                <th scope="col">{t.types.all_apartments} (AMD / USD)</th>
                <th scope="col">{t.types.one_room} (AMD)</th>
                <th scope="col">{t.types.two_rooms} (AMD)</th>
                <th scope="col">{t.types.three_rooms} (AMD)</th>
              </tr>
            </thead>
            <tbody>
              {wsePublishedNov2026.map((row) => (
                <tr key={row.district}>
                  <th scope="row">{name(row.district)}</th>
                  <td>{format(row.amd.all_apartments)} AMD (${format(row.usd.all_apartments)})</td>
                  <td>{row.amd.one_room != null ? `${format(row.amd.one_room)} AMD` : "—"}</td>
                  <td>{row.amd.two_rooms != null ? `${format(row.amd.two_rooms)} AMD` : "—"}</td>
                  <td>{row.amd.three_rooms != null ? `${format(row.amd.three_rooms)} AMD` : "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>;

  return (
    <section className="price-index" id="price-index">
      <div className="price-index-heading">
        <span className="price-index-eyebrow">{t.eyebrow}</span>
        <h2>{t.title}</h2>
        <p>{t.subtitle}</p>
      </div>
      {loading && <p className="price-index-message">{t.loading}</p>}
      {!loading && error && <p className="price-index-message">{t.error}</p>}
      {!loading && !error && !data.length && <p className="price-index-message">{t.empty}</p>}
      {!loading && !error && data.length > 0 && (
        <>
          {current && (
            <div className="price-index-stats">
              <div className="price-index-stat">
                <span>{t.rent}</span>
                <strong>{currentRent == null ? t.unavailable : `${format(currentRent)} ${currency}`}</strong>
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
          <p className="price-index-warning">{t.note}</p>
        </>
      )}
    </section>
  );
}

export default PriceIndex;
