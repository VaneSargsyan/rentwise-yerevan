const districts = {
  'Ավան': ['Avan', 'Аван'],
  'Արաբկիր': ['Arabkir', 'Арабкир'],
  'Աջափնյակ': ['Ajapnyak', 'Ачапняк'],
  'Դավթաշեն': ['Davtashen', 'Давташен'],
  'Քանաքեռ-Զեյթուն': ['Kanaker-Zeytun', 'Канакер-Зейтун'],
  'Կենտրոն': ['Kentron', 'Кентрон'],
  'Մալաթիա-Սեբաստիա': ['Malatia-Sebastia', 'Малатия-Себастия'],
  'Նոր Նորք': ['Nor Nork', 'Нор Норк'],
  'Նորք-Մարաշ': ['Nork-Marash', 'Норк-Мараш'],
  'Նուբարաշեն': ['Nubarashen', 'Нубарашен'],
  'Շենգավիթ': ['Shengavit', 'Шенгавит'],
  'Էրեբունի': ['Erebuni', 'Эребуни']
}

export function inventoryDistrict(value, language = 'hy') {
  if (language === 'en') {
    return districts[value]?.[0] ?? value
  }

  if (language === 'ru') {
    return districts[value]?.[1] ?? value
  }

  return value
}
