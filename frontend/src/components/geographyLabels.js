const names = {
  "Բարեկամություն": [
    "Բարեկամություն", "Barekamutyun", "Барекамутюн"
  ],
  "Մարշալ Բաղրամյան": [
    "Մարշալ Բաղրամյան", "Marshal Baghramyan", "Маршал Баграмян"
  ],
  "Երիտասարդական": [
    "Երիտասարդական", "Yeritasardakan", "Еритасардакан"
  ],
  "Հանրապետության հրապարակ": [
    "Հանրապետության հրապարակ", "Republic Square", "Площадь Республики"
  ],
  "Զորավար Անդրանիկ": [
    "Զորավար Անդրանիկ", "Zoravar Andranik", "Зоравар Андраник"
  ],
  "Սասունցի Դավիթ": [
    "Սասունցի Դավիթ", "Sasuntsi David", "Сасунци Давид"
  ],
  "Գործարանային": [
    "Գործարանային", "Gortsaranayin", "Горцаранаин"
  ],
  "Շենգավիթ": [
    "Շենգավիթ", "Shengavit", "Шенгавит"
  ],
  "Գարեգին Նժդեհի հրապարակ": [
    "Գարեգին Նժդեհի հրապարակ", "Garegin Nzhdeh Square", "Площадь Гарегина Нжде"
  ],
  "Չարբախ": [
    "Չարբախ", "Charbakh", "Чарбах"
  ],
  '"Eurasia" International University': [
    "Եվրասիա միջազգային համալսարան",
    "Eurasia International University",
    "Международный университет Евразия"
  ],
  "American University of Armenia": [
    "Հայաստանի ամերիկյան համալսարան",
    "American University of Armenia",
    "Американский университет Армении"
  ],
  "Armenian National Agrarian University": [
    "Հայաստանի ազգային ագրարային համալսարան",
    "Armenian National Agrarian University",
    "Национальный аграрный университет Армении"
  ],
  "Armenian State Economics University": [
    "Հայաստանի պետական տնտեսագիտական համալսարան",
    "Armenian State Economics University",
    "Армянский государственный экономический университет"
  ],
  "Armenian State Pedagogical University after Khachatur Abovyan": [
    "Խաչատուր Աբովյանի անվան հայկական պետական մանկավարժական համալսարան",
    "Armenian State Pedagogical University",
    "Армянский государственный педагогический университет имени Хачатура Абовяна"
  ],
  "French University in Armenia": [
    "Հայաստանում ֆրանսիական համալսարան",
    "French University in Armenia",
    "Французский университет в Армении"
  ],
  "Hrachya Acharyan University": [
    "Հրաչյա Աճառյանի անվան համալսարան",
    "Hrachya Acharyan University",
    "Университет имени Грачья Ачаряна"
  ],
  "Komitas State Conservatory of Yerevan": [
    "Կոմիտասի անվան Երևանի պետական կոնսերվատորիա",
    "Komitas State Conservatory of Yerevan",
    "Ереванская государственная консерватория имени Комитаса"
  ],
  "Mkhitar Gosh Armenian-Russian International University": [
    "Մխիթար Գոշ հայ-ռուսական միջազգային համալսարան",
    "Mkhitar Gosh Armenian-Russian International University",
    "Армяно-российский международный университет Мхитар Гош"
  ],
  "National Polytechnic University of Armenia": [
    "Հայաստանի ազգային պոլիտեխնիկական համալսարան",
    "National Polytechnic University of Armenia",
    "Национальный политехнический университет Армении"
  ],
  "Northern University": [
    "Հյուսիսային համալսարան",
    "Northern University",
    "Северный университет"
  ],
  "Plekhanov Russian University of Economics": [
    "Պլեխանովի անվան Ռուսաստանի տնտեսագիտական համալսարան",
    "Plekhanov Russian University of Economics",
    "Российский экономический университет имени Плеханова"
  ],
  "Russian State University of Tourism and Service": [
    "Ռուսաստանի զբոսաշրջության և սպասարկման պետական համալսարան",
    "Russian State University of Tourism and Service",
    "Российский государственный университет туризма и сервиса"
  ],
  "Russian-Armenian State University": [
    "Հայ-ռուսական համալսարան",
    "Russian-Armenian State University",
    "Российско-Армянский университет"
  ],
  "University of International Economic Relations": [
    "Միջազգային տնտեսական հարաբերությունների համալսարան",
    "University of International Economic Relations",
    "Университет международных экономических отношений"
  ],
  "University of Traditional Medicine": [
    "Ավանդական բժշկության համալսարան",
    "University of Traditional Medicine",
    "Университет традиционной медицины"
  ],
  "Yerevan Agricultural University": [
    "Երևանի գյուղատնտեսական համալսարան",
    "Yerevan Agricultural University",
    "Ереванский сельскохозяйственный университет"
  ],
  "Yerevan Branch of Lomonosov Moscow State University": [
    "Լոմոնոսովի անվան ՄՊՀ Երևանի մասնաճյուղ",
    "Yerevan Branch of Lomonosov Moscow State University",
    "Ереванский филиал МГУ имени Ломоносова"
  ],
  "Yerevan State Institute of Theatre and Cinematography": [
    "Երևանի թատրոնի և կինոյի պետական ինստիտուտ",
    "Yerevan State Institute of Theatre and Cinematography",
    "Ереванский государственный институт театра и кино"
  ],
  "Yerevan State Medical University": [
    "Երևանի պետական բժշկական համալսարան",
    "Yerevan State Medical University",
    "Ереванский государственный медицинский университет"
  ],
  "Yerevan State University": [
    "Երևանի պետական համալսարան",
    "Yerevan State University",
    "Ереванский государственный университет"
  ],
  "Yerevan branch of Ternopl National Economic University": [
    "Տերնոպոլի ազգային տնտեսագիտական համալսարանի Երևանի մասնաճյուղ",
    "Yerevan Branch of Ternopil National Economic University",
    "Ереванский филиал Тернопольского национального экономического университета"
  ],
  "Ճարտարապետության և շինարարության Հայաստանի ազգային համալսարան": [
    "Ճարտարապետության և շինարարության Հայաստանի ազգային համալսարան",
    "National University of Architecture and Construction of Armenia",
    "Национальный университет архитектуры и строительства Армении"
  ],
  "Republic Square": [
    "Հանրապետության հրապարակ",
    "Republic Square",
    "Площадь Республики"
  ]
};

export function geographyLabel(name, language = "hy") {
  if (!name) return "—";

  const index = { hy: 0, en: 1, ru: 2 }[language] ?? 0;

  return Object.prototype.hasOwnProperty.call(names, name)
    ? names[name][index]
    : name;
}
