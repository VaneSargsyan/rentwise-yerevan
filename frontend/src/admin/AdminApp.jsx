import rentwiseIcon from '../assets/rentwise-icon.svg'
import { useEffect, useState } from 'react'
import { translations } from './translations'
import { adminApi } from './api'
import Listings from './Listings'
import Analytics from './Analytics'
import Reviews from './Reviews'
import Inventory from './Inventory'
import Automation from './Automation'
import ActivityLogs from './ActivityLogs'
import Settings from './Settings'

const sections = [
  ['overview', '▦'],
  ['listings', '▤'],
  ['analytics', '▥'],
  ['reviews', '✓'],
  ['inventory', '▣'],
  ['automation', '↻'],
  ['audit', '◷'],
  ['settings', '⚙']
]

function Brand({ t }) {
  return (
    <div className="admin-brand">
      <img className="admin-brand-icon rentwise-logo-icon" src={rentwiseIcon} alt="" />
      <div>
        <strong>Rent<span>Wise</span></strong>
        <small>YEREVAN · {t.panel}</small>
      </div>
    </div>
  )
}

function LanguageSwitcher({ language, setLanguage }) {
  return (
    <div className="admin-languages">
      {['hy', 'en', 'ru'].map(code => (
        <button
          key={code}
          type="button"
          aria-pressed={language === code}
          className={language === code ? 'active' : ''}
          onClick={() => setLanguage(code)}
        >
          {code === 'hy' ? 'ՀՅ' : code.toUpperCase()}
        </button>
      ))}
    </div>
  )
}

export default function AdminApp() {
  const [language, setLanguage] = useState(() => {
    const saved = localStorage.getItem('rentwise-admin-language')
    return ['hy', 'en', 'ru'].includes(saved) ? saved : 'hy'
  })

  const [user, setUser] = useState(null)
  const [checking, setChecking] = useState(true)
  const [busy, setBusy] = useState(false)
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [section, setSection] = useState('overview')

  const t = translations[language]

  useEffect(() => {
    document.documentElement.lang = language
    localStorage.setItem('rentwise-admin-language', language)
  }, [language])

  useEffect(() => {
    let active = true

    adminApi.me()
      .then(data => {
        if (active) setUser(data)
      })
      .catch(err => {
        if (active && err.status !== 401) setError('error')
      })
      .finally(() => {
        if (active) setChecking(false)
      })

    return () => { active = false }
  }, [])

  useEffect(() => {
    if (!user) return

    async function validateSession() {
      try {
        await adminApi.me()
      } catch (err) {
        if (err.status === 401) {
          setUser(null)
          setSection('overview')
        }
      }
    }

    const timer = setInterval(validateSession, 30000)
    return () => clearInterval(timer)
  }, [user])

  async function login(event) {
    event.preventDefault()
    setBusy(true)
    setError('')

    try {
      const data = await adminApi.login(username, password)
      setUser(data)
      setSection('overview')
    } catch (err) {
      setError(
        err.status === 429 ? 'tooManyAttempts' :
        err.status === 401 ? 'invalidCredentials' : 'error'
      )
    } finally {
      setPassword('')
      setBusy(false)
    }
  }

  async function logout() {
    setBusy(true)
    setError('')

    try {
      await adminApi.logout()
      setUser(null)
      setSection('overview')
    } catch (err) {
      if (err.status === 401) {
        setUser(null)
      } else {
        setError('error')
      }
    } finally {
      setBusy(false)
    }
  }

  const languages = (
    <LanguageSwitcher
      language={language}
      setLanguage={setLanguage}
    />
  )

  if (checking) {
    return (
      <div className="admin-loading">{t.loading}</div>
    )
  }

  if (!user) {
    return (
      <main className="admin-login-page">
        <header className="admin-login-header">
          <Brand t={t} />
          {languages}
        </header>

        <div className="admin-login-card">
          <div className="admin-login-symbol">R</div>

          <h1>{t.loginTitle}</h1>
          <p>{t.loginDescription}</p>

          <form onSubmit={login}>
            <label htmlFor="admin-username">{t.username}</label>
            <input
              id="admin-username"
              value={username}
              onChange={e => setUsername(e.target.value)}
              autoComplete="username"
              minLength={3}
              maxLength={64}
              required
            />

            <label htmlFor="admin-password">{t.password}</label>
            <input
              id="admin-password"
              type="password"
              value={password}
              onChange={e => setPassword(e.target.value)}
              autoComplete="current-password"
              maxLength={128}
              required
            />

            {error && (
              <div className="admin-error" role="alert">
                {t[error]}
              </div>
            )}

            <button
              className="admin-primary"
              disabled={busy}
              type="submit"
            >
              {busy ? t.loading : t.login}
            </button>
          </form>

          <small className="admin-login-note">
            RentWise Yerevan · {t.localMode}
          </small>
        </div>
      </main>
    )
  }

  return (
    <div className="admin-layout">
      <aside className="admin-sidebar">
        <Brand t={t} />

        <nav className="admin-navigation">
          {sections.map(([id, icon]) => (
            <button
              key={id}
              className={section === id ? 'active' : ''}
              aria-current={section === id ? 'page' : undefined}
              onClick={() => setSection(id)}
            >
              <span aria-hidden="true">{icon}</span>
              {t[id]}
            </button>
          ))}
        </nav>

        <div className="admin-sidebar-footer">
          <a href="http://127.0.0.1:8000/">
            ↗ {t.publicSite}
          </a>
          <small>© 2026 RentWise Yerevan</small>
        </div>
      </aside>

      <div className="admin-workspace">
        <header className="admin-topbar">
          <h2>{t[section]}</h2>

          <div className="admin-topbar-actions">
            {languages}

            <div className="admin-user">
              <span className="admin-avatar">
                {user.username[0].toUpperCase()}
              </span>
              <div>
                <strong>{user.username}</strong>
                <small>{user.role === 'admin' ? t.administrator : user.role}</small>
              </div>
            </div>

            <button
              className="admin-logout"
              disabled={busy}
              onClick={logout}
            >
              {t.logout}
            </button>
          </div>
        </header>

        <main className="admin-content">
          {error && (
            <div className="admin-error" role="alert">
              {t[error]}
            </div>
          )}

          {section === 'overview' ? (
            <>
              <div className="admin-heading">
                <h1>{t.welcome}, {user.username}</h1>
                <p>{t.marketOverview}</p>
              </div>

              <div className="admin-metrics">
                {[
                  ['activeListings', '▤'],
                  ['averageRent', '֏'],
                  ['pendingReviews', '✓'],
                  ['archivedListings', '▣']
                ].map(([key, icon]) => (
                  <article className="admin-metric" key={key}>
                    <span className="admin-metric-icon">{icon}</span>
                    <p>{t[key]}</p>
                    <strong>—</strong>
                    <small>{t.pending}</small>
                  </article>
                ))}
              </div>

              <div className="admin-overview-grid">
                <section className="admin-card">
                  <h2>{t.analytics}</h2>
                  <div className="admin-empty">
                    {t.dataPending}
                  </div>
                </section>

                <section className="admin-card">
                  <h2>{t.systemStatus}</h2>

                  <div className="admin-status-row">
                    <span>Authentication API</span>
                    <strong className="admin-status-ok">
                      ● {t.connected}
                    </strong>
                  </div>

                  <div className="admin-status-row">
                    <span>{t.inventory}</span>
                    <span>{t.pending}</span>
                  </div>

                  <div className="admin-status-row">
                    <span>{t.automation}</span>
                    <span>{t.pending}</span>
                  </div>
                </section>
              </div>
            </>
          ) : (
            <section className="admin-card">
              <h1>{t[section]}</h1>
              {section === 'listings' ? (
                <Listings language={language} />
              ) : section === 'analytics' ? (
                <Analytics language={language} />
              ) : section === 'reviews' ? (
                <Reviews language={language} />
              ) : section === 'inventory' ? (
                <Inventory language={language} />
              ) : section === 'automation' ? (
                <Automation language={language} />
              ) : section === 'audit' ? (
                <ActivityLogs language={language} />
              ) : section === 'settings' ? (
                <Settings
                  language={language}
                  setLanguage={setLanguage}
                  onLogout={logout}
                />
              ) : (
                <div className="admin-empty">
                  {t.dataPending}
                </div>
              )}
            </section>
          )}
        </main>
      </div>
    </div>
  )
}
