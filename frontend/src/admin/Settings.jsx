import { useEffect, useRef, useState } from 'react'
import { settingsApi } from './settingsApi'
import { getSettingsTranslations } from './settingsTranslations'
import './settings.css'

const LANGUAGES = {
  hy: 'Հայերեն',
  en: 'English',
  ru: 'Русский'
}

const LOCALES = {
  hy: 'hy-AM',
  en: 'en-GB',
  ru: 'ru-RU'
}

function Field({ label, children }) {
  return (
    <div className="settings-field">
      <span>{label}</span>
      <strong>{children}</strong>
    </div>
  )
}

function Panel({ title, children }) {
  return (
    <section className="settings-panel">
      <h3>{title}</h3>
      {children}
    </section>
  )
}

export default function Settings({
  language = 'hy',
  setLanguage,
  onLogout
}) {
  const t = getSettingsTranslations(language)

  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [revision, setRevision] = useState(0)

  const [currentPassword, setCurrentPassword] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')

  const [saving, setSaving] = useState(false)
  const [passwordError, setPasswordError] = useState('')
  const submitting = useRef(false)

  useEffect(() => {
    let cancelled = false

    setLoading(true)
    setError(null)
    setData(null)

    settingsApi.get()
      .then(result => {
        if (!cancelled) setData(result)
      })
      .catch(error => {
        if (!cancelled) setError(error.status ?? 500)
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })

    return () => {
      cancelled = true
    }
  }, [revision])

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

  function clearPasswords() {
    setCurrentPassword('')
    setNewPassword('')
    setConfirmPassword('')
  }

  async function handlePasswordChange(event) {
    event.preventDefault()

    if (submitting.current) return

    setPasswordError('')

    if (!currentPassword || !newPassword || !confirmPassword) {
      setPasswordError('required')
      return
    }

    const length = Array.from(newPassword).length

    if (length < 12 || length > 128) {
      setPasswordError('invalidLength')
      return
    }

    if (newPassword !== confirmPassword) {
      setPasswordError('mismatch')
      return
    }

    if (newPassword === currentPassword) {
      setPasswordError('samePassword')
      return
    }

    submitting.current = true
    setSaving(true)

    try {
      await settingsApi.changePassword(
        currentPassword,
        newPassword
      )

      clearPasswords()

      window.alert(t.passwordSuccess)
      window.location.reload()

    } catch (error) {
      const messages = {
        401: 'incorrectPassword',
        403: 'forbidden',
        422: 'invalidLength',
        429: 'rateLimit'
      }

      setPasswordError(
        messages[error.status] ?? 'error'
      )

      clearPasswords()

    } finally {
      submitting.current = false
      setSaving(false)
    }
  }

  function configurationStatus(configured) {
    return (
      <span className={
        configured
          ? 'settings-status configured'
          : 'settings-status unconfigured'
      }>
        {configured ? t.configured : t.notConfigured}
      </span>
    )
  }

  return (
    <div className="admin-settings">

      <header className="settings-header">
        <div>
          <h2>{t.title}</h2>
          <p>{t.subtitle}</p>
        </div>

        <button
          type="button"
          disabled={loading || saving}
          onClick={() => setRevision(value => value + 1)}
        >
          ↻ {t.refresh}
        </button>
      </header>

      {loading && (
        <div role="status" className="settings-message">
          {t.loading}
        </div>
      )}

      {error !== null && (
        <div role="alert" className="settings-error">
          {error === 401
            ? t.unauthorized
            : error === 403
              ? t.forbidden
              : t.error}
        </div>
      )}

      {data && (
        <>
          <div className="settings-grid">

            <Panel title={t.profile}>
              <div className="settings-profile">
                <div className="settings-avatar">
                  {data.profile.username[0].toUpperCase()}
                </div>

                <div>
                  <h3>{data.profile.username}</h3>
                  <p>
                    {t[data.profile.role]}
                  </p>
                </div>
              </div>

              <Field label={t.userId}>
                #{data.profile.id}
              </Field>

              <Field label={t.username}>
                {data.profile.username}
              </Field>

              <Field label={t.role}>
                {t[data.profile.role]}
              </Field>
            </Panel>

            <Panel title={t.preferences}>
              <label className="settings-label">
                {t.language}

                <select
                  value={language}
                  onChange={event =>
                    setLanguage(event.target.value)
                  }
                >
                  {data.supported_languages.map(code => (
                    <option key={code} value={code}>
                      {LANGUAGES[code] ?? code}
                    </option>
                  ))}
                </select>
              </label>

              <p className="settings-note">
                {t.languageNote}
              </p>

              <Field label={t.defaultLanguage}>
                {LANGUAGES[data.default_language]}
              </Field>

              <Field label={t.timezone}>
                {data.timezone}
              </Field>
            </Panel>

            <Panel title={t.security}>
              <Field label={t.algorithm}>
                {data.security.password_algorithm}
              </Field>

              <Field label={t.passwordPolicy}>
                {data.security.minimum_password_length}
                –
                {data.security.maximum_password_length}
                {' '}{t.characters}
              </Field>

              <Field label={t.localAccess}>
                {data.security.local_access_only
                  ? t.yes : t.no}
              </Field>
            </Panel>

            <Panel title={t.session}>
              <Field label={t.createdAt}>
                {formatDate(data.session.created_at)}
              </Field>

              <Field label={t.expiresAt}>
                {formatDate(data.session.expires_at)}
              </Field>

              <Field label={t.duration}>
                {data.session.duration_seconds / 3600}
                {' '}{t.hours}
              </Field>

              <button
                type="button"
                className="settings-logout"
                onClick={onLogout}
                disabled={saving}
              >
                {t.logout}
              </button>
            </Panel>
          </div>

          <Panel title={t.changePassword}>
            <p className="settings-notice">
              {t.passwordNote}
            </p>

            <form
              className="settings-password-form"
              onSubmit={handlePasswordChange}
            >
              <label className="settings-label">
                {t.currentPassword}

                <input
                  type="password"
                  autoComplete="current-password"
                  value={currentPassword}
                  onChange={event =>
                    setCurrentPassword(event.target.value)
                  }
                  disabled={saving}
                  required
                />
              </label>

              <label className="settings-label">
                {t.newPassword}

                <input
                  type="password"
                  autoComplete="new-password"
                  value={newPassword}
                  onChange={event =>
                    setNewPassword(event.target.value)
                  }
                  disabled={saving}
                  required
                />
              </label>

              <label className="settings-label">
                {t.confirmPassword}

                <input
                  type="password"
                  autoComplete="new-password"
                  value={confirmPassword}
                  onChange={event =>
                    setConfirmPassword(event.target.value)
                  }
                  disabled={saving}
                  required
                />
              </label>

              {passwordError && (
                <div role="alert" className="settings-error">
                  {t[passwordError]}
                </div>
              )}

              <button
                type="submit"
                className="settings-primary"
                disabled={saving}
              >
                {saving ? t.saving : t.save}
              </button>
            </form>
          </Panel>

          <div className="settings-grid">
            <Panel title={t.dataConfiguration}>

              <Field label={t.reviews}>
                {configurationStatus(
                  data.data.review_configured
                )}
              </Field>

              <Field label={t.inventory}>
                {configurationStatus(
                  data.data.inventory_configured
                )}
              </Field>

              <Field label={t.workflow}>
                {configurationStatus(
                  data.data.workflow_configured
                )}
              </Field>

              <p className="settings-note">
                {t.configurationNote}
              </p>
            </Panel>

            <Panel title={t.system}>
              <Field label={t.syntheticMode}>
                {data.data.input_kind === 'synthetic_only'
                  ? t.yes : t.no}
              </Field>

              <Field label={t.operationalAccess}>
                {data.data.operational_authorization
                  ? t.yes : t.no}
              </Field>

              <Field label={t.automation}>
                {t.scheduleDay} · {t.scheduleTime}
              </Field>

              <p className="settings-note">
                {t.scheduleNote}
              </p>

              <span className="settings-status configured">
                {t.readOnly}
              </span>
            </Panel>
          </div>
        </>
      )}
    </div>
  )
}
