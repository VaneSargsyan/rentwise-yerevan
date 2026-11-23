"""Explicit source aliases; Armenian values are stable canonical identifiers."""

DISTRICTS = dict(zip(
    ("Аван", "Арабкир", "Ачапняк", "Давташен", "Канакер-Зейтун", "Кентрон",
     "Малатия-Себастия", "Нор Норк", "Норк-Мараш", "Нубарашен", "Шенгавит", "Эребуни"),
    ("Ավան", "Արաբկիր", "Աջափնյակ", "Դավթաշեն", "Քանաքեռ-Զեյթուն", "Կենտրոն",
     "Մալաթիա-Սեբաստիա", "Նոր Նորք", "Նորք-Մարաշ", "Նուբարաշեն", "Շենգավիթ", "Էրեբունի")
))


def normalize_district(value):
    if not isinstance(value, str):
        return None
    value = " ".join(value.split())
    return value if value in DISTRICTS.values() else DISTRICTS.get(value)
