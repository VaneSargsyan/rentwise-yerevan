const labels = {
  hy: {
    premium: "Բարձր արժեքային դաս",
    standard: "Ստանդարտ արժեքային դաս",
    below_baseline: "Բազային արժեքից ցածր",
    low_cost: "Ցածր արժեքային դաս",
    unassessed: "Անբավարար տվյալներ"
  },
  en: {
    premium: "Premium",
    standard: "Standard",
    below_baseline: "Below baseline",
    low_cost: "Low-cost",
    unassessed: "Insufficient data"
  },
  ru: {
    premium: "Высокая ценовая категория",
    standard: "Стандартная ценовая категория",
    below_baseline: "Ниже базового уровня",
    low_cost: "Низкая ценовая категория",
    unassessed: "Недостаточно данных"
  }
};

export function valueTierLabel(tier, language = "hy") {
  const dictionary = labels[language] || labels.hy;

  return dictionary[tier] || dictionary.unassessed;
}
