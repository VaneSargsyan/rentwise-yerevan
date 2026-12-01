export const analyticsTranslations = {
  hy: {
    description: 'Վարձակալության շուկայի վիճակագրական վերլուծություն',
    demoNote: 'Փորձնական տվյալներ՝ միայն համակարգի ցուցադրման համար։',
    total: 'Հայտարարությունների քանակ',
    average: 'Միջին վարձավճար',
    median: 'Մեդիան վարձավճար',
    minimum: 'Նվազագույն գին',
    maximum: 'Առավելագույն գին',
    districtPrices: 'Միջին վարձավճարն ըստ վարչական շրջանի',
    districtDistribution: 'Բաշխումն ըստ վարչական շրջանների',
    roomDistribution: 'Բաշխումն ըստ սենյակների քանակի',
    listings: 'Հայտարարություններ',
    rooms: 'Սենյակներ',
    currency: '֏',
    empty: 'Տվյալներ չկան',
    Kentron: 'Կենտրոն',
    Arabkir: 'Արաբկիր',
    Davtashen: 'Դավթաշեն'
  },

  en: {
    description: 'Rental market statistical analysis',
    demoNote: 'Synthetic data for demonstration purposes only.',
    total: 'Total listings',
    average: 'Average rent',
    median: 'Median rent',
    minimum: 'Minimum rent',
    maximum: 'Maximum rent',
    districtPrices: 'Average rent by district',
    districtDistribution: 'Distribution by district',
    roomDistribution: 'Distribution by number of rooms',
    listings: 'Listings',
    rooms: 'Rooms',
    currency: 'AMD',
    empty: 'No data available',
    Kentron: 'Kentron',
    Arabkir: 'Arabkir',
    Davtashen: 'Davtashen'
  },

  ru: {
    description: 'Статистический анализ рынка аренды',
    demoNote: 'Синтетические данные только для демонстрации.',
    total: 'Количество объявлений',
    average: 'Средняя аренда',
    median: 'Медианная аренда',
    minimum: 'Минимальная цена',
    maximum: 'Максимальная цена',
    districtPrices: 'Средняя аренда по районам',
    districtDistribution: 'Распределение по районам',
    roomDistribution: 'Распределение по количеству комнат',
    listings: 'Объявления',
    rooms: 'Комнаты',
    currency: 'AMD',
    empty: 'Нет данных',
    Kentron: 'Кентрон',
    Arabkir: 'Арабкир',
    Davtashen: 'Давташен'
  }
}

Object.assign(analyticsTranslations.hy, {
  loading: 'Բեռնվում է...',
  error: 'Վերլուծությունը հասանելի չէ',
  forbidden: 'Մուտքն արգելված է',
  retry: 'Կրկին փորձել',
  realNote: 'Իրական հայտարարությունների պահպանված AMD գների վերլուծություն։',
  priceIndexes: 'Գների ինդեքսներն ըստ վարչական շրջանների',
  baseline: 'Պայմանական բազային արժեք',
  district: 'Վարչական շրջան',
  medianPerSqm: 'Մեդիան գին / մ²',
  insufficient: 'Անբավարար տվյալներ',
  mlTitle: 'Machine Learning մոդելների համեմատություն',
  bestModel: 'Լավագույն մոդել',
  model: 'Մոդել',
  mlNote: 'Փոքր ընտրանք։ Անկախ շուկայական վավերացում չի կատարվել։',
  'Կենտրոն': 'Կենտրոն',
  'Արաբկիր': 'Արաբկիր',
  'Դավթաշեն': 'Դավթաշեն',
  'Ավան': 'Ավան',
  'Աջափնյակ': 'Աջափնյակ',
  'Էրեբունի': 'Էրեբունի',
  'Քանաքեռ-Զեյթուն': 'Քանաքեռ-Զեյթուն'
})

Object.assign(analyticsTranslations.en, {
  loading: 'Loading...',
  error: 'Analytics unavailable',
  forbidden: 'Access denied',
  retry: 'Try again',
  realNote: 'Analysis of stored AMD asking prices from real listings.',
  priceIndexes: 'District price indexes',
  baseline: 'Reference baseline',
  district: 'District',
  medianPerSqm: 'Median price / m²',
  insufficient: 'Insufficient data',
  mlTitle: 'Machine Learning model comparison',
  bestModel: 'Best model',
  model: 'Model',
  mlNote: 'Small sample. Independent market validation is unavailable.',
  'Կենտրոն': 'Kentron',
  'Արաբկիր': 'Arabkir',
  'Դավթաշեն': 'Davtashen',
  'Ավան': 'Avan',
  'Աջափնյակ': 'Ajapnyak',
  'Էրեբունի': 'Erebuni',
  'Քանաքեռ-Զեյթուն': 'Kanaker-Zeytun'
})

Object.assign(analyticsTranslations.ru, {
  loading: 'Загрузка...',
  error: 'Аналитика недоступна',
  forbidden: 'Доступ запрещён',
  retry: 'Повторить',
  realNote: 'Анализ сохранённых цен реальных объявлений в AMD.',
  priceIndexes: 'Индексы цен по районам',
  baseline: 'Условная базовая стоимость',
  district: 'Район',
  medianPerSqm: 'Медианная цена / м²',
  insufficient: 'Недостаточно данных',
  mlTitle: 'Сравнение моделей машинного обучения',
  bestModel: 'Лучшая модель',
  model: 'Модель',
  mlNote: 'Малая выборка. Независимая рыночная проверка не проведена.',
  'Կենտրոն': 'Кентрон',
  'Արաբկիր': 'Арабкир',
  'Դավթաշեն': 'Давташен',
  'Ավան': 'Аван',
  'Աջափնյակ': 'Ачапняк',
  'Էրեբունի': 'Эребуни',
  'Քանաքեռ-Զեյթուն': 'Канакер-Зейтун'
})

Object.assign(analyticsTranslations.hy, {
  stddev: 'Ստանդարտ շեղում',
  index: 'Գնային ինդեքս',
  tier: 'Արժեքային դաս'
})

Object.assign(analyticsTranslations.en, {
  stddev: 'Standard deviation',
  index: 'Price index',
  tier: 'Value tier',
  'Նոր Նորք': 'Nor Nork',
  'Շենգավիթ': 'Shengavit',
  'Մալաթիա-Սեբաստիա': 'Malatia-Sebastia',
  'Նորք-Մարաշ': 'Nork-Marash',
  'Նուբարաշեն': 'Nubarashen'
})

Object.assign(analyticsTranslations.ru, {
  stddev: 'Стандартное отклонение',
  index: 'Индекс цен',
  tier: 'Ценовая категория',
  'Նոր Նորք': 'Нор Норк',
  'Շենգավիթ': 'Шенгавит',
  'Մալաթիա-Սեբաստիա': 'Малатия-Себастия',
  'Նորք-Մարաշ': 'Норк-Мараш',
  'Նուբարաշեն': 'Нубарашен'
})
