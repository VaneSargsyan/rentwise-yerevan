import { analyticsTranslations } from './analyticsTranslations'
import { useState, useEffect } from 'react'
import './analytics.css'
import { valueTierLabel } from '../components/valueTierLabels'
import './listings.css'

const colors = [
  '#0d9488', '#24515e', '#60a5fa',
  '#f59e0b', '#8b5cf6', '#ec4899', '#a7dcd3'
]

export default function Analytics({ language = 'hy' }) {
  const t = analyticsTranslations[language] || analyticsTranslations.hy
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  const [reload, setReload] = useState(0)

  useEffect(() => {
    const controller = new AbortController()

    setData(null)
    setError('')

    async function load() {
      try {
        const response = await fetch('/api/admin/analytics', {
          credentials: 'same-origin',
          cache: 'no-store',
          signal: controller.signal
        })

        if (response.status === 401 || response.status === 403) {
          if (!controller.signal.aborted) setError('forbidden')
          return
        }

        if (!response.ok) throw new Error()

        const result = await response.json()

        if (result.status !== 'available') throw new Error()

        if (!controller.signal.aborted) setData(result)
      } catch {
        if (!controller.signal.aborted) setError('error')
      }
    }

    load()

    return () => controller.abort()
  }, [reload])

  if (error) {
    return (
      <div className="admin-analytics" role="alert">
        <p>{t[error]}</p>
        <button onClick={() => setReload(n => n + 1)}>
          {t.retry}
        </button>
      </div>
    )
  }

  if (!data) {
    return <div role="status">{t.loading}</div>
  }

  const locale = {
    hy: 'hy-AM',
    en: 'en-US',
    ru: 'ru-RU'
  }[language]

  const format = value =>
    !Number.isFinite(value)
      ? '—'
      : new Intl.NumberFormat(locale, {
          maximumFractionDigits: 0
        }).format(value)

  const metrics = [
    ['average', '֏'],
    ['median', '≈'],
    ['minimum', '↓'],
    ['maximum', '↑']
  ]

  const maxAverage = Math.max(
    1,
    ...data.byDistrict.map(item => item.average)
  )

  let offset = 0

  const segments = data.byDistrict.filter(item => item.count > 0).map((item, index) => {
    const segment = {
      ...item,
      offset,
      color: colors[index % colors.length]
    }

    offset += item.percentage
    return segment
  })

  return (
    <div className="admin-analytics">

      <p className="analytics-description">
        {t.description}
      </p>

      <div className="analytics-note">
        WSE.AM · {t.realNote}
        <br />
        {t.total}: {data.total} / {data.total_observations}
      </div>

      <div className="analytics-metrics">
        {metrics.map(([key, icon]) => (
          <article className="analytics-metric" key={key}>
            <span className="analytics-icon">{icon}</span>
            <p>{t[key]}</p>
            <strong>
              {format(data[key])} {t.currency}
            </strong>
          </article>
        ))}
      </div>

      <section className="analytics-panel">
        <h2>{t.districtPrices}</h2>


        <div className="analytics-horizontal-chart">
          {data.byDistrict
            .filter(item => Number.isFinite(item.average))
            .map(item => (
              <div
                className="analytics-horizontal-row"
                key={item.district}
              >
                <div className="analytics-horizontal-label">
                  <span>{t[item.district] || item.district}</span>
                  <small>{item.count} · {t.listings}</small>
                </div>

                <div className="analytics-horizontal-track">
                  <div style={{
                    width: `${item.average / maxAverage * 100}%`
                  }} />
                </div>

                <strong>
                  {format(item.average)} {t.currency}
                </strong>
              </div>
            ))}
        </div>
      </section>


      <section className="analytics-panel">
        <h2>{t.priceIndexes}</h2>

        <p className="analytics-description">
          {t.baseline}: {format(data.index_baseline_amd_per_sqm)} ֏/m²
        </p>

        <div className="listings-table-wrapper">
          <table className="listings-table">
            <thead>
              <tr>
                <th>{t.district}</th>
                <th>N</th>
                <th>{t.medianPerSqm}</th>
                <th>{t.stddev} (AMD)</th>
                <th>{t.index}</th><th>{t.tier}</th>
              </tr>
            </thead>

            <tbody>
              {data.byDistrict.map(item => (
                <tr key={item.district}>
                  <td>{t[item.district] || item.district}</td>
                  <td>{item.count}</td>
                  <td>{
      Number.isFinite(item.median_per_sqm)
        ? `${format(item.median_per_sqm)} ֏`
        : '—'
    }</td>
                  <td>{format(item.stddev)}</td>
                  <td>
                    {item.price_index == null
                      ? t.insufficient
                      : item.price_index.toFixed(2)}
                  </td>
                  <td>
                    <span className={`analytics-tier ${item.value_tier}`}>
                      {valueTierLabel(item.value_tier, language)}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="analytics-panel">
        <h2>{t.mlTitle}</h2>

        <div className="analytics-note">
          {t.bestModel}: {
      data.ml.best_model
        .replaceAll('_', ' ')
        .replace(/\b\w/g, c => c.toUpperCase())
    }
          <br />
          {data.ml.validation} · N = {data.ml.observations}
          <br />
          {t.mlNote}
        </div>

        <div className="listings-table-wrapper">
          <table className="listings-table">
            <thead>
              <tr>
                <th>{t.model}</th>
                <th>MAE (AMD)</th>
                <th>RMSE (AMD)</th>
                <th>R²</th>
              </tr>
            </thead>

            <tbody>
              {data.ml.models.map(item => (
                <tr key={item.name}>
                  <td>{item.name.replaceAll('_', ' ')}</td>
                  <td>{format(item.MAE)}</td>
                  <td>{format(item.RMSE)}</td>
                  <td>{item.R2.toFixed(4)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <div className="analytics-grid">

        <section className="analytics-panel">
          <h2>{t.districtDistribution}</h2>

          <div className="analytics-donut">
            <svg viewBox="0 0 200 200" aria-hidden="true">
              <circle
                cx="100"
                cy="100"
                r="70"
                fill="none"
                stroke="#e1e9ec"
                strokeWidth="28"
              />

              {segments.map(item => (
                <circle
                  key={item.district}
                  cx="100"
                  cy="100"
                  r="70"
                  fill="none"
                  stroke={item.color}
                  strokeWidth="28"
                  pathLength="100"
                  strokeDasharray={
                    `${item.percentage} ${100 - item.percentage}`
                  }
                  strokeDashoffset={-item.offset}
                  transform="rotate(-90 100 100)"
                />
              ))}

              <text
                x="100"
                y="98"
                textAnchor="middle"
                className="analytics-donut-number"
              >
                {data.total}
              </text>

              <text
                x="100"
                y="119"
                textAnchor="middle"
                className="analytics-donut-label"
              >
                {t.listings}
              </text>
            </svg>
          </div>

          <div className="analytics-legend">
            {segments.map(item => (
              <div key={item.district}>
                <svg width="12" height="12" aria-hidden="true">
                  <rect
                    width="12"
                    height="12"
                    rx="3"
                    fill={item.color}
                  />
                </svg>

                <span>{t[item.district] || item.district}</span>

                <strong>
                  {item.count} · {format(item.percentage)}%
                </strong>
              </div>
            ))}
          </div>
        </section>

        <section className="analytics-panel">
          <h2>{t.roomDistribution}</h2>

          <div className="analytics-room-chart">
            {data.byRooms.map(item => (
              <div
                className="analytics-room-item"
                key={item.rooms}
              >
                <div className="analytics-room-label">
                  <span>{t.rooms}: {item.rooms}</span>
                  <strong>
                    {item.count} · {format(item.percentage)}%
                  </strong>
                </div>

                <svg
                  viewBox="0 0 100 4"
                  preserveAspectRatio="none"
                  className="analytics-progress"
                  aria-hidden="true"
                >
                  <rect
                    width="100"
                    height="4"
                    rx="2"
                    fill="#e1e9ec"
                  />

                  <rect
                    width={item.percentage}
                    height="4"
                    rx="2"
                    fill="#0d9488"
                  />
                </svg>
              </div>
            ))}
          </div>
        </section>

      </div>
    </div>
  )
}
