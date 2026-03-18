import { useState } from 'react'
import { useAuth } from '../context/AuthContext'
import axios from 'axios'

export default function LoginPage() {
  const { login }     = useAuth()
  const [tab, setTab] = useState('login')
  const [form, setForm] = useState({ username:'', password:'', admin_code:'' })
  const [error, setError]     = useState('')
  const [loading, setLoading] = useState(false)
  const [showCode, setShowCode] = useState(false)

  const set = (k, v) => setForm(f => ({ ...f, [k]: v }))

  const submit = async () => {
    if (!form.username || !form.password) { setError('All fields required'); return }
    setLoading(true); setError('')
    try {
      const url = tab === 'login'
        ? 'http://localhost:5000/api/auth/login'
        : 'http://localhost:5000/api/auth/register'
      const payload = tab === 'login'
        ? { username: form.username, password: form.password }
        : { username: form.username, password: form.password, admin_code: form.admin_code }
      const r = await axios.post(url, payload)
      login(r.data.token, r.data.username, r.data.role || 'user', r.data.permissions || [], r.data.onboarded || false)
    } catch (e) {
      setError(e.response?.data?.error || 'Something went wrong')
    }
    setLoading(false)
  }

  const ROLE_INFO = {
    admin:   { color:'var(--accent)',  label:'Admin',   desc:'Full access + user management' },
    manager: { color:'var(--amber)',   label:'Manager', desc:'All jobs + analytics, no user mgmt' },
    user:    { color:'var(--green)',   label:'User',    desc:'Own jobs only' },
  }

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
              <svg width={16} height={16} viewBox="0 0 24 24" fill="none"
                stroke="#fff" strokeWidth="2.5">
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

            <div>
              <label className="lbl">Password</label>
              <input className="inp" type="password" value={form.password}
                onChange={e => set('password', e.target.value)}
                onKeyDown={e => e.key==='Enter' && submit()}
                placeholder="••••••••" />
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
                  />
                  <button onClick={() => setShowCode(s => !s)} style={{
                    position:'absolute', right:10, top:'50%',
                    transform:'translateY(-50%)',
                    background:'none', border:'none', cursor:'pointer',
                    color:'var(--t3)', padding:0, fontSize:12
                  }}>
                    {showCode ? '🙈' : '👁'}
                  </button>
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
    </div>
  )
}