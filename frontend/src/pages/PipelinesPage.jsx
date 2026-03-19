import { useEffect, useState } from 'react'
import { getPipelines, createPipeline, updatePipeline,
         deletePipeline, runPipeline, getPipelineRuns, getJobs } from '../api'

export default function PipelinesPage() {
  const [pipelines, setPipelines] = useState([])
  const [jobs, setJobs]           = useState([])
  const [loading, setLoading]     = useState(true)
  const [error, setError]         = useState('')   // BUG FIX: error state added
  const [modal, setModal]         = useState(false)
  const [editing, setEditing]     = useState(null)
  const [runs, setRuns]           = useState({})
  const [running, setRunning]     = useState({})

  const load = async () => {
    try {
      // BUG FIX: was no error handling — failures left page stuck loading silently
      const [p, j] = await Promise.all([getPipelines(), getJobs()])
      setPipelines(p.data)
      setJobs(j.data)
      setError('')
    } catch (e) {
      setError('Failed to load: ' + (e.response?.data?.error || e.message))
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { load() }, [])

  const del = async (id) => {
    if (!confirm('Delete pipeline?')) return
    try { await deletePipeline(id); load() }
    catch (e) { alert('Delete failed: ' + (e.response?.data?.error || e.message)) }
  }

  const run = async (id) => {
    setRunning(r => ({ ...r, [id]: true }))
    try {
      await runPipeline(id)
      // Poll runs after a short delay to pick up the result
      setTimeout(async () => {
        try {
          const r2 = await getPipelineRuns(id)
          setRuns(prev => ({ ...prev, [id]: r2.data }))
        } catch {}
      }, 3000)
      setTimeout(async () => {
        try {
          const r3 = await getPipelineRuns(id)
          setRuns(prev => ({ ...prev, [id]: r3.data }))
        } catch {}
      }, 8000)
    } catch (e) { alert('Run failed: ' + (e.response?.data?.error || e.message)) }
    setRunning(r => ({ ...r, [id]: false }))
  }

  const toggleRuns = async (id) => {
    if (runs[id]) { setRuns(r => ({ ...r, [id]: null })); return }
    try {
      const r = await getPipelineRuns(id)
      setRuns(prev => ({ ...prev, [id]: r.data }))
    } catch (e) { alert('Failed to load runs: ' + e.message) }
  }

  const statusColor = s =>
    s === 'success' ? 'var(--green)' :
    s === 'failed'  ? 'var(--red)'   :
    s === 'running' ? 'var(--amber)' : 'var(--t3)'

  return (
    <div>
      <div style={{ display:'flex', alignItems:'center', justifyContent:'space-between', marginBottom:22 }}>
        <div>
          <h1 style={{ fontSize:19, fontWeight:600, letterSpacing:'-.4px', marginBottom:2 }}>Pipelines</h1>
          <p style={{ fontSize:12.5, color:'var(--t3)' }}>
            Chain jobs together — runs in sequence, stops on failure
          </p>
        </div>
        <button className="btn btn-p" onClick={() => { setEditing(null); setModal(true) }}>
          <svg width={12} height={12} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5">
            <path d="M12 5v14M5 12h14"/>
          </svg>
          New Pipeline
        </button>
      </div>

      {error && (
        <div style={{
          padding:'9px 12px', borderRadius:'var(--r-md)', marginBottom:14,
          background:'var(--red-dim)', color:'var(--red)',
          fontSize:12.5, borderLeft:'3px solid var(--red)'
        }}>{error}</div>
      )}

      {loading && (
        <div style={{ display:'flex', flexDirection:'column', gap:6 }}>
          {[1,2].map(i => <div key={i} className="skel" style={{ height:72 }}/>)}
        </div>
      )}

      {!loading && !error && !pipelines.length && (
        <div style={{ textAlign:'center', padding:'52px 20px',
          border:'1px dashed var(--border)', borderRadius:'var(--r-lg)' }}>
          <p style={{ fontWeight:500, marginBottom:4 }}>No pipelines yet</p>
          <p style={{ fontSize:12.5, color:'var(--t3)', marginBottom:18 }}>
            Chain multiple jobs to run in sequence
          </p>
          <button className="btn btn-p" onClick={() => { setEditing(null); setModal(true) }}>
            + New Pipeline
          </button>
        </div>
      )}

      <div style={{ display:'flex', flexDirection:'column', gap:8 }}>
        {pipelines.map((p, i) => {
          const steps    = JSON.parse(p.steps || '[]')
          const jobNames = steps.map(s => jobs.find(j => j.id === s.job_id)?.name || `#${s.job_id}`)

          return (
            <div key={p.id} className={`card a-up d${Math.min(i+1,4)}`} style={{ overflow:'hidden' }}>
              <div style={{ display:'flex', alignItems:'center', gap:12, padding:'12px 14px' }}>
                <div style={{ flex:1, minWidth:0 }}>
                  <div style={{ fontWeight:600, fontSize:14, marginBottom:4 }}>{p.name}</div>
                  <div style={{ display:'flex', alignItems:'center', gap:4, flexWrap:'wrap' }}>
                    {jobNames.map((name, idx) => (
                      <span key={idx} style={{ display:'flex', alignItems:'center', gap:4 }}>
                        <span style={{
                          fontSize:11, padding:'2px 8px', borderRadius:4,
                          background:'var(--elevated)', color:'var(--t2)',
                          fontFamily:"'JetBrains Mono',monospace", whiteSpace:'nowrap'
                        }}>{name}</span>
                        {idx < jobNames.length - 1 && (
                          <svg width={10} height={10} viewBox="0 0 24 24" fill="none"
                            stroke="var(--t3)" strokeWidth="2">
                            <path d="M5 12h14M12 5l7 7-7 7"/>
                          </svg>
                        )}
                      </span>
                    ))}
                    {steps.length === 0 && (
                      <span style={{ fontSize:11, color:'var(--t3)' }}>No steps yet</span>
                    )}
                  </div>
                </div>

                <div style={{ display:'flex', gap:4, flexShrink:0 }}>
                  <button className="btn-ico" onClick={() => run(p.id)}
                    disabled={running[p.id]} title="Run pipeline"
                    style={{ color: running[p.id] ? 'var(--accent)' : 'var(--t3)' }}>
                    {running[p.id]
                      ? <svg width={13} height={13} viewBox="0 0 24 24" fill="none"
                          stroke="currentColor" strokeWidth="2"
                          style={{ animation:'spin .7s linear infinite' }}>
                          <path d="M12 2v4M12 18v4M4.93 4.93l2.83 2.83M16.24 16.24l2.83 2.83M2 12h4M18 12h4M4.93 19.07l2.83-2.83M16.24 7.76l2.83-2.83"/>
                        </svg>
                      : <svg width={13} height={13} viewBox="0 0 24 24" fill="none"
                          stroke="currentColor" strokeWidth="1.8">
                          <polygon points="5,3 19,12 5,21 5,3"/>
                        </svg>
                    }
                  </button>

                  <button className="btn-ico" onClick={() => toggleRuns(p.id)}
                    title="View run history" style={{ color:'var(--t3)' }}>
                    <svg width={13} height={13} viewBox="0 0 24 24" fill="none"
                      stroke="currentColor" strokeWidth="1.8">
                      <circle cx="12" cy="12" r="10"/>
                      <polyline points="12,6 12,12 16,14"/>
                    </svg>
                  </button>

                  <button className="btn-ico"
                    onClick={() => { setEditing(p); setModal(true) }} title="Edit">
                    <svg width={13} height={13} viewBox="0 0 24 24" fill="none"
                      stroke="currentColor" strokeWidth="1.8">
                      <path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"/>
                      <path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4z"/>
                    </svg>
                  </button>

                  <button className="btn-ico" onClick={() => del(p.id)} title="Delete"
                    onMouseOver={e => e.currentTarget.style.color = 'var(--red)'}
                    onMouseOut={e => e.currentTarget.style.color = 'var(--t3)'}>
                    <svg width={13} height={13} viewBox="0 0 24 24" fill="none"
                      stroke="currentColor" strokeWidth="1.8">
                      <polyline points="3 6 5 6 21 6"/>
                      <path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6M10 11v6M14 11v6M9 6V4h6v2"/>
                    </svg>
                  </button>
                </div>
              </div>

              {runs[p.id] && runs[p.id].length > 0 && (
                <div className="a-in" style={{ borderTop:'1px solid var(--border)',
                  padding:'10px 14px', display:'flex', flexDirection:'column', gap:6 }}>
                  <p style={{ fontSize:11, fontWeight:600, color:'var(--t2)',
                    textTransform:'uppercase', letterSpacing:'.06em', marginBottom:2 }}>
                    Recent Runs
                  </p>
                  {runs[p.id].slice(0,5).map(run => {
                    const results = JSON.parse(run.step_results || '[]')
                    return (
                      <div key={run.id} style={{
                        display:'flex', alignItems:'center', gap:10, padding:'7px 10px',
                        background:'var(--elevated)', borderRadius:'var(--r-md)'
                      }}>
                        <div style={{ width:7, height:7, borderRadius:'50%',
                          background: statusColor(run.status), flexShrink:0 }}/>
                        <span style={{ fontFamily:"'JetBrains Mono',monospace", fontSize:11, color:'var(--t3)' }}>
                          {new Date(run.started_at).toLocaleString([],
                            { month:'short', day:'numeric', hour:'2-digit', minute:'2-digit' })}
                        </span>
                        <span className={`badge ${run.status==='success'?'b-green':run.status==='failed'?'b-red':'b-amber'}`}>
                          {run.status}
                        </span>
                        <div style={{ display:'flex', gap:4, marginLeft:4 }}>
                          {results.map((r, idx) => (
                            <div key={idx} style={{
                              width:16, height:16, borderRadius:3,
                              background: r.exit_code===0 ? 'var(--green)' : 'var(--red)',
                            }} title={`${r.job_name}: exit ${r.exit_code}`} />
                          ))}
                        </div>
                      </div>
                    )
                  })}
                </div>
              )}

              {runs[p.id] && runs[p.id].length === 0 && (
                <div style={{ borderTop:'1px solid var(--border)', padding:'10px 14px' }}>
                  <p style={{ fontSize:12, color:'var(--t3)' }}>No runs yet</p>
                </div>
              )}
            </div>
          )
        })}
      </div>

      {modal && (
        <PipelineModal
          pipeline={editing}
          jobs={jobs}
          onClose={() => setModal(false)}
          onSaved={() => { setModal(false); load() }}
        />
      )}
    </div>
  )
}

function PipelineModal({ pipeline, jobs, onClose, onSaved }) {
  const [name,   setName]   = useState(pipeline?.name || '')
  const [steps,  setSteps]  = useState(pipeline ? JSON.parse(pipeline.steps || '[]') : [])
  const [saving, setSaving] = useState(false)
  const [ready,  setReady]  = useState(false)

  useEffect(() => { requestAnimationFrame(() => setReady(true)) }, [])
  const close = () => { setReady(false); setTimeout(onClose, 180) }

  const addStep    = ()      => setSteps(s => [...s, { job_id:'', stop_on_fail:true }])
  const removeStep = (i)     => setSteps(s => s.filter((_, j) => j !== i))
  const setStep    = (i,k,v) => setSteps(s => s.map((st,j) => j===i ? {...st,[k]:v} : st))
  const moveUp     = (i)     => { if (i===0) return; setSteps(s => { const n=[...s]; [n[i-1],n[i]]=[n[i],n[i-1]]; return n }) }
  const moveDown   = (i)     => { if (i===steps.length-1) return; setSteps(s => { const n=[...s]; [n[i],n[i+1]]=[n[i+1],n[i]]; return n }) }

  const save = async () => {
    if (!name.trim()) { alert('Pipeline name required'); return }
    if (steps.some(s => !s.job_id)) { alert('All steps must have a job selected'); return }
    setSaving(true)
    try {
      const data = { name, steps, enabled:1 }
      pipeline ? await updatePipeline(pipeline.id, data) : await createPipeline(data)
      onSaved()
    } catch (e) {
      alert(e.response?.data?.error || e.message)
      setSaving(false)
    }
  }

  return (
    <div style={{
      position:'fixed', inset:0, zIndex:100,
      background: ready ? 'rgba(0,0,0,.65)' : 'transparent',
      backdropFilter: ready ? 'blur(4px)' : 'none',
      transition:'all .18s',
      display:'flex', alignItems:'center', justifyContent:'center', padding:16
    }} onClick={close}>
      <div onClick={e => e.stopPropagation()} className={ready ? 'a-pop' : ''}
        style={{
          width:'100%', maxWidth:480,
          background:'var(--surface)', border:'1px solid var(--border-hi)',
          borderRadius:'var(--r-xl)', overflow:'hidden',
          boxShadow:'0 24px 60px rgba(0,0,0,.6)', opacity: ready ? 1 : 0
        }}>
        <div style={{ display:'flex', alignItems:'center', justifyContent:'space-between',
          padding:'13px 16px', borderBottom:'1px solid var(--border)' }}>
          <div>
            <p style={{ fontWeight:600, fontSize:14 }}>{pipeline ? 'Edit Pipeline' : 'New Pipeline'}</p>
            <p style={{ fontSize:11, color:'var(--t3)' }}>Jobs run in order — stops on first failure</p>
          </div>
          <button className="btn-ico" onClick={close}>
            <svg width={13} height={13} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M18 6 6 18M6 6l12 12"/>
            </svg>
          </button>
        </div>

        <div style={{ padding:'14px 16px', display:'flex', flexDirection:'column',
          gap:14, maxHeight:'calc(90vh - 120px)', overflowY:'auto' }}>
          <div>
            <label className="lbl">Pipeline Name</label>
            <input className="inp" value={name}
              onChange={e => setName(e.target.value)} placeholder="Deploy Production" />
          </div>

          <div>
            <label className="lbl">Steps ({steps.length})</label>
            <div style={{ display:'flex', flexDirection:'column', gap:6 }}>
              {steps.map((step, i) => (
                <div key={i} style={{
                  display:'flex', alignItems:'center', gap:8, padding:'8px 10px',
                  background:'var(--elevated)', borderRadius:'var(--r-md)',
                  border:'1px solid var(--border)'
                }}>
                  <div style={{
                    width:20, height:20, borderRadius:'50%',
                    background:'var(--accent-dim)', color:'var(--accent-lt)',
                    display:'flex', alignItems:'center', justifyContent:'center',
                    fontSize:10, fontWeight:700, flexShrink:0
                  }}>{i + 1}</div>

                  <select className="inp" value={step.job_id}
                    onChange={e => setStep(i, 'job_id', +e.target.value)} style={{ flex:1 }}>
                    <option value="">Select a job…</option>
                    {jobs.map(j => <option key={j.id} value={j.id}>{j.name}</option>)}
                  </select>

                  <label style={{ display:'flex', alignItems:'center', gap:4,
                    fontSize:11, color:'var(--t3)', cursor:'pointer', flexShrink:0 }}>
                    <input type="checkbox" checked={step.stop_on_fail !== false}
                      onChange={e => setStep(i, 'stop_on_fail', e.target.checked)}
                      style={{ accentColor:'var(--accent)' }}
                    />
                    stop on fail
                  </label>

                  <div style={{ display:'flex', flexDirection:'column', gap:1 }}>
                    <button className="btn-ico" onClick={() => moveUp(i)}
                      style={{ padding:2, opacity: i===0?0.3:1 }}>
                      <svg width={10} height={10} viewBox="0 0 24 24" fill="none"
                        stroke="currentColor" strokeWidth="2.5"><polyline points="18,15 12,9 6,15"/></svg>
                    </button>
                    <button className="btn-ico" onClick={() => moveDown(i)}
                      style={{ padding:2, opacity: i===steps.length-1?0.3:1 }}>
                      <svg width={10} height={10} viewBox="0 0 24 24" fill="none"
                        stroke="currentColor" strokeWidth="2.5"><polyline points="6,9 12,15 18,9"/></svg>
                    </button>
                  </div>

                  <button className="btn-ico" onClick={() => removeStep(i)}
                    onMouseOver={e => e.currentTarget.style.color='var(--red)'}
                    onMouseOut={e => e.currentTarget.style.color='var(--t3)'}>
                    <svg width={12} height={12} viewBox="0 0 24 24" fill="none"
                      stroke="currentColor" strokeWidth="2"><path d="M18 6 6 18M6 6l12 12"/></svg>
                  </button>
                </div>
              ))}

              <button className="btn btn-g" onClick={addStep}
                style={{ alignSelf:'flex-start', padding:'6px 14px', fontSize:12 }}>
                + Add Step
              </button>
            </div>
          </div>
        </div>

        <div style={{ display:'flex', justifyContent:'flex-end', gap:8,
          padding:'11px 16px', borderTop:'1px solid var(--border)', background:'var(--bg2)' }}>
          <button className="btn btn-g" onClick={close}>Cancel</button>
          <button className="btn btn-p" onClick={save} disabled={saving} style={{ minWidth:100 }}>
            {saving ? 'Saving…' : pipeline ? 'Save Changes' : 'Create Pipeline'}
          </button>
        </div>
      </div>
    </div>
  )
}
