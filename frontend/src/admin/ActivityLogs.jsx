import { useEffect, useState } from 'react'
import { auditApi } from './auditApi'
import { getAuditTranslations } from './auditTranslations'
import './audit.css'

const ACTIONS = [
  'login_success',
  'logout',
  'admin_created',
  'password_changed',
  'other'
]

const PAGE_SIZE = 50
const MAX_OFFSET = 10000

const LOCALES = {
  hy: 'hy-AM',
  en: 'en-GB',
  ru: 'ru-RU'
}

export default function ActivityLogs({ language = 'hy' }) {
  const t = getAuditTranslations(language)

  const [summary, setSummary] = useState(null)
  const [data, setData] = useState(null)
  const [action, setAction] = useState('')
  const [offset, setOffset] = useState(0)
  const [revision, setRevision] = useState(0)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  useEffect(() => {
    let cancelled = false

    setLoading(true)
    setError(null)
    setSummary(null)
    setData(null)

    Promise.all([
      auditApi.summary(),
      auditApi.list(action, offset)
    ])
      .then(([summaryResult, listResult]) => {
        if (cancelled) return

        setSummary(summaryResult)
        setData(listResult)
      })
      .catch(error => {
        if (cancelled) return

        setError(error.status ?? 500)
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })

    return () => {
      cancelled = true
    }
  }, [action, offset, revision])

  function refresh() {
    setOffset(0)
    setRevision(value => value + 1)
  }

  function formatDate(timestamp) {
    if (!Number.isFinite(timestamp)) return '—'

    const date = new Date(timestamp * 1000)

    if (Number.isNaN(date.getTime())) return '—'

    return new Intl.DateTimeFormat(
      LOCALES[language] ?? LOCALES.hy,
      {
        timeZone: 'Asia/Yerevan',
        year: 'numeric',
        month: '2-digit',
        day: '2-digit',
        hour: '2-digit',
        minute: '2-digit',
        second: '2-digit',
        hour12: false
      }
    ).format(date)
  }

  function errorMessage() {
    if (error === 401) return t.unauthorized
    if (error === 403) return t.forbidden

    return t.error
  }

  function actionLabel(value) {
    return ACTIONS.includes(value)
      ? t[value]
      : t.other
  }

  return (
    <div className="admin-audit">

      <header className="audit-header">
        <div>
          <h2>{t.title}</h2>
          <p>{t.subtitle}</p>
        </div>

        <span className="audit-readonly">
          {t.readOnly}
        </span>
      </header>

      <div className="audit-notice">
        {t.notice}
      </div>

      <div className="audit-metrics">
        <article>
          <span>{t.total}</span>
          <strong>{summary?.total ?? '—'}</strong>
        </article>

        {ACTIONS.map(item => (
          <article key={item}>
            <span>{t[item]}</span>
            <strong>
              {summary?.action_counts?.[item] ?? '—'}
            </strong>
          </article>
        ))}
      </div>

      {summary && (
        <section className="audit-panel">
          <h3>{t.distribution}</h3>

          <div className="audit-distribution">
            {ACTIONS.map(item => {
              const count =
                summary.action_counts[item] ?? 0

              const percent = summary.total
                ? count / summary.total * 100
                : 0

              return (
                <div
                  className="audit-bar-row"
                  key={item}
                >
                  <span>{t[item]}</span>

                  <div className="audit-bar-track">
                    <div
                      className={`audit-bar ${item}`}
                      style={{ width: `${percent}%` }}
                    />
                  </div>

                  <strong>
                    {count} · {percent.toFixed(1)}%
                  </strong>
                </div>
              )
            })}
          </div>
        </section>
      )}

      <section className="audit-panel">
        <h3>{t.logs}</h3>

        <div className="audit-toolbar">
          <label>
            {t.action}

            <select
              value={action}
              onChange={event => {
                setAction(event.target.value)
                setOffset(0)
              }}
            >
              <option value="">
                {t.allActions}
              </option>

              {ACTIONS.map(item => (
                <option key={item} value={item}>
                  {t[item]}
                </option>
              ))}
            </select>
          </label>

          <button
            type="button"
            onClick={refresh}
            disabled={loading}
          >
            ↻ {t.refresh}
          </button>
        </div>

        <p className="audit-timezone">
          {t.timezone}
        </p>

        {loading && (
          <div role="status" className="audit-message">
            {t.loading}
          </div>
        )}

        {error !== null && (
          <div role="alert" className="audit-error">
            {errorMessage()}
          </div>
        )}

        {!loading && error === null && data && (
          <>
            {data.logs.length === 0 ? (
              <div className="audit-message">
                {t.empty}
              </div>
            ) : (
              <div className="audit-table-wrap">
                <table className="audit-table">
                  <thead>
                    <tr>
                      <th>{t.id}</th>
                      <th>{t.username}</th>
                      <th>{t.action}</th>
                      <th>{t.date}</th>
                    </tr>
                  </thead>

                  <tbody>
                    {data.logs.map(item => (
                      <tr key={item.id}>
                        <td>#{item.id}</td>

                        <td>
                          {item.username ?? t.unknownUser}
                        </td>

                        <td>
                          <span
                            className={`audit-action ${
                              ACTIONS.includes(item.action)
                                ? item.action
                                : 'other'
                            }`}
                          >
                            {actionLabel(item.action)}
                          </span>
                        </td>

                        <td>
                          {formatDate(item.created_at)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            <div className="audit-pagination">
              <span>
                {t.records}: {data.total}
              </span>

              <div>
                <button
                  type="button"
                  disabled={offset === 0}
                  onClick={() => setOffset(value =>
                    Math.max(0, value - PAGE_SIZE)
                  )}
                >
                  ‹ {t.previous}
                </button>

                <button
                  type="button"
                  disabled={
                    offset + PAGE_SIZE >= data.total ||
                    offset + PAGE_SIZE > MAX_OFFSET
                  }
                  onClick={() => setOffset(value =>
                    value + PAGE_SIZE
                  )}
                >
                  {t.next} ›
                </button>
              </div>
            </div>
          </>
        )}
      </section>
    </div>
  )
}
