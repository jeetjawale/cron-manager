import { Routes, Route, NavLink, useLocation, Navigate } from 'react-router-dom'
import { useEffect, useState } from 'react'
import { useAuth } from './context/AuthContext'
import JobsPage       from './pages/JobsPage'
import ExecutionsPage from './pages/ExecutionsPage'
import TimelinePage   from './pages/TimelinePage'
import BackupPage     from './pages/BackupPage'
import LoginPage      from './pages/LoginPage'

const NAV = [
  { to:'/',           label:'Jobs',     d:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z' },
  { to:'/timeline',   label:'Timeline', d:'M8 2v4M16 2v4M3 8h18M5 4h14a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2z' },
  { to:'/executions', label:'Logs',     d:'M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8zM14 2v6h6M8 13h8M8 17h5' },
  { to:'/backup',     label:'Backup',   d:'M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4M7 10l5 5 5-5M12 15V3' },
]

function Layout() {
  const { user, logout } = useAuth()
  const loc = useLocation()
  const [t, setT] = useState(new Date())
  useEffect(() => { const i = setInterval(() => setT(new Date()), 1000); return () => clearInterval(i) }, [])

  return (
    <div style={{ display:'flex', flexDirection:'column', minHeight:'100vh' }}>
      <nav style={{
        height:48, display:'flex', alignItems:'center',
        padding:'0 20px', gap:4,
        background:'var(--bg2)',
        borderBottom:'1px solid var(--border)',
        position:'sticky', top:0, zIndex:50,
        backdropFilter:'blur(10px)',
      }}>
        {/* Logo */}
        <div style={{ display:'flex', alignItems:'center', gap:8, marginRight:16 }}>
          <div style={{
            width:26, height:26, borderRadius:7,
            background:'var(--accent)',
            display:'flex', alignItems:'center', justifyContent:'center'
          }}>
            <svg width={14} height={14} viewBox="0 0 24 24" fill="none"
              stroke="#fff" strokeWidth="2.5">
              <circle cx="12" cy="12" r="10"/>
              <polyline points="12,6 12,12 16,14"/>
            </svg>
          </div>
          <span style={{ fontWeight:600, fontSize:14.5, letterSpacing:'-.3px' }}>
            cron<span style={{ color:'var(--accent)' }}>manager</span>
          </span>
        </div>

        {NAV.map(({ to, label, d }) => (
          <NavLink key={to} to={to} end style={({ isActive }) => ({
            display:'flex', alignItems:'center', gap:6,
            padding:'4px 10px', borderRadius:'var(--r-sm)',
            fontSize:13, fontWeight:isActive?500:400,
            textDecoration:'none', transition:'all .15s',
            color: isActive ? 'var(--t1)' : 'var(--t2)',
            background: isActive ? 'var(--elevated)' : 'transparent',
          })}>
            <svg width={13} height={13} viewBox="0 0 24 24" fill="none"
              stroke="currentColor" strokeWidth="1.8"
              strokeLinecap="round" strokeLinejoin="round">
              <path d={d}/>
            </svg>
            {label}
          </NavLink>
        ))}

        <div style={{ marginLeft:'auto', display:'flex', alignItems:'center', gap:12 }}>
          <span style={{ fontFamily:"'JetBrains Mono',monospace", fontSize:11.5, color:'var(--t3)' }}>
            {t.toLocaleTimeString([], { hour:'2-digit', minute:'2-digit', second:'2-digit' })}
          </span>
          <div style={{ display:'flex', alignItems:'center', gap:8 }}>
            <span style={{ fontSize:12, color:'var(--t2)' }}>{user}</span>
            <button className="btn-ico" onClick={logout} title="Logout">
              <svg width={13} height={13} viewBox="0 0 24 24" fill="none"
                stroke="currentColor" strokeWidth="1.8">
                <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/>
                <polyline points="16,17 21,12 16,7"/>
                <line x1="21" y1="12" x2="9" y2="12"/>
              </svg>
            </button>
          </div>
        </div>
      </nav>

      <main key={loc.pathname} className="a-up"
        style={{ flex:1, maxWidth:960, width:'100%', margin:'0 auto', padding:'28px 20px' }}>
        <Routes>
          <Route path="/"           element={<JobsPage />} />
          <Route path="/timeline"   element={<TimelinePage />} />
          <Route path="/executions" element={<ExecutionsPage />} />
          <Route path="/backup"     element={<BackupPage />} />
        </Routes>
      </main>
    </div>
  )
}

export default function App() {
  const { token, loading } = useAuth()
  const loc = useLocation()

  if (loading) return null

  if (!token) {
    return (
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="*"      element={<Navigate to="/login" replace />} />
      </Routes>
    )
  }

  return (
    <Routes>
      <Route path="/login" element={<Navigate to="/" replace />} />
      <Route path="*"      element={<Layout />} />
    </Routes>
  )
}