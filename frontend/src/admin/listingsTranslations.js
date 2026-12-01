export const listingsTranslations = {
  hy: {
    description: 'Պահպանված հայտարարությունների վիճակագրական դիտարկում',
    total: 'Ընդհանուր հայտարարություններ',
    results: 'Ցուցադրվող արդյունքներ',
    search: 'Որոնել ըստ ID-ի',
    district: 'Վարչական շրջան',
    allDistricts: 'Բոլոր շրջանները',
    rooms: 'Սենյակներ',
    allRooms: 'Բոլորը',
    sort: 'Դասավորում',
    defaultSort: 'Սկզբնական հերթականություն',
    priceAsc: 'Գին՝ ցածրից բարձր',
    priceDesc: 'Գին՝ բարձրից ցածր',
    id: 'Հայտարարության ID',
    area: 'Մակերես (մ²)',
    floor: 'Հարկ',
    rent: 'Ամսական վարձ (֏)',
    perSqm: 'Գին / մ²',
    source: 'Աղբյուր',
    collected: 'Հավաքագրման ամսաթիվ',
    availability: 'Հասանելիություն',
    unverified: 'Չստուգված',
    loading: 'Բեռնվում է...',
    error: 'Տվյալները հասանելի չեն',
    empty: 'Հայտարարություններ չեն գտնվել',
    reset: 'Մաքրել ֆիլտրերը',
    retry: 'Կրկին փորձել',
    forbidden: 'Մուտքն արգելված է',
    note: 'Պահպանված տվյալներ։ Ներկայիս ակտիվ կարգավիճակը հաստատված չէ։',
    demoNote: 'Փորձնական տվյալներ՝ միայն համակարգի ցուցադրման համար։'
  },

  en: {
    description: 'Statistical overview of stored listings',
    total: 'Total listings',
    results: 'Displayed results',
    search: 'Search by ID',
    district: 'District',
    allDistricts: 'All districts',
    rooms: 'Rooms',
    allRooms: 'All rooms',
    sort: 'Sort by',
    defaultSort: 'Default order',
    priceAsc: 'Price: low to high',
    priceDesc: 'Price: high to low',
    id: 'Listing ID',
    area: 'Area (m²)',
    floor: 'Floor',
    rent: 'Monthly rent (AMD)',
    perSqm: 'Price / m²',
    source: 'Source',
    collected: 'Collection date',
    availability: 'Availability',
    unverified: 'Unverified',
    loading: 'Loading...',
    error: 'Data unavailable',
    empty: 'No listings found',
    reset: 'Reset filters',
    retry: 'Try again',
    forbidden: 'Access denied',
    note: 'Stored data. Current active status has not been verified.',
    demoNote: 'Synthetic data for demonstration purposes only.'
  },

  ru: {
    description: 'Статистический обзор сохранённых объявлений',
    total: 'Всего объявлений',
    results: 'Показано результатов',
    search: 'Поиск по ID',
    district: 'Район',
    allDistricts: 'Все районы',
    rooms: 'Комнаты',
    allRooms: 'Все комнаты',
    sort: 'Сортировка',
    defaultSort: 'Исходный порядок',
    priceAsc: 'Цена по возрастанию',
    priceDesc: 'Цена по убыванию',
    id: 'ID объявления',
    area: 'Площадь (м²)',
    floor: 'Этаж',
    rent: 'Аренда в месяц (AMD)',
    perSqm: 'Цена / м²',
    source: 'Источник',
    collected: 'Дата сбора',
    availability: 'Доступность',
    unverified: 'Не проверено',
    loading: 'Загрузка...',
    error: 'Данные недоступны',
    empty: 'Объявления не найдены',
    reset: 'Сбросить фильтры',
    retry: 'Повторить',
    forbidden: 'Доступ запрещён',
    note: 'Сохранённые данные. Текущий статус не подтверждён.',
    demoNote: 'Синтетические данные только для демонстрации.'
  }
}

Object.assign(listingsTranslations.hy, {
  observations: 'Ընդհանուր դիտարկումներ',
  excluded: 'Չներառված հայտարարություններ',
  priceNote: 'Գները ներկայացված են AMD-ով։ Սկզբնական արժույթը հաստատված չէ։',
  total: 'AMD հայտարարություններ'
})

Object.assign(listingsTranslations.en, {
  observations: 'Total observations',
  excluded: 'Excluded listings',
  priceNote: 'Prices displayed in AMD. Original currency is unverified.',
  total: 'AMD listings'
})

Object.assign(listingsTranslations.ru, {
  observations: 'Всего наблюдений',
  excluded: 'Исключённые объявления',
  priceNote: 'Цены отображены в AMD. Исходная валюта не подтверждена.',
  total: 'Объявления в AMD'
})
