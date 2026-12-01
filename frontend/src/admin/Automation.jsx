import { useEffect, useState } from 'react'
import { automationApi } from './automationApi'
import { getAutomationTranslations } from './automationTranslations'
import './automation.css'

const STATUSES = [
  'started',
  'succeeded',
  'failed',
  'interrupted'
]

const METRICS = [
  ['processed', 'processed_observations'],
  ['duplicates', 'duplicate_observations'],
  ['created', 'created_inventory'],
  ['updated', 'updated_inventory'],
  ['stale', 'stale_listings'],
  ['archived', 'archived_listings'],
  ['restored', 'restored_listings']
]

const PAGE_SIZE = 50

const LOCALES = {
  hy: 'hy-AM',
  en: 'en-GB',
  ru: 'ru-RU'
}

function formatDate(value, language) {
  if (!value) return '—'

  const date = new Date(value)

  if (Number.isNaN(date.getTime())) return '—'

  return new Intl.DateTimeFormat(
    LOCALES[language] || 'hy-AM',
    {
      timeZone: 'Asia/Yerevan',
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
      hour12: false
    }
  ).format(date)
}

function Status({ value, t }) {
  return (
    <span className={`automation-status automation-status-${value}`}>
      {t[value] || '—'}
    </span>
  )
}

function Field({ label, children }) {
  return (
    <div className="automation-field">
      <span>{label}</span>
      <strong>{children ?? '—'}</strong>
    </div>
  )
}

export default function Automation({
  language,
  lang
}) {
  const locale = language || lang || 'hy'
  const t = getAutomationTranslations(locale)

  const [summary, setSummary] = useState(null)
  const [list, setList] = useState(null)
  const [detail, setDetail] = useState(null)

  const [status, setStatus] = useState('')
  const [offset, setOffset] = useState(0)
  const [selected, setSelected] = useState(null)
  const [refresh, setRefresh] = useState(0)

  const [summaryLoading, setSummaryLoading] = useState(true)
  const [listLoading, setListLoading] = useState(true)
  const [detailLoading, setDetailLoading] = useState(false)

  const [summaryError, setSummaryError] = useState(false)
  const [listError, setListError] = useState(false)
  const [detailError, setDetailError] = useState(false)

  useEffect(() => {
    let cancelled = false

    setSummary(null)
    setSummaryLoading(true)
    setSummaryError(false)

    automationApi.summary()
      .then(data => {
        if (!cancelled) setSummary(data)
      })
      .catch(() => {
        if (!cancelled) setSummaryError(true)
      })
      .finally(() => {
        if (!cancelled) setSummaryLoading(false)
      })

    return () => {
      cancelled = true
    }
  }, [refresh])

  useEffect(() => {
    let cancelled = false

    setList(null)
    setListLoading(true)
    setListError(false)

    automationApi.list(status, offset)
      .then(data => {
        if (!cancelled) setList(data)
      })
      .catch(() => {
        if (!cancelled) setListError(true)
      })
      .finally(() => {
        if (!cancelled) setListLoading(false)
      })

    return () => {
      cancelled = true
    }
  }, [status, offset, refresh])

  useEffect(() => {
    let cancelled = false

    setDetail(null)
    setDetailError(false)

    if (!selected) {
      setDetailLoading(false)
      return
    }

    setDetailLoading(true)

    automationApi.detail(selected)
      .then(data => {
        if (!cancelled) setDetail(data.attempt)
      })
      .catch(() => {
        if (!cancelled) setDetailError(true)
      })
      .finally(() => {
        if (!cancelled) setDetailLoading(false)
      })

    return () => {
      cancelled = true
    }
  }, [selected, refresh])

  function changeFilter(value) {
    if (value === status) return

    setSelected(null)
    setList(null)
    setListLoading(true)
    setOffset(0)
    setStatus(value)
  }

  function changePage(value) {
    setSelected(null)
    setList(null)
    setListLoading(true)
    setOffset(value)
  }

  function refreshData() {
    setSummary(null)
    setList(null)
    setDetail(null)
    setSummaryLoading(true)
    setListLoading(true)
    setSelected(null)
    setOffset(0)
    setRefresh(value => value + 1)
  }

  const counts = summary?.counts || {}

  return (
    <section className="admin-automation">

      <header className="automation-header">
        <div>
          <h2>{t.title}</h2>
          <p>{t.subtitle}</p>
        </div>

        <button
          type="button"
          onClick={refreshData}
          disabled={summaryLoading || listLoading}
        >
          ↻ {t.refresh}
        </button>
      </header>

      <div className="automation-notice">
        <strong>WSE.AM · {t.readOnly}</strong>
        <p>{t.realNotice}</p>
      </div>

      {summaryError && (
        <p className="automation-error" role="alert">
          {t.error}
        </p>
      )}

      <div className="automation-metrics">
        <div className="automation-card automation-total">
          <span>{t.total}</span>
          <strong>{summary?.total ?? '—'}</strong>
        </div>

        {STATUSES.map(value => (
          <div
            key={value}
            className={`automation-card automation-${value}`}
          >
            <span>{t[value]}</span>
            <strong>{counts[value] ?? '—'}</strong>
          </div>
        ))}
      </div>

      <div className="automation-schedule">
        <div>
          <h3>{t.schedule}</h3>
          <strong>
            {t.scheduleDay} · {summary?.schedule?.time || '—'}
          </strong>
          <p>{t.timezone} · Asia/Yerevan</p>
        </div>


        <div>
          <p>{t.nextRun}: {formatDate(summary?.schedule?.next_run, locale)}</p>
          <p>{t.schedulerStatus}: {summary ? (summary.scheduler_activated ? t.enabled : t.disabled) : '—'}</p>
          <p>{t.authority}: {summary ? (summary.authorization?.evidence_verified ? t.verified : t.unverified) : '—'}</p>
        </div>

      </div>

      <section className="automation-panel">
        <div className="automation-panel-header">
          <h3>{t.attempts}</h3>

          <select
            aria-label={t.status}
            value={status}
            onChange={event => changeFilter(event.target.value)}
          >
            <option value="">{t.allStatuses}</option>

            {STATUSES.map(value => (
              <option key={value} value={value}>
                {t[value]}
              </option>
            ))}
          </select>
        </div>

        {listLoading ? (
          <p role="status">{t.loading}</p>
        ) : listError ? (
          <p className="automation-error" role="alert">
            {t.error}
          </p>
        ) : !list?.attempts.length ? (
          <p className="automation-empty">{t.empty}</p>
        ) : (
          <div className="automation-table-wrapper">
            <table>
              <thead>
                <tr>
                  <th>{t.period}</th>
                  <th>{t.source}</th>
                  <th>{t.status}</th>
                  <th>{t.startedAt}</th>
                  <th>{t.finishedAt}</th>
                  <th>{t.details}</th>
                </tr>
              </thead>

              <tbody>
                {list.attempts.map(attempt => (
                  <tr key={attempt.id}>
                    <td>{attempt.period_id}</td>
                    <td>WSE.AM</td>
                    <td>
                      <Status value={attempt.status} t={t} />
                    </td>
                    <td>{formatDate(attempt.started_at, locale)}</td>
                    <td>{formatDate(attempt.finished_at, locale)}</td>
                    <td>
                      <button
                        type="button"
                        aria-pressed={selected === attempt.id}
                        onClick={() => {
                          if (selected !== attempt.id) {
                            setDetail(null)
                            setDetailError(false)
                            setDetailLoading(true)
                            setSelected(attempt.id)
                          }
                        }}
                      >
                        {t.details}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {list && !listError && (
          <div className="automation-pagination">
            <button
              type="button"
              disabled={offset === 0}
              onClick={() => changePage(offset - PAGE_SIZE)}
            >
              ‹ {t.previous}
            </button>

            <span>
              {list.total ? offset + 1 : 0}–
              {Math.min(offset + PAGE_SIZE, list.total)}
              {' / '}{list.total}
            </span>

            <button
              type="button"
              disabled={
                offset + PAGE_SIZE >= list.total ||
                offset + PAGE_SIZE > 1000
              }
              onClick={() => changePage(offset + PAGE_SIZE)}
            >
              {t.next} ›
            </button>
          </div>
        )}
      </section>

      {selected && (
        <section className="automation-panel">
          <div className="automation-panel-header">
            <h3>{t.details}</h3>

            <button
              type="button"
              onClick={() => {
                setSelected(null)
                setDetail(null)
              }}
            >
              {t.close} ×
            </button>
          </div>

          {detailLoading ? (
            <p role="status">{t.loading}</p>
          ) : detailError ? (
            <p className="automation-error" role="alert">
              {t.error}
            </p>
          ) : detail && detail.id === selected ? (
            <>
              <div className="automation-details">
                <Field label={t.attemptId}>{detail.id}</Field>

                <Field label={t.period}>{detail.period_id}</Field>

                <Field label={t.status}>
                  <Status value={detail.status} t={t} />
                </Field>

                <Field label={t.source}>
                  WSE.AM
                </Field>

                <Field label={t.startedAt}>
                  {formatDate(detail.started_at, locale)}
                </Field>

                <Field label={t.finishedAt}>
                  {formatDate(detail.finished_at, locale)}
                </Field>









                <Field label={t.errorCategory}>
                  {detail.error_category
                    ? t[detail.error_category] || detail.error_category
                    : '—'}
                </Field>
              </div>

              <h3>{t.executionSummary}</h3>

              {detail.summary ? (
                <>
                  <div className="automation-results">
                    {METRICS.map(([label, key]) => (
                      <div className="automation-card" key={key}>
                        <span>{t[label]}</span>
                        <strong>{detail.summary[key] ?? '—'}</strong>
                      </div>
                    ))}
                  </div>

                  <div className="automation-details">
                    <Field label={t.sourceOutcome}>
                      {t[detail.summary.coverage] || '—'}
                    </Field>

                    <Field label={t.reused}>
                      {detail.summary.replayed
                        ? t.yes : t.no}
                    </Field>
                  </div>
                </>
              ) : (
                <p>{t.noSummary}</p>
              )}
            </>
          ) : null}
        </section>
      )}

    </section>
  )
}
