import { LabEvidence, LabNavigation } from './LabEvidence.jsx';
import SyntheticIntervalEstimate from './SyntheticIntervalEstimate.jsx';
import SyntheticWorkflow from './SyntheticWorkflow.jsx';
import SyntheticInventory from './SyntheticInventory.jsx';
import SyntheticReviewQueue from './SyntheticReviewQueue.jsx';
import React, { useEffect, useRef, useState } from 'react';
import SyntheticDistrictStatistics from './SyntheticDistrictStatistics.jsx';
import SyntheticRiskIndicators from './SyntheticRiskIndicators.jsx';
import SyntheticOntologyExplorer from './SyntheticOntologyExplorer.jsx';
import SyntheticCoordinateValuation from './SyntheticCoordinateValuation.jsx';
import { createResearchClient } from '../api/researchClient.js';
import { createEstimateController } from '../research/estimateController.js';
import { fieldAccessibility, useValidationFocus } from '../research/formAccessibility.js';
import { districts, languages, locales, translations } from '../research/translations.js';

const defaultClient = createResearchClient();
const initialForm = { district: 'Արաբկիր', area_sqm: '60', rooms: '2', floor: '0', total_floors: '9' };
const languageNames = { hy: 'Հայերեն', en: 'English', ru: 'Русский' };

export function EstimateResult({ result, language = 'hy' }) {
  const t = translations[language];
  const money = new Intl.NumberFormat(locales[language], { maximumFractionDigits: 2 }).format(result.estimated_monthly_rent_amd);
  return <div className="sr-result">
    <p className="sr-eyebrow">{t.rent}</p>
    <div className="sr-price">{money} <span>{t.currency}</span></div><p className="sr-muted">{t.monthly}</p>
    <details className="sr-provenance"><summary>{t.provenance}</summary>
      <dl className="sr-details">
        <div><dt>{t.model}</dt><dd>{t[result.selected_model]}</dd></div>
        <div><dt>{t.modelVersion}</dt><dd>{result.model_version}</dd></div>
        <div><dt>{t.schemaVersion}</dt><dd>{result.feature_schema_version}</dd></div>
        <div><dt>{t.generator}</dt><dd>{result.training_provenance.generator_version}</dd></div>
        <div><dt>{t.seed}</dt><dd>{new Intl.NumberFormat(locales[language]).format(result.training_provenance.seed)}</dd></div>
      </dl>
      <p className="sr-hint">{t.modelNote}</p>
      <h3>{t.missing}</h3>
      {result.missing_features.length ? <ul>{result.missing_features.map(key => <li key={key}>{t[key]}</li>)}</ul> : <p className="sr-muted">{t.noneMissing}</p>}
      <h3>{t.uncertainty}</h3><p className="sr-muted">{t.uncertaintyUnavailable}</p>
    </details>
  </div>;
}

export default function SyntheticResearch({ client = defaultClient, embedded = false, language: controlledLanguage, onLanguageChange, view, lab = false }) {
  const [localLanguage, setLocalLanguage] = useState(() => {
    if (!lab) return 'hy';
    try {
      const saved = localStorage.getItem('rentwise-language');
      return languages.includes(saved) ? saved : 'hy';
    } catch {
      return 'hy';
    }
  });
  const language = controlledLanguage ?? localLanguage;
  const setLanguage = onLanguageChange ?? setLocalLanguage;
  const Content = embedded ? 'div' : 'main';
  const Heading = embedded ? 'h2' : 'h1';
  const show = id => !view || view === id;
  const showEstimator = show('sr-estimate-title');
  const [form, setForm] = useState(initialForm);
  const [state, setState] = useState({ status: 'idle', result: null, error: null });
  const controller = useRef(null);
  const t = translations[language];
  useValidationFocus(state.error, 'sr-');
  useEffect(() => {
    if (!showEstimator) return undefined;
    const next = createEstimateController(client, setState);
    controller.current = next; next.cancel();
    return () => next.dispose();
  }, [client, showEstimator]);
  useEffect(() => { if (!embedded) { document.documentElement.lang = language; document.title = t.title; } }, [language, t, embedded]);
  useEffect(() => {
    if (lab) {
      try { localStorage.setItem('rentwise-language', language); } catch { /* Optional storage. */ }
    }
  }, [lab, language]);
  function update(key, value) { controller.current?.cancel(); setForm(previous => ({ ...previous, [key]: value })); }
  function submit(event) { event.preventDefault(); controller.current?.submit(form); }
  return <div className="synthetic-research">
    {!embedded && <a className="sr-skip" href="#sr-main">{t.skipToMain}</a>}
    {!embedded && <header className="sr-header"><a className="sr-brand" href="/research-demo/">RentWise<span> · {t.eyebrow}</span></a>
      <div className="sr-languages" role="group" aria-label={t.language}>{languages.map(code =>
        <button key={code} type="button" lang={code} aria-pressed={language === code} onClick={() => setLanguage(code)}>{languageNames[code]}</button>)}</div>
    </header>}
    <Content className="sr-main" id={showEstimator ? 'sr-main' : undefined} tabIndex={-1}>
      {showEstimator && <div id={embedded && view ? 'research-analysis' : undefined} tabIndex={-1}>
      {!view && <>
      <div className="sr-intro">{lab ? <LabNavigation language={language} /> : <><p className="sr-eyebrow">{t.eyebrow}</p><Heading>{t.heading}</Heading><p>{t.intro}</p></>}</div>
      <aside className="sr-warning" aria-labelledby="sr-warning-title"><span aria-hidden="true">!</span><div><h2 id="sr-warning-title">{t.warningTitle}</h2><p>{t.warning}</p></div></aside>
      </>}
      {lab && ['parsing', 'pipeline', 'schedule'].map(kind => <LabEvidence key={kind} kind={kind} language={language} />)}
      {view && <p className="sr-warning sr-section-warning">{t.warning}</p>}
      {!client.configured && <p className="sr-error" role="alert">{t.unavailable}</p>}
      <div className="sr-workspace">
        <section className="sr-card" aria-labelledby="sr-estimate-title"><h2 id="sr-estimate-title" tabIndex={-1}>{t.formTitle}</h2><p className="sr-muted">{t.formNote}</p>
          <form onSubmit={submit} noValidate aria-labelledby="sr-estimate-title" aria-describedby={state.error ? 'sr-estimate-error' : undefined}>
            <div className="sr-field"><label htmlFor="sr-district">{t.district}</label><select id="sr-district" {...fieldAccessibility(state.error,'district',null,'sr-estimate-error')} value={form.district} onChange={event => update('district', event.target.value)}>
              {districts.map(names => <option key={names[0]} value={names[0]}>{names[languages.indexOf(language)]}</option>)}
            </select></div>
            <div className="sr-fields">{[['area_sqm',15,350,'0.1'],['rooms',1,10,'1'],['floor',0,40,'1'],['total_floors',1,40,'1']].map(([key,min,max,step]) =>
              <div className="sr-field" key={key}><label htmlFor={`sr-${key}`}>{t[key]}{key === 'area_sqm' && <span className="sr-optional"> · {t.requiredLabel}</span>}{key !== 'area_sqm' && <span className="sr-optional"> · {t.optional}</span>}</label>
                <input id={`sr-${key}`} type="number" min={min} max={max} step={step} required={key === 'area_sqm'} value={form[key]} inputMode="decimal"
                  {...fieldAccessibility(state.error,key,'sr-optional-note','sr-estimate-error')} onChange={event => update(key, event.target.value)} /></div>)}
            </div>
            <p className="sr-hint" id="sr-optional-note">{t.optionalNote}</p>
            {state.error && <p className="sr-error" id="sr-estimate-error" role="alert">{t[state.error.code] || t.server}{state.error.fields.length > 0 && ` ${state.error.fields.map(key => t[key]).join(', ')}.`}</p>}
            <button className="sr-submit" type="submit" disabled={!client.configured || state.status === 'loading'}>{client.configured && state.status === 'loading' ? t.loading : t.submit}<span aria-hidden="true">↗</span></button>
          </form>
        </section>
        <section className="sr-card sr-output" aria-labelledby="sr-result-title" aria-busy={client.configured && state.status === 'loading'}><h2 id="sr-result-title" tabIndex={-1}>{t.resultTitle}</h2>
          <div aria-live="polite" aria-atomic="true">{client.configured && state.status === 'loading' ? <p className="sr-loading" role="status">{t.loading}</p> : client.configured && state.result ? <EstimateResult result={state.result} language={language} /> : state.error ? <p className="sr-callout">{t.requestFailedState}</p> :
            <div className="sr-empty"><div aria-hidden="true">⌁</div><h3>{t.emptyTitle}</h3><p>{t.emptyText}</p></div>}</div>
          <SyntheticIntervalEstimate key={JSON.stringify(form)} client={client} form={form} language={language} compact={Boolean(view)} />
        </section>
      </div>
      </div>}
      {show('sr-stat-title') && <SyntheticDistrictStatistics client={client} language={language} />}
      {show('sr-risk-title') && <SyntheticRiskIndicators client={client} language={language} />}
      {show('rq-title') && <SyntheticReviewQueue client={client} language={language} />}
      {show('sr-cv-title') && <SyntheticCoordinateValuation client={client} language={language} />}
      {show('sr-ontology-title') && <SyntheticOntologyExplorer client={client} language={language} />}
      {show('iv-title') && <SyntheticInventory client={client} language={language} />}
      {show('wf-title') && <SyntheticWorkflow client={client} language={language} />}
      {!view && <section className="sr-safety"><h2>{t.safetyTitle}</h2><p>{t.safetyCopy}</p><p className="sr-hint">{t.flagNote}</p></section>}
    </Content>{!embedded && <footer className="sr-footer">RentWise · {t.footer}</footer>}
  </div>;
}
