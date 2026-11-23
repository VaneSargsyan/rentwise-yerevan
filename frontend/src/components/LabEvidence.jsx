import React, { useEffect, useState } from 'react';
import { validLabEvidence } from '../api/labEvidenceAdapter.js';
import { transportConfigured } from '../api/researchClient.js';
import { locales, translations } from '../research/translations.js';

const copy = {
  hy: {
    navigation: 'Ցուցադրման բաժիններ', home: 'RentWise հարթակ', intro: 'Ուսումնական աշխատավայր · միայն սինթետիկ տվյալներ և տեղային գրանցամատյաններ։',
    parsing: 'Հայտարարությունների վերլուծում', pipeline: 'Pandas և Scikit-Learn', schedule: 'Շաբաթական ժամանակացույց',
    load: 'Բեռնել արդյունքները', unavailable: 'Այս ծառայությունը հասանելի չէ։', empty: 'Գրանցված հաջող գործարկում չկա։',
    scheduleNote: 'Սինթետիկ cron-ի օրինակ։ Սերվերը տեղադրված ժամանակացույց չի վերահսկում։ Իրական հավաքագրումը լաբորատորիայում անջատված է։',
    next: 'Հաջորդ գործարկում', last: 'Վերջին հաջող գործարկում', technical: 'Տեխնիկական մանրամասներ',
    counts: ['Գտնված', 'Ընդունված', 'Մերժված', 'Պահպանված'], methods: 'Ուսուցում և ստուգում՝ ըստ գույքի խմբերի։ Արդյունքները սինթետիկ են։',
  },
  en: {
    navigation: 'Demonstration modules', home: 'RentWise platform', intro: 'Academic workspace using synthetic fixtures and local demonstration journals.',
    parsing: 'Listing parsing', pipeline: 'Pandas and Scikit-Learn pipeline', schedule: 'Weekly scheduling',
    load: 'Load evidence', unavailable: 'This service is unavailable.', empty: 'No successful run is recorded.',
    scheduleNote: 'Synthetic cron example. The server does not inspect installed schedules. Live collection is disabled in the Lab.',
    next: 'Next scheduled run', last: 'Last successful run', technical: 'Technical details',
    counts: ['Discovered', 'Accepted', 'Quarantined', 'Imported'], methods: 'Training and evaluation are split by property group. All metrics describe synthetic examples.',
  },
  ru: {
    navigation: 'Разделы демонстрации', home: 'Платформа RentWise', intro: 'Учебная среда с синтетическими примерами и локальными журналами.',
    parsing: 'Разбор объявлений', pipeline: 'Пайплайн Pandas и Scikit-Learn', schedule: 'Еженедельное расписание',
    load: 'Загрузить результаты', unavailable: 'Сервис недоступен.', empty: 'Успешных запусков нет.',
    scheduleNote: 'Пример cron для синтетических данных. Сервер не проверяет установленное расписание. Реальный сбор в лаборатории отключён.',
    next: 'Следующий запуск', last: 'Последний успешный запуск', technical: 'Технические подробности',
    counts: ['Найдено', 'Принято', 'В карантине', 'Импортировано'], methods: 'Обучение и оценка разделены по группам объектов. Метрики относятся к синтетическим примерам.',
  },
};

const links = [
  ['lab-parsing', 'parsing'], ['sr-stat-title', 'statsTitle'], ['sr-risk-title', 'riTitle'],
  ['sr-ontology-title', 'oeTitle'], ['lab-schedule', 'schedule'], ['wf-title', 'wfTitle'],
  ['iv-title', 'ivTitle'], ['rq-title', 'rqTitle'], ['lab-pipeline', 'pipeline'],
  ['sr-estimate-title', 'formTitle'], ['sr-cv-title', 'cvTitle'],
];

export function LabNavigation({ language }) {
  const c = copy[language];
  const t = translations[language];
  return <>
    <h1>RentWise Lab</h1><p>{c.intro}</p>
    <nav className="sr-lab-navigation" aria-label={c.navigation}>
      <a href="/">{c.home}</a>
      {links.map(([id, label]) => <a key={id} href={`#${id}`}>{c[label] ?? t[label]}</a>)}
    </nav>
  </>;
}

function EvidenceBody({ data, kind, language }) {
  const c = copy[language], t = translations[language];
  const number = new Intl.NumberFormat(locales[language], { maximumFractionDigits: 3 });
  const format = value => value == null ? '—' : number.format(value);
  if (kind === 'parsing') return <>
    <dl className="sr-details">{['discovered', 'accepted', 'quarantined', 'imported'].map((key, i) =>
      <div key={key}><dt>{c.counts[i]}</dt><dd>{format(data[key])}</dd></div>)}</dl>
    <details className="sr-provenance"><summary>{c.technical}</summary>
      {data.examples.map((example, i) => <article key={i} className="sr-lab-example">
        <p lang="ru">{example.title}</p><p lang="ru">{example.heading}</p>
        <p>{example.status === 'accepted'
          ? `${c.counts[1]} · ${example.area_sqm} m² · ${example.asking_amount} AMD`
          : `${c.counts[2]} · ${example.reason}`}</p>
      </article>)}
    </details>
  </>;
  if (kind === 'schedule') return <>
    <p>{c.scheduleNote}</p>
    <dl className="sr-details">
      <div><dt>cron · {data.cron_timezone}</dt><dd><code>{data.cron_example}</code></dd></div>
      <div><dt>{c.next}</dt><dd>—</dd></div>
      <div><dt>{c.last}</dt><dd>{data.last_success
        ? <time dateTime={data.last_success.at}>{new Date(data.last_success.at).toLocaleString(locales[language])}</time>
        : data.journal_status === 'unavailable' ? c.unavailable : c.empty}</dd></div>
    </dl>
    <a href="#wf-title">{t.wfTitle}</a>
  </>;
  return <>
    <p>{c.methods}</p>
    <dl className="sr-details">
      <div><dt>{t.model}</dt><dd>{t[data.selected_model] ?? data.selected_model}</dd></div>
      <div><dt>{t.modelVersion}</dt><dd>{data.model_version}</dd></div>
      <div><dt>Pandas / scikit-learn</dt><dd>{data.versions.pandas} / {data.versions.sklearn}</dd></div>
    </dl>
    <div className="sr-lab-table" role="region" aria-label={c.pipeline} tabIndex={0}>
      <table><thead><tr>{[t.model, 'MAE (AMD)', 'RMSE (AMD)', 'R²'].map(key => <th key={key} scope="col">{key}</th>)}</tr></thead>
        <tbody>{Object.entries(data.test_metrics).map(([model, metrics]) => <tr key={model}>
          <th scope="row">{t[model] ?? model}</th><td>{format(metrics.mae_amd)}</td>
          <td>{format(metrics.rmse_amd)}</td><td>{format(metrics.r2)}</td>
        </tr>)}</tbody>
      </table>
    </div>
    <details className="sr-provenance"><summary>{c.technical}</summary>
      <pre>{JSON.stringify({ input: data.input_count, eligible: data.eligible_count, features: data.features,
        exclusions: data.exclusions, preprocessing: data.preprocessing, evaluation: data.evaluation,
        split: data.split, limitations: data.limitations }, null, 2)}</pre>
    </details>
  </>;
}

export function LabEvidence({ kind, language }) {
  const c = copy[language], t = translations[language];
  const [request, setRequest] = useState(0);
  const [result, setResult] = useState(null);
  useEffect(() => {
    if (!request || !transportConfigured) return undefined;
    const controller = new AbortController();
    fetch(`/api/research/synthetic/lab/${kind}`, { signal: controller.signal,
      credentials: 'omit', mode: 'same-origin', redirect: 'error' })
      .then(response => { if (!response.ok) throw new Error(); return response.json(); })
      .then(data => {
        if (!validLabEvidence(kind, data)) throw new Error();
        if (!controller.signal.aborted) setResult({ request, data });
      }).catch(() => {
        if (!controller.signal.aborted) setResult({ request, error: true });
      });
    return () => controller.abort();
  }, [kind, request]);
  const loading = transportConfigured && request > 0 && result?.request !== request;
  return <section className="sr-card sr-lab-evidence" aria-labelledby={`lab-${kind}`} aria-busy={loading}>
    <h2 id={`lab-${kind}`} tabIndex={-1}>{c[kind]}</h2>
    <button type="button" className="sr-stat-retry" disabled={loading || !transportConfigured}
      onClick={() => setRequest(value => value + 1)}>{c.load}</button>
    {!transportConfigured && <p role="status">{c.unavailable}</p>}
    {loading && <p role="status">{t.statsLoading}</p>}
    {!loading && result?.error && <p role="alert">{c.unavailable}</p>}
    {!loading && result?.data && <EvidenceBody data={result.data} kind={kind} language={language} />}
  </section>;
}
