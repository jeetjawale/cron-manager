import { useState, useEffect } from 'react'
import { useAuth } from '../context/AuthContext'
import { getNotificationSettings, updateNotificationSettings } from '../api'

export default function AccountPage() {
  const { user, role } = useAuth()

  const [form, setForm]       = useState({ email: '', telegram_chat_id: '' })
  const [loading, setLoading] = useState(true)
  const [saving, setSaving]   = useState(false)
  const [result, setResult]   = useState(null) // { ok, msg }

  useEffect(() => {
    getNotificationSettings()
      .then(r => setForm({ email: r.data.email || '', telegram_chat_id: r.data.telegram_chat_id || '' }))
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
    <div>
      {/* Header */}
      <div style={{ marginBottom: 24 }}>
        <h1 style={{ fontSize: 19, fontWeight: 600, letterSpacing: '-.4px', marginBottom: 2 }}>
          Account
        </h1>
        <p style={{ fontSize: 12.5, color: 'var(--t3)' }}>
          Manage your notification preferences
        </p>
      </div>

      {/* Profile card */}
      <div className="card" style={{ padding: 20, marginBottom: 20, display: 'flex', alignItems: 'center', gap: 14 }}>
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

      {/* Notification settings card */}
      <div className="card" style={{ padding: 24 }}>
        <h2 style={{ fontSize: 14, fontWeight: 600, marginBottom: 4 }}>
          Notification channels
        </h2>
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
              <div className="a-up" style={{
                padding: '9px 13px',
                borderRadius: 'var(--r-sm)',
                background: result.ok ? 'var(--green-dim)' : 'var(--red-dim)',
                color: result.ok ? 'var(--green)' : 'var(--red)',
                fontSize: 12.5,
              }}>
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

      {/* How it works info box */}
      <div style={{
        marginTop: 16,
        padding: '12px 16px',
        borderRadius: 'var(--r-md)',
        background: 'var(--elevated)',
        border: '1px solid var(--border)',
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
