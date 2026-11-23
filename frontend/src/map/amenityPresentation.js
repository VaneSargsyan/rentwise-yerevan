import { amenityCategories } from '../api/amenityClient.js';

export const amenityLabels = {
  hy: {
    title: 'Մոտակա հաստատություններ', schools: 'Դպրոցներ', kindergartens: 'Մանկապարտեզներ', pharmacies: 'Դեղատներ', universities: 'Համալսարաններ',
    latitude: 'Լայնություն', longitude: 'Երկայնություն', selectCoordinates: 'Ընտրել այս կետը', mapLabel: 'Երևանի տեղադրության քարտեզ',
    reference: 'Մետրոյի և քաղաքի կենտրոնի կետերը ստատիկ տեղեկատու տվյալներ են, որոնց ճշտությունը չի հաստատվել։',
    loading: 'Որոնվում են մոտակա հաստատությունները…',
    empty: 'Ընտրված կետից մինչև 2 կմ շառավղում այս տեսակի հաստատություններ չեն գտնվել։',
    unavailable: 'Այս տեսակի հաստատությունների ստուգված տվյալներն այս տարածքի համար հասանելի չեն։',
    error: 'Չհաջողվեց բեռնել մոտակա հաստատությունները։',
    timeout: 'Որոնման ծառայությունը ժամանակին չպատասխանեց։',
    retry: 'Կրկին փորձել', source: 'Ստուգված տվյալների աղբյուր', show: 'Ցուցադրել քարտեզի վրա', km: 'կմ',
    scope: 'Ցուցադրվում են մինչև հինգ մոտակա հաստատություններ։ Հեռավորությունը հաշվարկված է ուղիղ գծով։',
  },
  en: {
    title: 'Nearby amenities', schools: 'Schools', kindergartens: 'Kindergartens', pharmacies: 'Pharmacies', universities: 'Universities',
    latitude: 'Latitude', longitude: 'Longitude', selectCoordinates: 'Select these coordinates', mapLabel: 'Yerevan location map',
    reference: 'Metro and city-center points are unverified static references.',
    loading: 'Searching for nearby amenities…',
    empty: 'No amenities of this type were found within 2 km of the selected point.',
    unavailable: 'Verified data for this type of amenity is unavailable in this area.',
    error: 'Could not load nearby amenities.', timeout: 'The search service did not respond in time.',
    retry: 'Try again', source: 'Verified data source', show: 'Show on map', km: 'km',
    scope: 'Shows up to five nearby amenities. Distances are measured in a straight line.',
  },
  ru: {
    title: 'Ближайшие объекты', schools: 'Школы', kindergartens: 'Детские сады', pharmacies: 'Аптеки', universities: 'Университеты',
    latitude: 'Широта', longitude: 'Долгота', selectCoordinates: 'Выбрать координаты', mapLabel: 'Карта Еревана',
    reference: 'Точки метро и центра города — непроверенные справочные данные.',
    loading: 'Ищем ближайшие объекты…',
    empty: 'В радиусе 2 км от выбранной точки объекты этого типа не найдены.',
    unavailable: 'Для этого района нет проверенных данных об объектах этого типа.',
    error: 'Не удалось загрузить ближайшие объекты.', timeout: 'Служба поиска не ответила вовремя.',
    retry: 'Повторить', source: 'Источник проверенных данных', show: 'Показать на карте', km: 'км',
    scope: 'Показано до пяти ближайших объектов. Расстояние измеряется по прямой.',
  },
};

export function getTabTarget(category, key) {
  const index = amenityCategories.indexOf(category);
  if (key === 'Home') return amenityCategories[0];
  if (key === 'End') return amenityCategories.at(-1);
  const previous = key === 'ArrowLeft' || key === 'ArrowUp';
  if (!previous && key !== 'ArrowRight' && key !== 'ArrowDown') return null;
  const direction = previous ? -1 : 1;
  return amenityCategories[(index + direction + amenityCategories.length) % amenityCategories.length];
}

export function amenityName(item, language) {
  return item.names[language]?.trim() || item.name;
}

export function amenityDistance(item, language) {
  const labels = amenityLabels[language] || amenityLabels.hy;
  return `${new Intl.NumberFormat(language, { maximumFractionDigits: 3 }).format(item.distance_km)} ${labels.km}`;
}

