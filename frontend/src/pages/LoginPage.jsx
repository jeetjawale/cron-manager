import { useState } from 'react'
import {
  confirmPasswordReset,
  loginUser,
  registerUser,
  requestPasswordReset,
} from '../api'
import { useAuth } from '../context/useAuth'

const ROLE_INFO = {
  admin: { color: 'var(--accent)', label: 'Admin', desc: 'Full access + user management' },
  manager: { color: 'var(--amber)', label: 'Manager', desc: 'All jobs + analytics, no user mgmt' },
  user: { color: 'var(--green)', label: 'User', desc: 'Own jobs only' },
}

function EyeButton({ show, onToggle }) {
  return (
    <button
      type="button"
      onClick={onToggle}
      style={{
        position: 'absolute',
        right: 10,
        top: '50%',
        transform: 'translateY(-50%)',
        background: 'none',
        border: 'none',
        cursor: 'pointer',
        color: 'var(--t3)',
        padding: 2,
        lineHeight: 1,
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
      }}
    >
      {show ? (
        <svg width={15} height={15} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
          <path d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94" />
          <path d="M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19" />
          <line x1="1" y1="1" x2="23" y2="23" />
        </svg>
      ) : (
        <svg width={15} height={15} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
          <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z" />
          <circle cx="12" cy="12" r="3" />
        </svg>
      )}
    </button>
  )
}

export default function LoginPage() {
  const { login } = useAuth()
  const resetTokenFromUrl =
    typeof window === 'undefined'
      ? ''
      : new URLSearchParams(window.location.search).get('reset_token')?.trim() || ''
  const [tab, setTab] = useState('login')
  const [form, setForm] = useState({
    username: '',
    password: '',
    invite_token: '',
    bootstrap_token: '',
  })
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const [showCode, setShowCode] = useState(false)
  const [showPass, setShowPass] = useState(false)
  const [showBootstrapField, setShowBootstrapField] = useState(false)

  const [forgotOpen, setForgotOpen] = useState(Boolean(resetTokenFromUrl))
  const [forgotStep, setForgotStep] = useState(resetTokenFromUrl ? 'token' : 'email')
  const [forgotEmail, setForgotEmail] = useState('')
  const [forgotToken, setForgotToken] = useState(resetTokenFromUrl)
  const [forgotPassword, setForgotPassword] = useState('')
  const [forgotLoading, setForgotLoading] = useState(false)
  const [forgotError, setForgotError] = useState('')
  const [forgotResult, setForgotResult] = useState('')
  const [forgotDelivery, setForgotDelivery] = useState(resetTokenFromUrl ? 'external' : 'token')

  const set = (k, v) => setForm((f) => ({ ...f, [k]: v }))

  const submit = async () => {
    if (!form.username || !form.password) {
      setError('All fields required')
      return
    }
    setLoading(true)
    setError('')
    try {
      const fn = tab === 'login' ? loginUser : registerUser
      const payload =
        tab === 'login'
          ? { username: form.username, password: form.password }
          : {
              username: form.username,
              password: form.password,
              invite_token: form.invite_token,
              bootstrap_token: form.bootstrap_token,
            }
      const r = await fn(payload)
      login(
        r.data.token,
        r.data.username,
        r.data.role || 'user',
        r.data.permissions || [],
        r.data.onboarded || false,
      )
    } catch (e) {
      const errorMessage =
        e.response?.data?.error || 'Cannot connect to server. Make sure the backend is running.'
      if (
        tab === 'register' &&
        (errorMessage.includes('bootstrap_token') ||
          errorMessage.includes('Initial admin bootstrap'))
      ) {
        setShowBootstrapField(true)
      }
      setError(errorMessage)
    }
    setLoading(false)
  }

  const submitForgot = async () => {
    if (!forgotEmail.trim()) {
      setForgotError('Enter your username')
      return
    }
    setForgotLoading(true)
    setForgotError('')
    try {
      const r = await requestPasswordReset({ username: forgotEmail.trim() })
      setForgotResult(r.data.reset_token || '')
      setForgotDelivery(r.data.reset_token ? 'token' : 'external')
      setForgotStep('token')
    } catch (e) {
      setForgotError(e.response?.data?.error || e.message)
    }
    setForgotLoading(false)
  }

  const submitReset = async () => {
    if (!forgotToken.trim() || !forgotPassword.trim()) {
      setForgotError('Enter the reset token and new password')
      return
    }
    setForgotLoading(true)
    setForgotError('')
    try {
      await confirmPasswordReset({
        token: forgotToken.trim(),
        new_password: forgotPassword,
      })
      setForgotStep('done')
    } catch (e) {
      setForgotError(e.response?.data?.error || e.message)
    }
    setForgotLoading(false)
  }

  return (
    <div className="login-shell">
      <div className="login-frame a-pop">
        <aside className="login-aside">
          <div className="a-up">
            <div className="app-brand" style={{ marginBottom: 26, display: 'inline-flex' }}>
              <div className="app-brand-badge">
                <svg width={16} height={16} viewBox="0 0 24 24" fill="none" stroke="#fff" strokeWidth="2.5">
                  <circle cx="12" cy="12" r="10" />
                  <polyline points="12,6 12,12 16,14" />
                </svg>
              </div>
              <div className="app-brand-text">
                <span className="app-brand-name">cron<span style={{ color: 'var(--accent-lt)' }}>manager</span></span>
                <span className="app-brand-kicker">Automation Console</span>
              </div>
            </div>
            <h1 className="page-title" style={{ fontSize: 'clamp(28px,4vw,40px)', marginBottom: 10 }}>
              Clean orchestration for recurring work.
            </h1>
            <p className="page-subtitle" style={{ maxWidth: 360, marginBottom: 24 }}>
              Schedule shell, HTTP, SSH, and port checks with execution history,
              live logs, recovery workflows, and team controls in one place.
            </p>
            <div style={{ display: 'grid', gap: 10 }}>
              {[
                ['Live Logs', 'Observe output as runs happen, without opening a terminal.'],
                ['Pipelines', 'Chain existing jobs into repeatable operational flows.'],
                ['Access Control', 'Admin, manager, and user roles with scoped visibility.'],
              ].map(([title, desc], idx) => (
                <div
                  key={title}
                  className={`metric-card a-up d${idx + 1}`}
                  style={{ padding: '14px 16px' }}
                >
                  <div style={{ fontSize: 12, fontWeight: 700, color: 'var(--t1)', marginBottom: 4 }}>{title}</div>
                  <div style={{ fontSize: 12, color: 'var(--t3)', lineHeight: 1.6 }}>{desc}</div>
                </div>
              ))}
            </div>
          </div>
        </aside>

        <div className="login-card">
          <div className="card" style={{ overflow: 'hidden' }}>
            <div style={{ padding: '28px 24px 20px', borderBottom: '1px solid var(--border)' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 6 }}>
            <div style={{ width: 32, height: 32, borderRadius: 9, background: 'var(--accent)', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
              <svg width={16} height={16} viewBox="0 0 24 24" fill="none" stroke="#fff" strokeWidth="2.5">
                <circle cx="12" cy="12" r="10" />
                <polyline points="12,6 12,12 16,14" />
              </svg>
            </div>
            <span style={{ fontWeight: 700, fontSize: 16 }}>
              cron<span style={{ color: 'var(--accent)' }}>manager</span>
            </span>
          </div>
          <p style={{ fontSize: 12.5, color: 'var(--t3)' }}>
            {tab === 'login' ? 'Sign in to your account' : 'Create a new account'}
          </p>
        </div>

        <div style={{ padding: '20px 24px' }}>
          <div style={{ display: 'flex', background: 'var(--bg)', border: '1px solid var(--border)', borderRadius: 'var(--r-md)', padding: 3, gap: 2, marginBottom: 20 }}>
            {['login', 'register'].map((t) => (
              <button
                key={t}
                onClick={() => {
                  setTab(t)
                  setError('')
                  if (t !== 'register') {
                    setShowBootstrapField(false)
                  }
                }}
                style={{
                  flex: 1,
                  padding: '6px 0',
                  borderRadius: 6,
                  background: tab === t ? 'var(--elevated)' : 'transparent',
                  border: `1px solid ${tab === t ? 'var(--border-hi)' : 'transparent'}`,
                  fontSize: 12.5,
                  fontWeight: 500,
                  cursor: 'pointer',
                  color: tab === t ? 'var(--t1)' : 'var(--t2)',
                  fontFamily: 'inherit',
                  transition: 'all .14s',
                  textTransform: 'capitalize',
                }}
              >
                {t}
              </button>
            ))}
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
            <div>
              <label className="lbl">Username</label>
              <input className="inp" value={form.username} onChange={(e) => set('username', e.target.value)} onKeyDown={(e) => e.key === 'Enter' && submit()} placeholder="admin" autoFocus />
            </div>

            <div>
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 5 }}>
                <label className="lbl" style={{ margin: 0 }}>Password</label>
                {tab === 'login' && (
                  <button
                    type="button"
                    onClick={() => {
                      setForgotOpen(true)
                      setForgotStep('email')
                      setForgotEmail('')
                      setForgotToken('')
                      setForgotPassword('')
                      setForgotError('')
                      setForgotResult('')
                    }}
                    style={{ background: 'none', border: 'none', cursor: 'pointer', fontSize: 11.5, color: 'var(--accent)', fontFamily: 'inherit', padding: 0, textDecoration: 'underline', textUnderlineOffset: 2 }}
                  >
                    Forgot password?
                  </button>
                )}
              </div>
              <div style={{ position: 'relative' }}>
                <input className="inp" type={showPass ? 'text' : 'password'} value={form.password} onChange={(e) => set('password', e.target.value)} onKeyDown={(e) => e.key === 'Enter' && submit()} placeholder="••••••••" style={{ paddingRight: 36 }} />
                <EyeButton show={showPass} onToggle={() => setShowPass((s) => !s)} />
              </div>
            </div>

            {tab === 'register' && (
              <div>
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 5 }}>
                  <label className="lbl" style={{ margin: 0 }}>Invite Token</label>
                  <span style={{ fontSize: 11, color: 'var(--t3)' }}>optional</span>
                </div>
                <div style={{ position: 'relative' }}>
                  <input className="inp" type={showCode ? 'text' : 'password'} value={form.invite_token} onChange={(e) => set('invite_token', e.target.value)} onKeyDown={(e) => e.key === 'Enter' && submit()} placeholder="Paste invite token for team access" style={{ paddingRight: 36 }} />
                  <EyeButton show={showCode} onToggle={() => setShowCode((s) => !s)} />
                </div>
                <p style={{ fontSize: 11, color: 'var(--t3)', marginTop: 5, lineHeight: 1.5 }}>
                  Leave blank to register as a regular user. Invite tokens assign the role chosen by the inviter.
                </p>
              </div>
            )}

            {tab === 'register' && showBootstrapField && (
              <div>
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 5 }}>
                  <label className="lbl" style={{ margin: 0 }}>Bootstrap Token</label>
                  <span style={{ fontSize: 11, color: 'var(--t3)' }}>first admin only</span>
                </div>
                <div style={{ position: 'relative' }}>
                  <input className="inp" type={showCode ? 'text' : 'password'} value={form.bootstrap_token} onChange={(e) => set('bootstrap_token', e.target.value)} onKeyDown={(e) => e.key === 'Enter' && submit()} placeholder="Only required when the database has no users yet" style={{ paddingRight: 36 }} />
                  <EyeButton show={showCode} onToggle={() => setShowCode((s) => !s)} />
                </div>
                <p style={{ fontSize: 11, color: 'var(--t3)', marginTop: 5, lineHeight: 1.5 }}>
                  After a fresh `db-reset`, set `INITIAL_ADMIN_BOOTSTRAP_TOKEN` in `.env` and enter the same value here to create the first admin.
                </p>
              </div>
            )}

            {tab === 'register' && (
              <div style={{ background: 'var(--elevated)', borderRadius: 'var(--r-md)', padding: '10px 12px', display: 'flex', flexDirection: 'column', gap: 6 }}>
                <p style={{ fontSize: 11, fontWeight: 600, color: 'var(--t2)', textTransform: 'uppercase', letterSpacing: '.06em', marginBottom: 2 }}>
                  Role Types
                </p>
                {Object.entries(ROLE_INFO).map(([role, info]) => (
                  <div key={role} style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                    <div style={{ width: 6, height: 6, borderRadius: '50%', background: info.color, flexShrink: 0 }} />
                    <span style={{ fontSize: 12, fontWeight: 600, color: info.color, minWidth: 55 }}>{info.label}</span>
                    <span style={{ fontSize: 11.5, color: 'var(--t3)' }}>{info.desc}</span>
                  </div>
                ))}
              </div>
            )}

            {error && (
              <div style={{ padding: '8px 11px', borderRadius: 'var(--r-md)', background: 'var(--red-dim)', color: 'var(--red)', fontSize: 12.5, borderLeft: '3px solid var(--red)' }}>
                {error}
              </div>
            )}

            <button className="btn btn-p" onClick={submit} disabled={loading} style={{ width: '100%', padding: '9px', marginTop: 4, justifyContent: 'center' }}>
              {loading ? (
                <svg width={14} height={14} viewBox="0 0 24 24" fill="none" stroke="#fff" strokeWidth="2.5" style={{ animation: 'spin .7s linear infinite' }}>
                  <path d="M12 2v4M12 18v4M4.93 4.93l2.83 2.83M16.24 16.24l2.83 2.83M2 12h4M18 12h4M4.93 19.07l2.83-2.83M16.24 7.76l2.83-2.83" />
                </svg>
              ) : tab === 'login' ? 'Sign In' : 'Create Account'}
            </button>
          </div>
        </div>
          </div>
        </div>
      </div>

      {forgotOpen && (
        <div onClick={() => setForgotOpen(false)} style={{ position: 'fixed', inset: 0, background: 'rgba(0,0,0,.6)', backdropFilter: 'blur(4px)', display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 1000, padding: 16 }}>
          <div onClick={(e) => e.stopPropagation()} style={{ width: '100%', maxWidth: 340, background: 'var(--surface)', border: '1px solid var(--border-hi)', borderRadius: 'var(--r-xl)', padding: '24px', boxShadow: '0 24px 60px rgba(0,0,0,.6)' }}>
            <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', marginBottom: 18 }}>
              <div>
                <h3 style={{ fontSize: 15, fontWeight: 700, margin: 0 }}>Reset Password</h3>
                <p style={{ fontSize: 11.5, color: 'var(--t3)', margin: '4px 0 0' }}>
                  {forgotStep === 'email' ? "We'll generate a reset token" : forgotStep === 'token' ? 'Enter the token and a new password' : 'Password updated'}
                </p>
              </div>
              <button onClick={() => setForgotOpen(false)} style={{ background: 'none', border: '1px solid var(--border)', cursor: 'pointer', color: 'var(--t3)', padding: '3px 5px', borderRadius: 6, display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
                <svg width={13} height={13} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5">
                  <line x1="18" y1="6" x2="6" y2="18" />
                  <line x1="6" y1="6" x2="18" y2="18" />
                </svg>
              </button>
            </div>

            {forgotError && (
              <div style={{ padding: '7px 10px', borderRadius: 'var(--r-md)', background: 'var(--red-dim)', color: 'var(--red)', fontSize: 12, borderLeft: '3px solid var(--red)', marginBottom: 12 }}>
                {forgotError}
              </div>
            )}

            {forgotStep === 'email' && (
              <>
                <div style={{ marginBottom: 14 }}>
                  <label className="lbl">Your Username</label>
                  <input className="inp" value={forgotEmail} onChange={(e) => setForgotEmail(e.target.value)} onKeyDown={(e) => e.key === 'Enter' && submitForgot()} placeholder="Enter your username" autoFocus />
                </div>
                <button className="btn btn-p" onClick={submitForgot} disabled={forgotLoading} style={{ width: '100%', padding: '8px', justifyContent: 'center' }}>
                  {forgotLoading ? 'Generating…' : 'Generate reset token'}
                </button>
              </>
            )}

            {forgotStep === 'token' && (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                <p style={{ fontSize: 12, color: 'var(--t3)', lineHeight: 1.6 }}>
                  In debug mode the server returns the token directly below. In production, copy it from your delivery channel.
                </p>
                {forgotResult && (
                  <div style={{ padding: '8px 10px', borderRadius: 'var(--r-sm)', background: 'var(--elevated)', color: 'var(--accent-lt)', fontFamily: "'JetBrains Mono',monospace", fontSize: 11.5 }}>
                    {forgotResult}
                  </div>
                )}
                {!forgotResult && forgotDelivery === 'external' && (
                  <div className="notice" style={{ marginBottom: 2 }}>
                    If the account exists, a reset token was issued through the configured recovery channel.
                  </div>
                )}
                <input className="inp" placeholder="Reset token" value={forgotToken} onChange={(e) => setForgotToken(e.target.value)} />
                <input className="inp" type="password" placeholder="New password" value={forgotPassword} onChange={(e) => setForgotPassword(e.target.value)} />
                <button className="btn btn-p" onClick={submitReset} disabled={forgotLoading} style={{ width: '100%', padding: '8px', justifyContent: 'center' }}>
                  {forgotLoading ? 'Resetting…' : 'Reset password'}
                </button>
              </div>
            )}

            {forgotStep === 'done' && (
              <div style={{ textAlign: 'center' }}>
                <p style={{ fontSize: 14, fontWeight: 600, marginBottom: 8 }}>Password updated</p>
                <p style={{ fontSize: 12.5, color: 'var(--t3)', lineHeight: 1.7, marginBottom: 16 }}>
                  Close this dialog and sign in with your new password.
                </p>
                <button className="btn btn-p" onClick={() => setForgotOpen(false)} style={{ padding: '7px 24px', justifyContent: 'center' }}>
                  Close
                </button>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
