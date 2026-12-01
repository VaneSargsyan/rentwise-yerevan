import { useState, useMemo, useEffect } from 'react'
import { listingsTranslations } from './listingsTranslations'
import './listings.css'

const districts = {
  'Կենտրոն': { hy: 'Կենտրոն', en: 'Kentron', ru: 'Кентрон' },
  'Արաբկիր': { hy: 'Արաբկիր', en: 'Arabkir', ru: 'Арабкир' },
  'Դավթաշեն': { hy: 'Դավթաշեն', en: 'Davtashen', ru: 'Давташен' },
  'Աջափնյակ': { hy: 'Աջափնյակ', en: 'Ajapnyak', ru: 'Ачапняк' },
  'Ավան': { hy: 'Ավան', en: 'Avan', ru: 'Аван' },
  'Էրեբունի': { hy: 'Էրեբունի', en: 'Erebuni', ru: 'Эребуни' },
  'Քանաքեռ-Զեյթուն': { hy: 'Քանաքեռ-Զեյթուն', en: 'Kanaker-Zeytun', ru: 'Канакер-Зейтун' },
  'Նոր Նորք': { hy: 'Նոր Նորք', en: 'Nor Nork', ru: 'Нор Норк' },
  'Նորք-Մարաշ': { hy: 'Նորք-Մարաշ', en: 'Nork-Marash', ru: 'Норк-Мараш' },
  'Շենգավիթ': { hy: 'Շենգավիթ', en: 'Shengavit', ru: 'Шенгавит' },
  'Մալաթիա-Սեբաստիա': { hy: 'Մալաթիա-Սեբաստիա', en: 'Malatia-Sebastia', ru: 'Малатия-Себастия' },
  'Նուբարաշեն': { hy: 'Նուբարաշեն', en: 'Nubarashen', ru: 'Нубарашен' }
}

export default function Listings({ language = 'hy' }) {
  const t = listingsTranslations[language] || listingsTranslations.hy

  const [listings, setListings] = useState([])
  const [metadata, setMetadata] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [reload, setReload] = useState(0)

  const [search, setSearch] = useState('')
  const [district, setDistrict] = useState('')
  const [rooms, setRooms] = useState('')
  const [sort, setSort] = useState('default')

  useEffect(() => {
    const controller = new AbortController()

    async function load() {
      setLoading(true)
      setError('')
      setListings([])
      setMetadata(null)

      try {
        const response = await fetch('/api/admin/listings', {
          credentials: 'same-origin',
          cache: 'no-store',
          signal: controller.signal
        })

        if (response.status === 401 || response.status === 403) {
          setError('forbidden')
          return
        }

        if (!response.ok) throw new Error()

        const data = await response.json()

        if (
          data.status !== 'available' ||
          !Array.isArray(data.listings)
        ) throw new Error()

        if (controller.signal.aborted) return

        setMetadata(data)

        setListings(data.listings.map(item => ({
          id: String(item.listing_id),
          district: item.district,
          area: item.area_sqm,
          rooms: item.rooms,
          floor: item.floor,
          totalFloors: item.total_floors,
          rent: item.monthly_rent_amd,
          perSqm: item.amd_per_sqm,
          collected: item.collected_at,
          source: item.source
        })))
      } catch {
        if (!controller.signal.aborted) setError('error')
      } finally {
        if (!controller.signal.aborted) setLoading(false)
      }
    }

    load()

    return () => controller.abort()
  }, [reload])

  const locale = {
    hy: 'hy-AM',
    en: 'en-US',
    ru: 'ru-RU'
  }[language] || 'hy-AM'

  const format = value =>
    value == null ? '—' :
    new Intl.NumberFormat(locale, {
      maximumFractionDigits: 2
    }).format(value)

  const districtName = value =>
    districts[value]?.[language] || value

  const districtOptions = [...new Set(
    listings.map(item => item.district)
  )]

  const roomOptions = [...new Set(
    listings.map(item => item.rooms)
  )].filter(n => n != null).sort((a, b) => a - b)

  const filtered = useMemo(() => {
    const result = listings.filter(item =>
      item.id.toLowerCase().includes(search.trim().toLowerCase()) &&
      (!district || item.district === district) &&
      (!rooms || String(item.rooms) === rooms)
    )

    if (sort === 'asc') result.sort((a, b) => a.rent - b.rent)
    if (sort === 'desc') result.sort((a, b) => b.rent - a.rent)

    return result
  }, [listings, search, district, rooms, sort])

  function reset() {
    setSearch('')
    setDistrict('')
    setRooms('')
    setSort('default')
  }

  function formatDate(value) {
    if (!value) return '—'

    const date = new Date(value)

    if (Number.isNaN(date.getTime())) return '—'

    return date.toLocaleDateString(locale, {
      timeZone: 'Asia/Yerevan'
    })
  }

  if (loading) {
    return <div className="admin-listings" role="status">{t.loading}</div>
  }

  if (error) {
    return (
      <div className="admin-listings" role="alert">
        <p>{t[error]}</p>
        <button onClick={() => setReload(n => n + 1)}>
          {t.retry}
        </button>
      </div>
    )
  }

  return (
    <div className="admin-listings">
      <p className="listings-description">{t.description}</p>

      <div className="listings-note">
        WSE.AM · {t.note}
        <br />
        {t.priceNote}
        <br />
        {t.observations}: {metadata?.total_observations}
        {' · '}
        {t.excluded}: {metadata?.excluded_observations}
      </div>

      <div className="listings-summary">
        <div>
          <span>{t.total}</span>
          <strong>{listings.length}</strong>
        </div>

        <div>
          <span>{t.results}</span>
          <strong>{filtered.length}</strong>
        </div>
      </div>

      <div className="listings-filters">
        <label>
          {t.search}
          <input
            value={search}
            onChange={e => setSearch(e.target.value)}
            placeholder="ID"
          />
        </label>

        <label>
          {t.district}
          <select
            value={district}
            onChange={e => setDistrict(e.target.value)}
          >
            <option value="">{t.allDistricts}</option>
            {districtOptions.map(key => (
              <option key={key} value={key}>
                {districtName(key)}
              </option>
            ))}
          </select>
        </label>

        <label>
          {t.rooms}
          <select
            value={rooms}
            onChange={e => setRooms(e.target.value)}
          >
            <option value="">{t.allRooms}</option>
            {roomOptions.map(n => (
              <option key={n} value={n}>{n}</option>
            ))}
          </select>
        </label>

        <label>
          {t.sort}
          <select
            value={sort}
            onChange={e => setSort(e.target.value)}
          >
            <option value="default">{t.defaultSort}</option>
            <option value="asc">{t.priceAsc}</option>
            <option value="desc">{t.priceDesc}</option>
          </select>
        </label>

        <button type="button" onClick={reset}>
          {t.reset}
        </button>
      </div>

      <div className="listings-table-wrapper">
        <table className="listings-table">
          <thead>
            <tr>
              <th>{t.id}</th>
              <th>{t.district}</th>
              <th>{t.area}</th>
              <th>{t.rooms}</th>
              <th>{t.floor}</th>
              <th>{t.rent}</th>
              <th>{t.perSqm}</th>
              <th>{t.collected}</th>
              <th>{t.availability}</th>
            </tr>
          </thead>

          <tbody>
            {filtered.map(item => (
              <tr key={item.id}>
                <td>{item.id}</td>
                <td>{districtName(item.district)}</td>
                <td>{format(item.area)}</td>
                <td>{item.rooms ?? '—'}</td>
                <td>{item.floor ?? '—'}/{item.totalFloors ?? '—'}</td>
                <td className="listings-price">
                  {format(item.rent)} ֏
                </td>
                <td>{format(item.perSqm)} ֏</td>
                <td>{formatDate(item.collected)}</td>
                <td>
                  <span className="listings-status">
                    {t.unverified}
                  </span>
                </td>
              </tr>
            ))}

            {filtered.length === 0 && (
              <tr>
                <td colSpan={9} className="listings-empty">
                  {t.empty}
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  )
}
