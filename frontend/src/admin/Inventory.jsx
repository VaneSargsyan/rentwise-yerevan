import { useEffect, useState } from 'react'
import { inventoryApi } from './inventoryApi'
import { inventoryTranslations } from './inventoryTranslations'
import { inventoryReason } from './inventoryReasons'
import { inventoryDistrict } from './inventoryDistricts'
import './inventory.css'

const STATUSES = [
  'unverified',
  'active',
  'temporarily_unavailable',
  'stale_candidate',
  'archived'
]

const PAGE_SIZE = 50

export default function Inventory({ language = 'hy' }) {
  const t = inventoryTranslations[language]
    || inventoryTranslations.hy

  const locale = {
    hy: 'hy-AM',
    en: 'en-US',
    ru: 'ru-RU'
  }[language] || 'hy-AM'

  const [status, setStatus] = useState('')
  const [offset, setOffset] = useState(0)
  const [refresh, setRefresh] = useState(0)

  const [metrics, setMetrics] = useState(null)
  const [metricsError, setMetricsError] = useState(null)

  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  const [selected, setSelected] = useState(null)
  const [detail, setDetail] = useState(null)
  const [detailError, setDetailError] = useState(null)

  const [history, setHistory] = useState(null)
  const [historyOffset, setHistoryOffset] = useState(0)
  const [historyError, setHistoryError] = useState(null)

  const number = value =>
    new Intl.NumberFormat(locale).format(value)

  const date = value =>
    value ? new Date(value).toLocaleString(locale, { timeZone: 'Asia/Yerevan' }) : '—'

  function errorMessage(err) {
    if (err?.status === 401) return t.unauthorized
    if (err?.status === 403) return t.forbidden
    return t.error
  }

  // Global statistics
  useEffect(() => {
    let cancelled = false

    setMetricsError(null)
    setMetrics(null)

    Promise.all(
      ['', ...STATUSES].map(value =>
        inventoryApi.list(value)
      )
    )
      .then(results => {
        if (cancelled) return

        setMetrics(
          Object.fromEntries(
            ['', ...STATUSES].map((key, index) => [
              key,
              results[index].total
            ])
          )
        )
      })
      .catch(err => {
        if (!cancelled) setMetricsError(err)
      })

    return () => { cancelled = true }
  }, [refresh])

  // Filtered listings
  useEffect(() => {
    let cancelled = false

    setLoading(true)
    setError(null)
    setData(null)

    inventoryApi.list(status, offset)
      .then(result => {
        if (!cancelled) setData(result)
      })
      .catch(err => {
        if (!cancelled) setError(err)
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })

    return () => { cancelled = true }
  }, [status, offset, refresh])

  // Selected listing
  useEffect(() => {
    if (!selected) return

    let cancelled = false

    setDetail(null)
    setDetailError(null)

    inventoryApi.detail(selected)
      .then(result => {
        if (!cancelled) setDetail(result.listing)
      })
      .catch(err => {
        if (!cancelled) setDetailError(err)
      })

    return () => { cancelled = true }
  }, [selected, refresh])

  // Listing lifecycle history
  useEffect(() => {
    if (!selected) return

    let cancelled = false

    setHistory(null)
    setHistoryError(null)

    inventoryApi.history(selected, historyOffset)
      .then(result => {
        if (!cancelled) setHistory(result)
      })
      .catch(err => {
        if (!cancelled) setHistoryError(err)
      })

    return () => { cancelled = true }
  }, [selected, historyOffset, refresh])

  function changeFilter(value) {
    setStatus(value)
    setOffset(0)
    setSelected(null)
  }

  function openListing(id) {
    if (selected === id) return

    setDetail(null)
    setHistory(null)
    setDetailError(null)
    setHistoryError(null)
    setHistoryOffset(0)
    setSelected(id)
  }

  function statusBadge(value) {
    return (
      <span className={`inventory-status ${value || 'initial'}`}>
        {value ? t[value] : t.initial}
      </span>
    )
  }

  function pagination(current, total, onChange) {
    return (
      <div className="inventory-pagination">
        <button
          type="button"
          disabled={current === 0}
          onClick={() =>
            onChange(Math.max(0, current - PAGE_SIZE))
          }
        >
          {t.previous}
        </button>

        <span>
          {t.page} {Math.floor(current / PAGE_SIZE) + 1}
        </span>

        <button
          type="button"
          disabled={
            current + PAGE_SIZE >= total ||
            current + PAGE_SIZE > 1000
          }
          onClick={() => onChange(current + PAGE_SIZE)}
        >
          {t.next}
        </button>
      </div>
    )
  }

  return (
    <div className="admin-inventory">

      <header className="inventory-header">
        <div>
          <h2>{t.title}</h2>
          <p>{t.subtitle}</p>
        </div>

        <button
          type="button"
          className="inventory-refresh"
          onClick={() => setRefresh(value => value + 1)}
        >
          ↻ {t.refresh}
        </button>
      </header>

      <div className="inventory-notice">
        <div>
          <strong>WSE.AM · {t.realData}</strong>
          <p>{t.realNotice}</p>
        </div>

        <span>🔒 {t.readOnly}</span>
      </div>

      <div className="inventory-metrics">
        {['', ...STATUSES].map(key => (
          <button
            type="button"
            key={key}
            aria-pressed={status === key}
            className={`inventory-metric ${key || 'total'}`}
            onClick={() => changeFilter(key)}
          >
            <span>{key ? t[key] : t.total}</span>

            <strong>
              {metrics ? number(metrics[key]) : '—'}
            </strong>
          </button>
        ))}
      </div>

      {metricsError && (
        <p className="inventory-error" role="alert">
          {errorMessage(metricsError)}
        </p>
      )}

      <section className="inventory-panel">

        <div className="inventory-toolbar">
          <h3>{t.listings}</h3>

          <select
            aria-label={t.filter}
            value={status}
            onChange={event =>
              changeFilter(event.target.value)
            }
          >
            <option value="">{t.all}</option>

            {STATUSES.map(value => (
              <option key={value} value={value}>
                {t[value]}
              </option>
            ))}
          </select>
        </div>

        {loading && <p>{t.loading}</p>}

        {error && (
          <p className="inventory-error" role="alert">
            {errorMessage(error)}
          </p>
        )}

        {!loading && !error && data && (
          <>
            {data.listings.length === 0 ? (
              <p className="inventory-empty">
                {t.empty}
              </p>
            ) : (
              <div className="inventory-table-wrapper">
                <table className="inventory-table">
                  <thead>
                    <tr>
                      <th>{t.id}</th>
                      <th>{t.district}</th>
                      <th>{t.rent}</th>
                      <th>{t.area}</th>
                      <th>{t.status}</th>
                      <th>{t.lastSeen}</th>
                      <th>{t.details}</th>
                    </tr>
                  </thead>

                  <tbody>
                    {data.listings.map(item => (
                      <tr key={item.id}>
                        <td>#{item.source_listing_id}</td>
                        <td>{inventoryDistrict(item.district, language)}</td>

                        <td>
                          {number(item.asking_amount)}
                          {' '}{item.asking_currency === 'AMD' ? '֏' : '$'}
                        </td>

                        <td>
                          {number(item.area_sqm)}
                          {' '}{t.sqm}
                        </td>

                        <td>{statusBadge(item.status)}</td>

                        <td>{date(item.last_seen_at)}</td>

                        <td>
                          <button
                            type="button"
                            onClick={() =>
                              openListing(item.id)
                            }
                          >
                            {t.details} →
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            {pagination(offset, data.total, setOffset)}
          </>
        )}
      </section>

      {selected && (
        <section className="inventory-panel inventory-detail">

          <div className="inventory-toolbar">
            <h3>{t.details}</h3>

            <button
              type="button"
              onClick={() => setSelected(null)}
            >
              ✕ {t.close}
            </button>
          </div>

          {!detail && !detailError && <p>{t.loading}</p>}

          {detailError && (
            <p className="inventory-error" role="alert">
              {errorMessage(detailError)}
            </p>
          )}

          {detail && (
            <>
              <div className="inventory-detail-grid">
                {[
                  [t.id, detail.id],
                  [t.district, inventoryDistrict(detail.district, language)],
                  [t.rent,
                    `${number(detail.asking_amount)} ${detail.asking_currency === 'AMD' ? '֏' : '$'}`],
                  [t.area,
                    `${number(detail.area_sqm)} ${t.sqm}`],
                  [t.status, statusBadge(detail.status)],
                  [t.createdAt, date(detail.created_at)],
                  [t.updatedAt, date(detail.updated_at)],
                  [t.lastSeen, date(detail.last_seen_at)],
                  [t.revision, detail.revision],
                  [t.reason, detail.last_reason === 'snapshot_imported' ? t.snapshotImported : inventoryReason(detail.last_reason, language)],
                  [t.absenceDates,
                    detail.absence_dates.map(date).join(', ') || '—'],
                  [t.explicitRemoval,
                    detail.explicit_removal ? t.yes : t.no]
                ].map(([label, value]) => (
                  <div key={label}>
                    <small>{label}</small>
                    <strong>{value}</strong>
                  </div>
                ))}
              </div>

              <h3>{t.lifecycle}</h3>

              <div className="inventory-lifecycle">
                {STATUSES.map(value => (
                  <div
                    key={value}
                    className={
                      detail.status === value ? 'current' : ''
                    }
                  >
                    {detail.status === value ? '●' : '○'}
                    {' '}{t[value]}
                  </div>
                ))}
              </div>
            </>
          )}

          <h3>{t.history}</h3>

          {!history && !historyError && <p>{t.loading}</p>}

          {historyError && (
            <p className="inventory-error" role="alert">
              {errorMessage(historyError)}
            </p>
          )}

          {history && (
            <>
              {history.events.length === 0 && (
                <p>{t.noHistory}</p>
              )}

              <div className="inventory-history">
                {history.events.map(event => (
                  <article key={event.id}>

                    <div className="inventory-event-heading">
                      <strong>
                        {t.revision} #{event.revision}
                      </strong>

                      <small>{date(event.occurred_at)}</small>
                    </div>

                    <div className="inventory-transition">
                      {statusBadge(event.previous_status)}
                      <span>→</span>
                      {statusBadge(event.new_status)}
                    </div>

                    <p>{t.reason}: {event.reason === 'snapshot_imported' ? t.snapshotImported : inventoryReason(event.reason, language)}</p>

                    <small>
                      {t.evidence}: {event.evidence_reference}
                    </small>

                    <small>
                      {t.operation}: {event.operation_id}
                    </small>
                  </article>
                ))}
              </div>

              {pagination(
                historyOffset,
                history.total,
                setHistoryOffset
              )}
            </>
          )}
        </section>
      )}
    </div>
  )
}
