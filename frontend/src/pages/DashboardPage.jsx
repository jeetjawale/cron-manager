import { useEffect, useState } from 'react'
import {
  getAnalyticsSummary, getRunsPerHour,
  getRunsPerDay, getJobStats, getRecentFailures
} from '../api'
import {
  AreaChart, Area, BarChart, Bar,
  XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid
} from 'recharts'

const StatCard = ({ label, value, sub, color = 'var(--t1)' }) => (
  <div className="stat" style={{ display:'flex', flexDirection:'column', gap:4 }}>
    <div style={{ fontSize:26, fontWeight:700, color, lineHeight:1 }}>{value}</div>
    <div style={{ fontSize:12, fontWeight:500, color:'var(--t1)' }}>{label}</div>
    {sub && <div style={{ fontSize:11, color:'var(--t3)' }}>{sub}</div>}
  </div>
)

const chartStyle = { fontSize:11, fontFamily:"'JetBrains Mono',monospace" }

const CustomTooltip = ({ active, payload, label }) => {
  if (!active || !payload?.length) return null
  return (
    <div style={{
      background:'var(--elevated)', border:'1px solid var(--border-hi)',
      borderRadius:'var(--r-md)', padding:'8px 12px', fontSize:12
    }}>
      <p style={{ color:'var(--t2)', marginBottom:4 }}>{label}</p>
      {payload.map((p, i) => (
        <p key={i} style={{ color: p.color, margin:'2px 0' }}>
          {p.name}: {p.value}
        </p>
      ))}
    </div>
  )
}

export default function DashboardPage() {
  const [summary,  setSummary]  = useState(null)
  const [perHour,  setPerHour]  = useState([])
  const [perDay,   setPerDay]   = useState([])
  const [jobStats, setJobStats] = useState([])
  const [failures, setFailures] = useState([])
  const [loading,  setLoading]  = useState(true)
  const [error,    setError]    = useState('')   // BUG FIX: track fetch errors

  useEffect(() => {
    const fetchAll = async () => {
      try {
        // BUG FIX: was Promise.all with no .catch — any failure left page stuck loading
        const [s, h, d, j, f] = await Promise.all([
          getAnalyticsSummary(),
          getRunsPerHour(),
          getRunsPerDay(),
          getJobStats(),
          getRecentFailures(),
        ])
        setSummary(s.data)
        setPerHour(h.data)
        setPerDay(d.data)
        setJobStats(j.data)
        setFailures(f.data)
        setError('')
      } catch (e) {
        setError('Failed to load analytics: ' + (e.response?.data?.error || e.message))
      } finally {
        setLoading(false)
      }
    }

    fetchAll()
    const t = setInterval(fetchAll, 15000)
    return () => clearInterval(t)
  }, [])

  if (loading) return (
    <div style={{ display:'flex', flexDirection:'column', gap:10 }}>
      {[80,200,200].map((h,i) => <div key={i} className="skel" style={{ height:h }}/>)}
    </div>
  )

  if (error) return (
    <div style={{
      padding:'12px 16px', borderRadius:'var(--r-md)',
      background:'var(--red-dim)', color:'var(--red)',
      fontSize:13, borderLeft:'3px solid var(--red)'
    }}>{error}</div>
  )

  const hourData = Array.from({ length:24 }, (_, i) => {
    const h = String(i).padStart(2, '0')
    const found = perHour.find(r => r.hour === h)
    return { hour:`${h}:00`, success:found?.success||0, failed:found?.failed||0 }
  })

  return (
    <div style={{ display:'flex', flexDirection:'column', gap:20 }}>
      <div>
        <h1 style={{ fontSize:19, fontWeight:600, letterSpacing:'-.4px', marginBottom:2 }}>Dashboard</h1>
        <p style={{ fontSize:12.5, color:'var(--t3)' }}>Overview of all job activity</p>
      </div>

      {summary && (
        <div className="a-up" style={{ display:'grid', gridTemplateColumns:'repeat(4,1fr)', gap:8 }}>
          <StatCard label="Total Jobs"   value={summary.total_jobs}  color="var(--t1)" />
          <StatCard label="Active"       value={summary.active_jobs} color="var(--green)" />
          <StatCard label="Runs Today"   value={summary.runs_today}  color="var(--accent-lt)" />
          <StatCard label="Success Rate" value={`${summary.success_rate}%`}
            color={summary.success_rate >= 90 ? 'var(--green)' : summary.success_rate >= 70 ? 'var(--amber)' : 'var(--red)'}
            sub={`${summary.total_runs} total runs`}
          />
        </div>
      )}

      {summary && (
        <div className="a-up d1" style={{ display:'grid', gridTemplateColumns:'repeat(3,1fr)', gap:8 }}>
          <StatCard label="Failed Jobs"  value={summary.failed_jobs}  color={summary.failed_jobs > 0 ? 'var(--red)' : 'var(--green)'} />
          <StatCard label="Total Runs"   value={summary.total_runs}   color="var(--t1)" />
          <StatCard label="Avg Duration" value={`${summary.avg_duration}s`} color="var(--amber)" sub="per execution" />
        </div>
      )}

      <div className="card a-up d2" style={{ padding:'18px 20px' }}>
        <h3 style={{ fontSize:13.5, fontWeight:600, marginBottom:16 }}>Runs — Last 24 Hours</h3>
        <ResponsiveContainer width="100%" height={180}>
          <BarChart data={hourData} barSize={8} barGap={2}>
            <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" vertical={false} />
            <XAxis dataKey="hour" tick={chartStyle} stroke="var(--border)" tickLine={false} interval={3} />
            <YAxis tick={chartStyle} stroke="var(--border)" tickLine={false} width={28} />
            <Tooltip content={<CustomTooltip />} />
            <Bar dataKey="success" name="Success" fill="#3dd68c" radius={[3,3,0,0]} />
            <Bar dataKey="failed"  name="Failed"  fill="#f06b6b" radius={[3,3,0,0]} />
          </BarChart>
        </ResponsiveContainer>
      </div>

      <div className="card a-up d3" style={{ padding:'18px 20px' }}>
        <h3 style={{ fontSize:13.5, fontWeight:600, marginBottom:16 }}>Runs — Last 30 Days</h3>
        <ResponsiveContainer width="100%" height={160}>
          <AreaChart data={perDay}>
            <defs>
              <linearGradient id="gSuccess" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%"  stopColor="#3dd68c" stopOpacity={0.2}/>
                <stop offset="95%" stopColor="#3dd68c" stopOpacity={0}/>
              </linearGradient>
              <linearGradient id="gFailed" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%"  stopColor="#f06b6b" stopOpacity={0.2}/>
                <stop offset="95%" stopColor="#f06b6b" stopOpacity={0}/>
              </linearGradient>
            </defs>
            <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" vertical={false} />
            <XAxis dataKey="date" tick={chartStyle} stroke="var(--border)"
              tickLine={false} tickFormatter={v => v.slice(5)} />
            <YAxis tick={chartStyle} stroke="var(--border)" tickLine={false} width={28} />
            <Tooltip content={<CustomTooltip />} />
            <Area type="monotone" dataKey="success" name="Success"
              stroke="#3dd68c" fill="url(#gSuccess)" strokeWidth={2} dot={false} />
            <Area type="monotone" dataKey="failed" name="Failed"
              stroke="#f06b6b" fill="url(#gFailed)" strokeWidth={2} dot={false} />
          </AreaChart>
        </ResponsiveContainer>
      </div>

      <div className="card a-up d4" style={{ padding:'18px 20px' }}>
        <h3 style={{ fontSize:13.5, fontWeight:600, marginBottom:14 }}>Per-Job Stats</h3>
        <div style={{ display:'flex', flexDirection:'column', gap:6 }}>
          {jobStats.length === 0 && (
            <p style={{ color:'var(--t3)', fontSize:13 }}>No data yet — run some jobs first</p>
          )}
          {jobStats.map(job => {
            const rate = job.total_runs > 0 ? Math.round(job.successes / job.total_runs * 100) : 0
            return (
              <div key={job.id} style={{
                display:'flex', alignItems:'center', gap:12, padding:'10px 12px',
                background:'var(--elevated)', borderRadius:'var(--r-md)'
              }}>
                <div style={{ width:160, flexShrink:0 }}>
                  <div style={{ fontWeight:500, fontSize:13, marginBottom:2 }}>{job.name}</div>
                  <span className={`badge ${job.job_type==='http'?'b-accent':job.job_type==='ssh'?'b-amber':'b-gray'}`}>
                    {job.job_type}
                  </span>
                </div>
                <div style={{ flex:1 }}>
                  <div style={{ display:'flex', justifyContent:'space-between', marginBottom:4 }}>
                    <span style={{ fontSize:11, color:'var(--t3)' }}>{job.total_runs} runs</span>
                    <span style={{ fontSize:11, fontWeight:600,
                      color: rate>=90?'var(--green)':rate>=70?'var(--amber)':'var(--red)'
                    }}>{rate}%</span>
                  </div>
                  <div style={{ height:5, background:'var(--border)', borderRadius:3, overflow:'hidden' }}>
                    <div style={{
                      height:'100%', borderRadius:3, transition:'width .5s',
                      width:`${rate}%`,
                      background: rate>=90?'var(--green)':rate>=70?'var(--amber)':'var(--red)'
                    }}/>
                  </div>
                </div>
                <div style={{ display:'flex', gap:16, flexShrink:0,
                  fontFamily:"'JetBrains Mono',monospace", fontSize:11 }}>
                  <span style={{ color:'var(--green)' }}>✓ {job.successes}</span>
                  <span style={{ color:'var(--red)'   }}>✕ {job.failures}</span>
                  <span style={{ color:'var(--t3)'    }}>{job.avg_duration ? `${Number(job.avg_duration).toFixed(1)}s` : '—'}</span>
                </div>
                <div style={{
                  width:8, height:8, borderRadius:'50%', flexShrink:0,
                  background: job.last_status==='success' ? 'var(--green)' :
                               job.last_status==='failed'  ? 'var(--red)'  : 'var(--t3)'
                }}/>
              </div>
            )
          })}
        </div>
      </div>

      {failures.length > 0 && (
        <div className="card a-up d5" style={{ padding:'18px 20px' }}>
          <h3 style={{ fontSize:13.5, fontWeight:600, marginBottom:14 }}>Recent Failures</h3>
          <div style={{ display:'flex', flexDirection:'column', gap:5 }}>
            {failures.map(f => (
              <div key={f.id} style={{
                display:'flex', alignItems:'center', gap:12, padding:'9px 12px',
                background:'var(--red-dim)', border:'1px solid rgba(240,107,107,.15)',
                borderRadius:'var(--r-md)'
              }}>
                <div style={{ width:8, height:8, borderRadius:'50%', background:'var(--red)', flexShrink:0 }}/>
                <div style={{ flex:1, minWidth:0 }}>
                  <span style={{ fontWeight:500, fontSize:13 }}>{f.job_name}</span>
                  <span style={{ fontFamily:"'JetBrains Mono',monospace", fontSize:11,
                    color:'var(--t3)', marginLeft:8 }}>
                    {new Date(f.started_at).toLocaleString([], { month:'short', day:'numeric', hour:'2-digit', minute:'2-digit' })}
                  </span>
                </div>
                {f.stderr && (
                  <span style={{ fontFamily:"'JetBrains Mono',monospace", fontSize:11,
                    color:'var(--red)', overflow:'hidden', textOverflow:'ellipsis',
                    whiteSpace:'nowrap', maxWidth:200 }}>
                    {f.stderr.slice(0,60)}
                  </span>
                )}
                <span className="badge b-red">exit {f.exit_code}</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
