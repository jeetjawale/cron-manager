import { useState } from 'react'
import { useAuth } from '../context/AuthContext'
import { loginUser, registerUser } from '../api'

export default function LoginPage() {
  const { login }     = useAuth()
  const [tab, setTab] = useState('login')
  const [form, setForm] = useState({ username:'', password:'', admin_code:'' })
  const [error, setError]     = useState('')
  const [loading, setLoading] = useState(false)
  const [showCode, setShowCode]  = useState(false)
  const [showPass, setShowPass]  = useState(false)

  // Forgot password modal state
  const [forgotOpen,    setForgotOpen]    = useState(false)
  const [forgotStep,    setForgotStep]    = useState('email')
  const [forgotEmail,   setForgotEmail]   = useState('')
  const [forgotLoading, setForgotLoading] = useState(false)
  const [forgotError,   setForgotError]   = useState('')

  const set = (k, v) => setForm(f => ({ ...f, [k]: v }))

  const submit = async () => {
    if (!form.username || !form.password) { setError('All fields required'); return }
    setLoading(true); setError('')
    try {
      const fn = tab === 'login' ? loginUser : registerUser
      const payload = tab === 'login'
        ? { username: form.username, password: form.password }
        : { username: form.username, password: form.password, admin_code: form.admin_code }
      const r = await fn(payload)
      login(r.data.token, r.data.username, r.data.role || 'user', r.data.permissions || [], r.data.onboarded || false)
    } catch (e) {
      setError(e.response?.data?.error || 'Cannot connect to server. Make sure the backend is running.')
    }
    setLoading(false)
  }

  const submitForgot = async () => {
    if (!forgotEmail.trim()) { setForgotError('Enter your username'); return }
    setForgotLoading(true); setForgotError('')
    await new Promise(r => setTimeout(r, 700))
    setForgotLoading(false)
    setForgotStep('done')
  }

  const ROLE_INFO = {
    admin:   { color:'var(--accent)',  label:'Admin',   desc:'Full access + user management' },
    manager: { color:'var(--amber)',   label:'Manager', desc:'All jobs + analytics, no user mgmt' },
    user:    { color:'var(--green)',   label:'User',    desc:'Own jobs only' },
  }

  const EyeBtn = ({ show, onToggle }) => (
    <button type="button" onClick={onToggle} style={{
      position:'absolute', right:10, top:'50%', transform:'translateY(-50%)',
      background:'none', border:'none', cursor:'pointer',
      color:'var(--t3)', padding:2, lineHeight:1,
      display:'flex', alignItems:'center', justifyContent:'center'
    }}>
      {show
        ? <svg width={15} height={15} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <path d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94"/>
            <path d="M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19"/>
            <line x1="1" y1="1" x2="23" y2="23"/>
          </svg>
        : <svg width={15} height={15} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/>
            <circle cx="12" cy="12" r="3"/>
          </svg>
      }
    </button>
  )

  return (
    <div style={{
      minHeight:'100vh', display:'flex', alignItems:'center',
      justifyContent:'center', background:'var(--bg)', padding:16
    }}>
      <div style={{
        width:'100%', maxWidth:380,
        background:'var(--surface)', border:'1px solid var(--border-hi)',
        borderRadius:'var(--r-xl)', overflow:'hidden',
        boxShadow:'0 24px 60px rgba(0,0,0,.5)'
      }}>

        {/* Logo */}
        <div style={{ padding:'28px 24px 20px', borderBottom:'1px solid var(--border)' }}>
          <div style={{ display:'flex', alignItems:'center', gap:10, marginBottom:6 }}>
            <div style={{
              width:32, height:32, borderRadius:9, background:'var(--accent)',
              display:'flex', alignItems:'center', justifyContent:'center'
            }}>
              <svg width={16} height={16} viewBox="0 0 24 24" fill="none" stroke="#fff" strokeWidth="2.5">
                <circle cx="12" cy="12" r="10"/>
                <polyline points="12,6 12,12 16,14"/>
              </svg>
            </div>
            <span style={{ fontWeight:700, fontSize:16 }}>
              cron<span style={{ color:'var(--accent)' }}>manager</span>
            </span>
          </div>
          <p style={{ fontSize:12.5, color:'var(--t3)' }}>
            {tab === 'login' ? 'Sign in to your account' : 'Create a new account'}
          </p>
        </div>

        <div style={{ padding:'20px 24px' }}>
          {/* Tabs */}
          <div style={{
            display:'flex', background:'var(--bg)',
            border:'1px solid var(--border)',
            borderRadius:'var(--r-md)', padding:3, gap:2, marginBottom:20
          }}>
            {['login','register'].map(t => (
              <button key={t} onClick={() => { setTab(t); setError('') }} style={{
                flex:1, padding:'6px 0', borderRadius:6,
                background: tab===t ? 'var(--elevated)' : 'transparent',
                border:`1px solid ${tab===t?'var(--border-hi)':'transparent'}`,
                fontSize:12.5, fontWeight:500, cursor:'pointer',
                color: tab===t?'var(--t1)':'var(--t2)',
                fontFamily:'inherit', transition:'all .14s',
                textTransform:'capitalize'
              }}>{t}</button>
            ))}
          </div>

          <div style={{ display:'flex', flexDirection:'column', gap:12 }}>
            <div>
              <label className="lbl">Username</label>
              <input className="inp" value={form.username}
                onChange={e => set('username', e.target.value)}
                onKeyDown={e => e.key==='Enter' && submit()}
                placeholder="jeet" autoFocus />
            </div>

            {/* Password with show/hide + forgot */}
            <div>
              <div style={{ display:'flex', alignItems:'center', justifyContent:'space-between', marginBottom:5 }}>
                <label className="lbl" style={{ margin:0 }}>Password</label>
                {tab === 'login' && (
                  <button type="button"
                    onClick={() => { setForgotOpen(true); setForgotStep('email'); setForgotEmail(''); setForgotError('') }}
                    style={{
                      background:'none', border:'none', cursor:'pointer',
                      fontSize:11.5, color:'var(--accent)', fontFamily:'inherit', padding:0,
                      textDecoration:'underline', textUnderlineOffset:2
                    }}>
                    Forgot password?
                  </button>
                )}
              </div>
              <div style={{ position:'relative' }}>
                <input className="inp"
                  type={showPass ? 'text' : 'password'}
                  value={form.password}
                  onChange={e => set('password', e.target.value)}
                  onKeyDown={e => e.key==='Enter' && submit()}
                  placeholder="••••••••"
                  style={{ paddingRight:36 }}
                />
                <EyeBtn show={showPass} onToggle={() => setShowPass(s => !s)} />
              </div>
            </div>

            {/* Admin code — register only */}
            {tab === 'register' && (
              <div>
                <div style={{ display:'flex', alignItems:'center', justifyContent:'space-between', marginBottom:5 }}>
                  <label className="lbl" style={{ margin:0 }}>Admin Code</label>
                  <span style={{ fontSize:11, color:'var(--t3)' }}>optional</span>
                </div>
                <div style={{ position:'relative' }}>
                  <input
                    className="inp"
                    type={showCode ? 'text' : 'password'}
                    value={form.admin_code}
                    onChange={e => set('admin_code', e.target.value)}
                    onKeyDown={e => e.key==='Enter' && submit()}
                    placeholder="Enter code for admin/manager role"
                    style={{ paddingRight:36 }}
                  />
                  <EyeBtn show={showCode} onToggle={() => setShowCode(s => !s)} />
                </div>
                <p style={{ fontSize:11, color:'var(--t3)', marginTop:5, lineHeight:1.5 }}>
                  Leave blank to register as a regular user
                </p>
              </div>
            )}

            {/* Role info for register */}
            {tab === 'register' && (
              <div style={{
                background:'var(--elevated)', borderRadius:'var(--r-md)',
                padding:'10px 12px', display:'flex', flexDirection:'column', gap:6
              }}>
                <p style={{ fontSize:11, fontWeight:600, color:'var(--t2)',
                  textTransform:'uppercase', letterSpacing:'.06em', marginBottom:2 }}>
                  Role Types
                </p>
                {Object.entries(ROLE_INFO).map(([role, info]) => (
                  <div key={role} style={{ display:'flex', alignItems:'center', gap:8 }}>
                    <div style={{
                      width:6, height:6, borderRadius:'50%',
                      background:info.color, flexShrink:0
                    }}/>
                    <span style={{ fontSize:12, fontWeight:600, color:info.color, minWidth:55 }}>
                      {info.label}
                    </span>
                    <span style={{ fontSize:11.5, color:'var(--t3)' }}>{info.desc}</span>
                  </div>
                ))}
              </div>
            )}

            {error && (
              <div style={{
                padding:'8px 11px', borderRadius:'var(--r-md)',
                background:'var(--red-dim)', color:'var(--red)',
                fontSize:12.5, borderLeft:'3px solid var(--red)'
              }}>{error}</div>
            )}

            <button className="btn btn-p" onClick={submit} disabled={loading}
              style={{ width:'100%', padding:'9px', marginTop:4, justifyContent:'center' }}>
              {loading
                ? <svg width={14} height={14} viewBox="0 0 24 24" fill="none"
                    stroke="#fff" strokeWidth="2.5"
                    style={{ animation:'spin .7s linear infinite' }}>
                    <path d="M12 2v4M12 18v4M4.93 4.93l2.83 2.83M16.24 16.24l2.83 2.83M2 12h4M18 12h4M4.93 19.07l2.83-2.83M16.24 7.76l2.83-2.83"/>
                  </svg>
                : tab === 'login' ? 'Sign In' : 'Create Account'
              }
            </button>
          </div>
        </div>
      </div>

      {/* ── Forgot Password Modal ─────────────────────────────────────────── */}
      {forgotOpen && (
        <div onClick={() => setForgotOpen(false)} style={{
          position:'fixed', inset:0,
          background:'rgba(0,0,0,.6)', backdropFilter:'blur(4px)',
          display:'flex', alignItems:'center', justifyContent:'center',
          zIndex:1000, padding:16
        }}>
          <div onClick={e => e.stopPropagation()} style={{
            width:'100%', maxWidth:340,
            background:'var(--surface)', border:'1px solid var(--border-hi)',
            borderRadius:'var(--r-xl)', padding:'24px',
            boxShadow:'0 24px 60px rgba(0,0,0,.6)'
          }}>
            <div style={{ display:'flex', alignItems:'flex-start', justifyContent:'space-between', marginBottom:18 }}>
              <div>
                <h3 style={{ fontSize:15, fontWeight:700, margin:0 }}>Reset Password</h3>
                <p style={{ fontSize:11.5, color:'var(--t3)', margin:'4px 0 0' }}>
                  {forgotStep === 'email' ? 'We\'ll look up your account' : 'Here\'s what to do next'}
                </p>
              </div>
              <button onClick={() => setForgotOpen(false)} style={{
                background:'none', border:'1px solid var(--border)', cursor:'pointer',
                color:'var(--t3)', padding:'3px 5px', borderRadius:6,
                display:'flex', alignItems:'center', justifyContent:'center'
              }}>
                <svg width={13} height={13} viewBox="0 0 24 24" fill="none"
                  stroke="currentColor" strokeWidth="2.5">
                  <line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/>
                </svg>
              </button>
            </div>

            {forgotStep === 'email' ? (
              <>
                <div style={{ marginBottom:14 }}>
                  <label className="lbl">Your Username</label>
                  <input className="inp" value={forgotEmail}
                    onChange={e => setForgotEmail(e.target.value)}
                    onKeyDown={e => e.key==='Enter' && submitForgot()}
                    placeholder="Enter your username" autoFocus />
                </div>
                {forgotError && (
                  <div style={{
                    padding:'7px 10px', borderRadius:'var(--r-md)',
                    background:'var(--red-dim)', color:'var(--red)',
                    fontSize:12, borderLeft:'3px solid var(--red)', marginBottom:12
                  }}>{forgotError}</div>
                )}
                <button className="btn btn-p" onClick={submitForgot} disabled={forgotLoading}
                  style={{ width:'100%', padding:'8px', justifyContent:'center' }}>
                  {forgotLoading
                    ? <svg width={13} height={13} viewBox="0 0 24 24" fill="none"
                        stroke="#fff" strokeWidth="2.5"
                        style={{ animation:'spin .7s linear infinite' }}>
                        <path d="M12 2v4M12 18v4M4.93 4.93l2.83 2.83M16.24 16.24l2.83 2.83M2 12h4M18 12h4M4.93 19.07l2.83-2.83M16.24 7.76l2.83-2.83"/>
                      </svg>
                    : 'Continue'
                  }
                </button>
              </>
            ) : (
              <div style={{ textAlign:'center' }}>
                <div style={{
                  width:44, height:44, borderRadius:'50%',
                  background:'rgba(var(--green-rgb,34,197,94),.12)',
                  display:'flex', alignItems:'center', justifyContent:'center',
                  margin:'0 auto 12px', border:'1px solid rgba(var(--green-rgb,34,197,94),.25)'
                }}>
                  <svg width={20} height={20} viewBox="0 0 24 24" fill="none"
                    stroke="var(--green)" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                    <polyline points="20 6 9 17 4 12"/>
                  </svg>
                </div>
                <p style={{ fontSize:14, fontWeight:600, marginBottom:8 }}>Got it!</p>
                <div style={{
                  background:'var(--elevated)', borderRadius:'var(--r-md)',
                  padding:'12px', marginBottom:16, textAlign:'left'
                }}>
                  <p style={{ fontSize:12, color:'var(--t2)', lineHeight:1.7, margin:0 }}>
                    Password reset requires an <strong style={{ color:'var(--accent)' }}>Admin</strong> to either:
                  </p>
                  <ul style={{ fontSize:12, color:'var(--t3)', lineHeight:1.8, margin:'6px 0 0', paddingLeft:18 }}>
                    <li>Delete your account &amp; re-invite you</li>
                    <li>Update your password via the database</li>
                  </ul>
                  <p style={{ fontSize:11, color:'var(--t3)', margin:'8px 0 0', fontStyle:'italic' }}>
                    Self-service reset coming in a future update.
                  </p>
                </div>
                <button className="btn btn-p" onClick={() => setForgotOpen(false)}
                  style={{ padding:'7px 24px', justifyContent:'center' }}>
                  OK, thanks
                </button>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
