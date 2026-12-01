import { useEffect, useState } from 'react'
import { reviewsApi } from './reviewsApi'
import { reviewsTranslations } from './reviewsTranslations'
import './reviews.css'

const statuses = [
  'pending',
  'under_review',
  'resolved',
  'dismissed'
]

const transitions = {
  pending: ['under_review', 'dismissed'],
  under_review: ['resolved', 'dismissed'],
  resolved: [],
  dismissed: []
}

const actions = {
  under_review: 'startReview',
  resolved: 'markReviewed',
  dismissed: 'dismiss'
}

const errorKey = error => ({
  401: 'unauthorized',
  403: 'forbidden',
  409: 'conflict',
  422: 'invalid'
}[error.status] || 'error')

export default function Reviews({ language = 'hy' }) {
  const t = reviewsTranslations[language]
    || reviewsTranslations.hy

  const locale = {
    hy: 'hy-AM',
    en: 'en-US',
    ru: 'ru-RU'
  }[language] || 'hy-AM'

  const [reviews, setReviews] = useState([])
  const [total, setTotal] = useState(null)
  const [filter, setFilter] = useState('')
  const [bundle, setBundle] = useState(null)
  const [note, setNote] = useState('')
  const [busy, setBusy] = useState('loading')
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const [reload, setReload] = useState(0)

  const format = value =>
    typeof value === 'number' && Number.isFinite(value)
      ? new Intl.NumberFormat(locale, {
          maximumFractionDigits: 2
        }).format(value)
      : '—'

  const districtName = district =>
    t[district] || district

  function handleError(err) {
    setError(errorKey(err))

    if ([401, 403].includes(err.status)) {
      setReviews([])
      setTotal(null)
      setBundle(null)
    }
  }

  useEffect(() => {
    let active = true

    reviewsApi.list()
      .then(data => {
        if (!active) return

        setReviews(data.reviews)
        setTotal(data.total)
      })
      .catch(err => {
        if (!active) return

        setError(errorKey(err))
        setReviews([])
        setTotal(null)
      })
      .finally(() => {
        if (active) setBusy('')
      })

    return () => {
      active = false
    }
  }, [reload])

  function refresh() {
    setBusy('loading')
    setError('')
    setMessage('')
    setBundle(null)
    setNote('')
    setReviews([])
    setTotal(null)
    setReload(value => value + 1)
  }

  async function openReview(id) {
    setBusy('loading')
    setError('')
    setMessage('')
    setBundle(null)
    setNote('')

    try {
      const data = await reviewsApi.detail(id)
      setBundle(data)
    } catch (err) {
      handleError(err)
    } finally {
      setBusy('')
    }
  }

  async function updateStatus(status) {
    if (!bundle || busy) return

    const review = bundle.review
    const cleanNote = note.trim()

    if (!transitions[review.status]?.includes(status)) {
      return
    }

    if (
      ['resolved', 'dismissed'].includes(status)
      && !cleanNote
    ) {
      setError('noteRequired')
      return
    }

    setBusy('saving')
    setError('')
    setMessage('')

    try {
      const data = await reviewsApi.update(review.id, {
        status,
        expected_revision: review.revision,
        request_id: crypto.randomUUID(),
        note: cleanNote || null
      })

      setBundle(data)

      setReviews(previous =>
        previous.map(item =>
          item.id === data.review.id
            ? data.review
            : item
        )
      )

      setNote('')
      setMessage('saved')
    } catch (err) {
      handleError(err)

      // Reload the record before another update.
      setBundle(null)
    } finally {
      setBusy('')
    }
  }

  const filtered = reviews.filter(
    item => !filter || item.status === filter
  )

  const selected = bundle?.review

  return (
    <div className="admin-reviews">
      <p className="reviews-description">
        {t.description}
      </p>

      <div className="reviews-note">
        WSE.AM · {t.realNote}
        <br />
        {t.warning}
      </div>

      <div className="reviews-metrics">
        <article>
          <span>{t.total}</span>
          <strong>{format(total)}</strong>
        </article>

        {statuses.map(status => (
          <article key={status}>
            <span>{t[status]}</span>
            <strong>
              {total === reviews.length
                ? reviews.filter(
                    item => item.status === status
                  ).length
                : '—'}
            </strong>
          </article>
        ))}
      </div>

      <div className="reviews-toolbar">
        <label>
          {t.status}

          <select
            value={filter}
            disabled={Boolean(busy)}
            onChange={event => setFilter(event.target.value)}
          >
            <option value="">{t.all}</option>

            {statuses.map(status => (
              <option key={status} value={status}>
                {t[status]}
              </option>
            ))}
          </select>
        </label>

        <button
          className="reviews-secondary"
          disabled={Boolean(busy)}
          onClick={refresh}
        >
          ↻ {t.refresh}
        </button>
      </div>

      {error && (
        <div className="reviews-error" role="alert">
          {t[error]}
        </div>
      )}

      {message && (
        <div className="reviews-success" role="status">
          {t[message]}
        </div>
      )}

      {busy && (
        <p role="status">
          {busy === 'saving' ? t.saving : t.loading}
        </p>
      )}

      <div className="reviews-table-wrap">
        <table className="reviews-table">
          <thead>
            <tr>
              <th>{t.listing}</th>
              <th>{t.district}</th>
              <th>{t.rent}</th>
              <th>{t.reason}</th>
              <th>{t.status}</th>
              <th>{t.details}</th>
            </tr>
          </thead>

          <tbody>
            {filtered.map(item => (
              <tr key={item.id}>
                <td>{item.listing_id}</td>

                <td>{districtName(item.district)}</td>

                <td>
                  {format(item.monthly_rent_amd)}
                  {' '}{t.currency}
                </td>

                <td>
                  <span className={
                    `reviews-risk ${item.evidence.classification}`
                  }>
                    {t[item.evidence.classification]}
                  </span>
                </td>

                <td>
                  <span className={`reviews-status ${item.status}`}>
                    {t[item.status]}
                  </span>
                </td>

                <td>
                  <button
                    className="reviews-secondary"
                    disabled={Boolean(busy)}
                    onClick={() => openReview(item.id)}
                  >
                    {t.details}
                  </button>
                </td>
              </tr>
            ))}

            {!busy && !error && filtered.length === 0 && (
              <tr>
                <td colSpan={6} className="reviews-empty">
                  {t.empty}
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      {selected && (
        <section className="reviews-detail">
          <div className="reviews-detail-header">
            <h2>{t.details} · {selected.listing_id}</h2>

            <button
              className="reviews-secondary"
              disabled={Boolean(busy)}
              onClick={() => {
                setBundle(null)
                setNote('')
                setError('')
                setMessage('')
              }}
            >
              {t.close}
            </button>
          </div>

          <div className="reviews-detail-grid">
            {[
              [t.district, districtName(selected.district)],
              [t.rent, `${format(selected.monthly_rent_amd)} ${t.currency}`],
              [t.area, `${format(selected.area_sqm)} m²`],
              [t.perSqm, `${format(selected.monthly_rent_per_sqm_amd)} ${t.currency}`],
              [t.reason, t[selected.evidence.classification]],
              [t.estimatedPrice, `${format(selected.estimated_price_amd)} ${t.currency}`],
              [t.deviation, `${format(selected.deviation_pct)}%`],
              [t.score, format(selected.evidence.score)],
              [t.riskReasons, selected.reason_codes.map(code => t[code] || code).join(', ')],
              [t.referenceCount, format(selected.evidence.reference_count)],
              [t.status, t[selected.status]]
            ].map(([label, value]) => (
              <div key={label}>
                <span>{label}</span>
                <strong>{value}</strong>
              </div>
            ))}
          </div>

          {selected.note && (
            <p className="reviews-saved-note">
              <strong>{t.note}: </strong>
              {selected.note}
            </p>
          )}

          {transitions[selected.status]?.length > 0 && (
            <div className="reviews-editor">
              <label htmlFor="review-note">
                {t.note}
              </label>

              <input
                id="review-note"
                type="text"
                value={note}
                maxLength={500}
                disabled={Boolean(busy)}
                placeholder={t.notePlaceholder}
                onChange={event => setNote(event.target.value)}
              />

              <small>{t.noteHelp}</small>

              <div className="reviews-actions">
                {transitions[selected.status].map(status => (
                  <button
                    key={status}
                    disabled={Boolean(busy)}
                    className={
                      status === 'dismissed'
                        ? 'reviews-danger'
                        : 'reviews-primary'
                    }
                    onClick={() => updateStatus(status)}
                  >
                    {t[actions[status]]}
                  </button>
                ))}
              </div>
            </div>
          )}

          <div className="reviews-history">
            <h2>{t.history}</h2>

            {bundle.history.map(event => (
              <article key={event.id}>
                <div className="reviews-history-heading">
                  <strong>
                    {event.previous_status
                      ? `${t[event.previous_status]} → `
                      : ''}
                    {t[event.new_status]}
                  </strong>

                  <small>
                    {new Date(event.occurred_at)
                      .toLocaleString(locale, { timeZone: 'Asia/Yerevan' })}
                  </small>
                </div>

                <small>
                  {t.actor}: {event.actor_id}
                </small>

                {event.note && <p>{event.note}</p>}
              </article>
            ))}
          </div>
        </section>
      )}
    </div>
  )
}
