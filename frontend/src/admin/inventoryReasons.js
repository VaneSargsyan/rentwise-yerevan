const reasons = {
  listing_observed: [
    'Հայտարարությունը հայտնաբերվել է',
    'Listing observed',
    'Объявление обнаружено'
  ],

  listing_restored: [
    'Հայտարարությունը վերականգնվել է',
    'Listing restored',
    'Объявление восстановлено'
  ],

  insufficient_restoration_evidence: [
    'Վերականգնման համար անբավարար ապացույցներ',
    'Insufficient restoration evidence',
    'Недостаточно доказательств для восстановления'
  ],

  explicit_temporary_unavailability: [
    'Հաստատված ժամանակավոր անհասանելիություն',
    'Confirmed temporary unavailability',
    'Подтверждённая временная недоступность'
  ],

  explicit_synthetic_removal: [
    'Փորձնական հեռացման հաստատում',
    'Explicit synthetic removal',
    'Подтверждённое тестовое удаление'
  ],

  complete_snapshot_absence: [
    'Բացակայություն ամբողջական դիտարկման ընթացքում',
    'Absent from complete snapshot',
    'Отсутствие в полном снимке данных'
  ],

  partial_snapshot_no_retirement: [
    'Մասնակի դիտարկում․ դուրսգրում չի կատարվում',
    'Partial snapshot — no retirement',
    'Частичный снимок — без списания'
  ],

  failed_snapshot_no_retirement: [
    'Անհաջող դիտարկում․ դուրսգրում չի կատարվում',
    'Failed snapshot — no retirement',
    'Ошибка сбора — без списания'
  ],

  temporary_error_no_retirement: [
    'Ժամանակավոր սխալ․ դուրսգրում չի կատարվում',
    'Temporary error — no retirement',
    'Временная ошибка — без списания'
  ],

  repeated_complete_absence: [
    'Կրկնվող բացակայություն ամբողջական դիտարկումներում',
    'Repeated absence from complete snapshots',
    'Повторное отсутствие в полных снимках'
  ],

  explicit_removal_requires_review: [
    'Հեռացումը պահանջում է ստուգում',
    'Explicit removal requires review',
    'Удаление требует проверки'
  ],

  qualified_absences_and_minimum_age: [
    'Բացակայության և նվազագույն ժամկետի պայմանները բավարարված են',
    'Required absences and minimum age satisfied',
    'Условия отсутствия и минимального срока выполнены'
  ]
}

export function inventoryReason(code, language = 'hy') {
  const index = { hy: 0, en: 1, ru: 2 }[language] ?? 0

  return reasons[code]?.[index] ?? code ?? '—'
}
