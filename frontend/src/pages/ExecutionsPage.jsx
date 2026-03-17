import { useEffect, useState } from 'react'
import { getExecutions } from '../api'

export default function ExecutionsPage() {
  const [logs, setLogs]   = useState([])
  const [loading, setL]   = useState(true)
  const [open, setOpen]   = useState(null)
  const [filter, setF]    = useState('all')

  const load = async () => {
    try { const r = await getExecutions(); setLogs(r.data) }
    finally { setL(false) }
  }
  useEffect(() => { load(); const t = setInterval(load, 10000); return () => clearInterval(t) }, [])

  const rows   = logs.filter(l => filter==='pass' ? l.exit_code===0 : filter==='fail' ? l.exit_code!==0 : true)
  const passes = logs.filter(l => l.exit_code===0).length
  const fails  = logs.filter(l => l.exit_code!==0).length

  return (
    <div>
      <div style={{ display:'flex', alignItems:'center', justifyContent:'space-between', marginBottom:22, gap:12, flexWrap:'wrap' }}>
        <div>
          <h1 style={{ fontSize:19, fontWeight:600, letterSpacing:'-.4px', marginBottom:2 }}>Logs</h1>
          <p style={{ fontSize:12.5, color:'var(--t3)' }}>Refreshes every 10s · {logs.length} runs</p>
        </div>

        {/* Filter */}
        <div style={{ display:'flex', background:'var(--surface)', border:'1px solid var(--border)', borderRadius:'var(--r-md)', padding:3, gap:2 }}>
          {[
            { k:'all',  l:`All (${logs.length})` },
            { k:'pass', l:`✓ ${passes}` },
            { k:'fail', l:`✕ ${fails}` },
          ].map(({k,l})=>(
            <button key={k} onClick={()=>setF(k)} style={{
              background: filter===k ? 'var(--elevated)' : 'transparent',
              border:`1px solid ${filter===k?'var(--border-hi)':'transparent'}`,
              borderRadius: 6, padding:'4px 12px',
              fontSize:12, fontWeight: filter===k?500:400,
              color: filter===k?'var(--t1)':'var(--t2)',
              cursor:'pointer', fontFamily:'inherit', transition:'all .14s',
            }}>{l}</button>
          ))}
        </div>
      </div>

      {loading && (
        <div style={{ display:'flex', flexDirection:'column', gap:5 }}>
          {[1,2,3,4].map(i=><div key={i} className="skel" style={{ height:52 }}/>)}
        </div>
      )}

      {!loading && !rows.length && (
        <div style={{ textAlign:'center', padding:'52px 20px', border:'1px dashed var(--border)', borderRadius:'var(--r-lg)', color:'var(--t3)', fontSize:13 }}>
          No executions yet
        </div>
      )}

      <div style={{ display:'flex', flexDirection:'column', gap:4 }}>
        {rows.map((log, i) => {
          const ok   = log.exit_code === 0
          const isOp = open === log.id
          const dur  = log.started_at && log.ended_at
            ? ((new Date(log.ended_at)-new Date(log.started_at))/1000).toFixed(1)+'s'
            : '—'

          return (
            <div key={log.id} className={`card a-up d${Math.min(i+1,6)}`}
              onClick={()=>setOpen(isOp?null:log.id)}
              style={{
                cursor:'pointer', overflow:'hidden',
                borderColor: isOp ? (ok?'rgba(61,214,140,.3)':'rgba(240,107,107,.3)') : 'var(--border)',
              }}>

              <div style={{ display:'flex', alignItems:'center', gap:10, padding:'10px 13px' }}>
                {/* Status icon */}
                <div style={{
                  width:22, height:22, borderRadius:6, flexShrink:0,
                  background: ok?'var(--green-dim)':'var(--red-dim)',
                  display:'flex', alignItems:'center', justifyContent:'center',
                  fontSize:11, fontWeight:700,
                  color: ok?'var(--green)':'var(--red)',
                }}>
                  {ok?'✓':'✕'}
                </div>

                <div style={{ flex:1, minWidth:0 }}>
                  <span style={{ fontWeight:500, fontSize:13 }}>{log.job_name}</span>
                  <span style={{ fontFamily:"'JetBrains Mono',monospace", fontSize:11, color:'var(--t3)', marginLeft:8 }}>
                    {new Date(log.started_at).toLocaleString([], { month:'short', day:'numeric', hour:'2-digit', minute:'2-digit' })}
                  </span>
                </div>

                <div style={{ display:'flex', alignItems:'center', gap:10, flexShrink:0 }}>
                  <span style={{ fontFamily:"'JetBrains Mono',monospace", fontSize:11, color:'var(--t3)' }}>{dur}</span>
                  <span style={{ fontFamily:"'JetBrains Mono',monospace", fontSize:11, color:'var(--t3)' }}>CPU {log.cpu_used}%</span>
                  <span className={`badge ${ok?'b-green':'b-red'}`}>exit {log.exit_code}</span>
                  <svg width={11} height={11} viewBox="0 0 24 24" fill="none"
                    stroke="var(--t3)" strokeWidth="2"
                    style={{ transform:isOp?'rotate(180deg)':'none', transition:'transform .2s', flexShrink:0 }}>
                    <polyline points="6 9 12 15 18 9"/>
                  </svg>
                </div>
              </div>

              {isOp && (
                <div className="a-in" style={{ borderTop:'1px solid var(--border)', padding:'12px 13px', display:'flex', flexDirection:'column', gap:10 }}>
                  {[
                    { l:'stdout', c:log.stdout, col:'var(--green)' },
                    { l:'stderr', c:log.stderr, col:'var(--red)' },
                  ].filter(x=>x.c).map(({l,c,col})=>(
                    <div key={l}>
                      <p style={{ fontSize:10, fontWeight:600, textTransform:'uppercase', letterSpacing:'.08em', color:col, marginBottom:5 }}>{l}</p>
                      <pre style={{
                        fontFamily:"'JetBrains Mono',monospace", fontSize:12,
                        background:'var(--bg)', borderRadius:'var(--r-md)',
                        padding:'9px 12px', margin:0, color:col,
                        overflowX:'auto', lineHeight:1.6, whiteSpace:'pre-wrap', wordBreak:'break-all',
                      }}>{c}</pre>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )
        })}
      </div>
    </div>
  )
}