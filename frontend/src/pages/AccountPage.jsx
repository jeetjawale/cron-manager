import { useState, useEffect } from 'react'
import { useAuth } from '../context/useAuth'
import {
  changePassword,
  createApiKey,
  getApiKeys,
  getNotificationSettings,
  getSessions,
  revokeApiKey,
  revokeSession,
  updateNotificationSettings,
} from '../api'
import { EmptyState } from "../components/AppUI";
import { formatLocalDateTime } from "../lib/time";

export default function AccountPage() {
  const { user, role, logout } = useAuth()

  const [form, setForm]       = useState({ email: '', telegram_chat_id: '' })
  const [loading, setLoading] = useState(true)
  const [saving, setSaving]   = useState(false)
  const [result, setResult]   = useState(null) // { ok, msg }
  const [passwordForm, setPasswordForm] = useState({ current_password: '', new_password: '' })
  const [apiKeys, setApiKeys] = useState([])
  const [sessions, setSessions] = useState([])
  const [newApiKey, setNewApiKey] = useState('')
  const [apiKeyName, setApiKeyName] = useState('')

  useEffect(() => {
    Promise.all([getNotificationSettings(), getApiKeys(), getSessions()])
      .then(([settingsRes, keysRes, sessionsRes]) => {
        setForm({ email: settingsRes.data.email || '', telegram_chat_id: settingsRes.data.telegram_chat_id || '' })
        setApiKeys(keysRes.data || [])
        setSessions(sessionsRes.data || [])
      })
      .catch(() => setResult({ ok: false, msg: 'Failed to load settings' }))
      .finally(() => setLoading(false))
  }, [])

  const handleSave = async () => {
    setSaving(true)
    setResult(null)
    try {
      await updateNotificationSettings(form)
      setResult({ ok: true, msg: 'Notification settings saved' })
    } catch (e) {
      setResult({ ok: false, msg: e.response?.data?.error || 'Failed to save' })
    }
    setSaving(false)
  }

  const reloadSecurity = async () => {
    const [keysRes, sessionsRes] = await Promise.all([getApiKeys(), getSessions()])
    setApiKeys(keysRes.data || [])
    setSessions(sessionsRes.data || [])
  }

  const handlePasswordChange = async () => {
    try {
      const response = await changePassword(passwordForm)
      setPasswordForm({ current_password: '', new_password: '' })
      if (response.data?.reauth_required) {
        alert('Password updated. Please sign in again.')
        await logout()
        return
      }
      setResult({ ok: true, msg: 'Password updated' })
    } catch (e) {
      setResult({ ok: false, msg: e.response?.data?.error || 'Failed to update password' })
    }
  }

  const handleCreateApiKey = async () => {
    try {
      const r = await createApiKey({ name: apiKeyName || 'CLI key' })
      setNewApiKey(r.data.api_key || '')
      setApiKeyName('')
      await reloadSecurity()
    } catch (e) {
      setResult({ ok: false, msg: e.response?.data?.error || 'Failed to create API key' })
    }
  }

  const inputStyle = {
    width: '100%',
    padding: '8px 11px',
    borderRadius: 'var(--r-sm)',
    border: '1px solid var(--border)',
    background: 'var(--elevated)',
    color: 'var(--t1)',
    fontSize: 13,
    outline: 'none',
    boxSizing: 'border-box',
  }

  const labelStyle = {
    fontSize: 12,
    fontWeight: 500,
    color: 'var(--t2)',
    marginBottom: 6,
    display: 'block',
  }

  return (
    <div className="page-stack">
      <div className="hero-panel a-up">
        <div className="page-header" style={{ marginBottom: 0 }}>
          <div>
            <h1 className="page-title">Account</h1>
            <p className="page-subtitle">
              Manage your personal notification channels, security posture, API keys,
              and active sessions.
            </p>
          </div>
        </div>
      </div>

      <div className="card section-card a-up d1 account-info-card">
        <div style={{
          width: 40, height: 40, borderRadius: '50%',
          background: 'var(--accent-dim)',
          display: 'flex', alignItems: 'center', justifyContent: 'center',
          fontSize: 16, fontWeight: 700, color: 'var(--accent-lt)',
          flexShrink: 0,
        }}>
          {user?.[0]?.toUpperCase()}
        </div>
        <div>
          <p style={{ fontWeight: 600, fontSize: 14 }}>{user}</p>
          <p style={{ fontSize: 11.5, color: 'var(--t3)', marginTop: 2 }}>
            <span style={{
              padding: '1px 7px', borderRadius: 8, fontSize: 10.5, fontWeight: 600,
              background: role === 'admin' ? 'var(--accent-dim)' : role === 'manager' ? 'var(--amber-dim)' : 'var(--green-dim)',
              color: role === 'admin' ? 'var(--accent-lt)' : role === 'manager' ? 'var(--amber)' : 'var(--green)',
            }}>
              {role}
            </span>
          </p>
        </div>
      </div>

      <div className="card section-card a-up d2">
        <div className="section-header">
          <h2 className="section-title">Notification Channels</h2>
        </div>
        <p style={{ fontSize: 12.5, color: 'var(--t3)', marginBottom: 20, lineHeight: 1.6 }}>
          When a job you own fails or recovers, alerts are sent here.
          Leave blank to use the system default (configured by admin).
        </p>

        {loading ? (
          <p style={{ fontSize: 13, color: 'var(--t3)' }}>Loading…</p>
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>

            {/* Email */}
            <div>
              <label style={labelStyle}>
                Email address
              </label>
              <input
                style={inputStyle}
                type="email"
                placeholder="you@example.com"
                value={form.email}
                onChange={e => setForm(f => ({ ...f, email: e.target.value }))}
              />
              <p style={{ fontSize: 11.5, color: 'var(--t3)', marginTop: 5 }}>
                Requires SMTP to be configured in server settings.
              </p>
            </div>

            {/* Telegram */}
            <div>
              <label style={labelStyle}>
                Telegram Chat ID
              </label>
              <input
                style={inputStyle}
                type="text"
                placeholder="e.g. 123456789"
                value={form.telegram_chat_id}
                onChange={e => setForm(f => ({ ...f, telegram_chat_id: e.target.value }))}
              />
              <p style={{ fontSize: 11.5, color: 'var(--t3)', marginTop: 5 }}>
                Get your chat ID by messaging{' '}
                <a
                  href="https://t.me/userinfobot"
                  target="_blank"
                  rel="noreferrer"
                  style={{ color: 'var(--accent-lt)' }}
                >
                  @userinfobot
                </a>{' '}
                on Telegram. Requires a bot token configured on the server.
              </p>
            </div>

            {/* Result banner */}
            {result && (
              <div className={`a-up result-banner ${result.ok ? 'success' : 'error'}`}>
                {result.msg}
              </div>
            )}

            {/* Save button */}
            <div>
              <button
                className="btn-primary"
                onClick={handleSave}
                disabled={saving}
                style={{ minWidth: 100 }}
              >
                {saving ? 'Saving…' : 'Save'}
              </button>
            </div>
          </div>
        )}
      </div>

      <div className="card section-card a-up d3">
        <div className="section-header">
          <h2 className="section-title">Password</h2>
        </div>
        <p style={{ fontSize: 12.5, color: 'var(--t3)', marginBottom: 16 }}>
          Updating your password revokes existing sessions and sends you back to login.
        </p>
        <div className="inline-form-grid password-grid">
          <input style={inputStyle} type="password" placeholder="Current password" value={passwordForm.current_password} onChange={e => setPasswordForm(f => ({ ...f, current_password: e.target.value }))} />
          <input style={inputStyle} type="password" placeholder="New password" value={passwordForm.new_password} onChange={e => setPasswordForm(f => ({ ...f, new_password: e.target.value }))} />
          <button className="btn btn-p" onClick={handlePasswordChange}>Update</button>
        </div>
      </div>

      <div className="card section-card a-up d4">
        <div className="section-header">
          <h2 className="section-title">API Keys</h2>
        </div>
        <p style={{ fontSize: 12.5, color: 'var(--t3)', marginBottom: 16 }}>
          Use API keys for scripts, CI, and machine access. Each key is only shown once when created.
        </p>
        <div className="inline-form-grid key-grid" style={{ marginBottom: 12 }}>
          <input style={inputStyle} placeholder="Key name" value={apiKeyName} onChange={e => setApiKeyName(e.target.value)} />
          <button className="btn btn-p" onClick={handleCreateApiKey}>Create key</button>
        </div>
        {newApiKey && (
          <div style={{ padding: '8px 10px', borderRadius: 'var(--r-sm)', background: 'var(--elevated)', color: 'var(--accent-lt)', fontFamily: "'JetBrains Mono',monospace", fontSize: 11.5, marginBottom: 12, wordBreak: 'break-all' }}>
            {newApiKey}
          </div>
        )}
        {apiKeys.length ? (
          <div className="stack-list">
            {apiKeys.map((key) => (
              <div key={key.id} style={{ display: 'flex', alignItems: 'center', gap: 10, padding: '9px 10px', borderRadius: 'var(--r-sm)', background: 'var(--elevated)' }}>
                <div style={{ flex: 1 }}>
                  <div style={{ fontSize: 12.5, fontWeight: 600 }}>{key.name}</div>
                  <div style={{ fontSize: 11.5, color: 'var(--t3)' }}>{key.key_prefix}… · created {formatLocalDateTime(key.created_at)}</div>
                </div>
                <button className="btn-ico" onClick={async () => { await revokeApiKey(key.id); reloadSecurity() }} title="Revoke key">✕</button>
              </div>
            ))}
          </div>
        ) : (
          <EmptyState
            icon="🔑"
            title="No API keys yet"
            description="Create a dedicated machine key when you need scripts or CI to call the API without interactive login."
          />
        )}
      </div>

      <div className="card section-card a-up d5">
        <div className="section-header">
          <h2 className="section-title">Sessions</h2>
        </div>
        <p style={{ fontSize: 12.5, color: 'var(--t3)', marginBottom: 16 }}>
          Revoke refresh-token sessions you no longer trust.
        </p>
        {sessions.length ? (
          <div className="stack-list">
            {sessions.map((session) => (
              <div key={session.id} style={{ display: 'flex', alignItems: 'center', gap: 10, padding: '9px 10px', borderRadius: 'var(--r-sm)', background: 'var(--elevated)' }}>
                <div style={{ flex: 1 }}>
                  <div style={{ fontSize: 12.5, fontWeight: 600 }}>Session #{session.id}</div>
                  <div style={{ fontSize: 11.5, color: 'var(--t3)' }}>created {formatLocalDateTime(session.created_at)}</div>
                </div>
                {!session.revoked_at && <button className="btn-ico" onClick={async () => { await revokeSession(session.id); reloadSecurity() }} title="Revoke session">✕</button>}
              </div>
            ))}
          </div>
        ) : (
          <EmptyState
            icon="🛡"
            title="No active sessions"
            description="Trusted browser and device sessions appear here so you can revoke them when needed."
          />
        )}
      </div>

      <div className="card section-card a-up d6" style={{
        marginTop: 16,
        fontSize: 12.5,
        color: 'var(--t3)',
        lineHeight: 1.7,
      }}>
        <strong style={{ color: 'var(--t2)' }}>How notifications work</strong><br />
        Enable <em>Notify on failure</em> or <em>Notify on recovery</em> on any job
        to receive alerts. If you have contact details set above, alerts go directly to you.
        If not, they fall back to the server-wide address configured by the admin.
      </div>
    </div>
  )
}
