import { useState, useEffect } from 'react'
import { createJob, updateJob, generateCron } from '../api'

const BLANK = {
  name:'', command:'', job_type:'shell',
  http_url:'', http_method:'GET', http_headers:'{}', http_body:'',
  cron_expr:'', enabled:1, depends_on:'',
  retry_count:0, retry_delay:60,
  notify_on_fail:0, notify_on_recover:0
}

const Field = ({ label, children }) => (
  <div>
    <label className="lbl">{label}</label>
    {children}
  </div>
)

const METHODS = ['GET','POST','PUT','PATCH','DELETE','HEAD']

export default function JobModal({ job, jobs, onClose, onSaved }) {
  const [form, setForm]   = useState(job ? { ...BLANK, ...job, depends_on: job.depends_on||'' } : BLANK)
  const [ai, setAi]       = useState({ text:'', loading:false, hint:'', ok:null })
  const [saving, setSaving] = useState(false)
  const [ready, setReady] = useState(false)
  const [tab, setTab]     = useState(job?.job_type || 'shell')

  useEffect(() => { requestAnimationFrame(() => setReady(true)) }, [])

  const close = () => { setReady(false); setTimeout(onClose, 180) }
  const set   = (k,v) => setForm(f => ({ ...f, [k]:v }))

  const switchTab = (t) => {
    setTab(t); set('job_type', t)
  }

  const runAI = async () => {
    if (!ai.text.trim()) return
    setAi(a => ({ ...a, loading:true, hint:'', ok:null }))
    try {
      const r = await generateCron(ai.text)
      set('cron_expr', r.data.cron)
      setAi(a => ({ ...a, loading:false, hint:r.data.explanation, ok:true }))
    } catch {
      setAi(a => ({ ...a, loading:false, hint:'AI unavailable — enter manually', ok:false }))
    }
  }

  const save = async () => {
    if (!form.name.trim() || !form.cron_expr.trim()) {
      alert('Name and cron expression are required'); return
    }
    if (form.job_type === 'shell' && !form.command.trim()) {
      alert('Command is required for shell jobs'); return
    }
    if (form.job_type === 'http' && !form.http_url.trim()) {
      alert('URL is required for HTTP jobs'); return
    }
    setSaving(true)
    try {
      const p = { ...form, depends_on: form.depends_on || null, enabled: form.enabled ? 1 : 0 }
      job ? await updateJob(job.id, p) : await createJob(p)
      onSaved()
    } catch (e) { alert(e.message); setSaving(false) }
  }

  const T = ({ k, label }) => (
    <button onClick={() => switchTab(k)} style={{
      flex:1, padding:'7px 0', borderRadius:'var(--r-sm)',
      fontSize:12.5, fontWeight:500, cursor:'pointer', fontFamily:'inherit',
      border:'none', transition:'all .14s',
      background: tab===k ? 'var(--elevated)' : 'transparent',
      color: tab===k ? 'var(--t1)' : 'var(--t2)',
    }}>{label}</button>
  )

  return (
    <div style={{
      position:'fixed', inset:0, zIndex:100,
      background: ready ? 'rgba(0,0,0,.65)' : 'transparent',
      backdropFilter: ready ? 'blur(4px)' : 'none',
      transition:'all .18s',
      display:'flex', alignItems:'center', justifyContent:'center', padding:16,
    }} onClick={close}>

      <div onClick={e=>e.stopPropagation()} className={ready?'a-pop':''}
        style={{
          width:'100%', maxWidth:460,
          background:'var(--surface)',
          border:'1px solid var(--border-hi)',
          borderRadius:'var(--r-xl)', overflow:'hidden',
          boxShadow:'0 24px 60px rgba(0,0,0,.6)',
          opacity: ready ? 1 : 0,
        }}>

        {/* Header */}
        <div style={{
          display:'flex', alignItems:'center', justifyContent:'space-between',
          padding:'13px 16px 12px', borderBottom:'1px solid var(--border)',
        }}>
          <div style={{ display:'flex', alignItems:'center', gap:9 }}>
            <div style={{
              width:27, height:27, borderRadius:'var(--r-sm)',
              background:'var(--accent-dim)',
              display:'flex', alignItems:'center', justifyContent:'center',
            }}>
              <svg width={13} height={13} viewBox="0 0 24 24" fill="none" stroke="var(--accent-lt)" strokeWidth="2">
                <circle cx="12" cy="12" r="10"/><polyline points="12,6 12,12 16,14"/>
              </svg>
            </div>
            <div>
              <p style={{ fontWeight:600, fontSize:13.5, color:'var(--t1)', lineHeight:1.2 }}>
                {job ? 'Edit Job' : 'New Job'}
              </p>
              <p style={{ fontSize:11, color:'var(--t3)' }}>
                {job ? `ID #${job.id}` : 'Schedule a command or HTTP request'}
              </p>
            </div>
          </div>
          <button className="btn-ico" onClick={close}>
            <svg width={13} height={13} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M18 6 6 18M6 6l12 12"/>
            </svg>
          </button>
        </div>

        {/* Body */}
        <div style={{ padding:'14px 16px', display:'flex', flexDirection:'column', gap:13, maxHeight:'calc(92vh - 120px)', overflowY:'auto' }}>

          {/* Job name */}
          <Field label="Job Name">
            <input className="inp" value={form.name}
              onChange={e=>set('name',e.target.value)} placeholder="Daily Backup" />
          </Field>

          {/* Type tabs */}
          <div>
            <label className="lbl">Job Type</label>
            <div style={{
              display:'flex', background:'var(--bg)',
              border:'1px solid var(--border)', borderRadius:'var(--r-md)', padding:3, gap:2
            }}>
              <T k="shell" label="🖥  Shell Command" />
              <T k="http"  label="🌐  HTTP Request" />
            </div>
          </div>

          {/* Shell fields */}
          {tab === 'shell' && (
            <Field label="Command">
              <input className="inp mono" value={form.command}
                onChange={e=>set('command',e.target.value)} placeholder="/usr/bin/backup.sh" />
            </Field>
          )}

          {/* HTTP fields */}
          {tab === 'http' && (
            <>
              <Field label="URL">
                <input className="inp" value={form.http_url}
                  onChange={e=>set('http_url',e.target.value)} placeholder="https://api.example.com/ping" />
              </Field>
              <div style={{ display:'grid', gridTemplateColumns:'120px 1fr', gap:10 }}>
                <Field label="Method">
                  <select className="inp" value={form.http_method} onChange={e=>set('http_method',e.target.value)}>
                    {METHODS.map(m => <option key={m}>{m}</option>)}
                  </select>
                </Field>
                <Field label="Headers (JSON)">
                  <input className="inp mono" value={form.http_headers}
                    onChange={e=>set('http_headers',e.target.value)} placeholder='{"Authorization":"Bearer ..."}' />
                </Field>
              </div>
              <Field label="Request Body">
                <textarea className="inp mono" value={form.http_body}
                  onChange={e=>set('http_body',e.target.value)}
                  placeholder='{"key": "value"}'
                  style={{ height:72, resize:'vertical', lineHeight:1.5 }} />
              </Field>
            </>
          )}

          {/* AI + Cron */}
          <div style={{
            background:'rgba(91,95,199,.07)', border:'1px solid rgba(91,95,199,.18)',
            borderRadius:'var(--r-md)', padding:11,
          }}>
            <p style={{ fontSize:10.5, fontWeight:600, color:'var(--accent-lt)',
              textTransform:'uppercase', letterSpacing:'.07em', marginBottom:8 }}>
              ✦ AI Cron Generator
            </p>
            <div style={{ display:'flex', gap:6, marginBottom: ai.hint ? 8 : 0 }}>
              <input className="inp" value={ai.text}
                onChange={e=>setAi(a=>({...a,text:e.target.value}))}
                onKeyDown={e=>e.key==='Enter'&&runAI()}
                placeholder='"every day at midnight"'
                style={{ flex:1 }}
              />
              <button className="btn btn-p" onClick={runAI} disabled={ai.loading}
                style={{ padding:'7px 12px', minWidth:72 }}>
                {ai.loading
                  ? <svg width={12} height={12} viewBox="0 0 24 24" fill="none" stroke="#fff" strokeWidth="2.5"
                      style={{ animation:'spin .7s linear infinite' }}>
                      <path d="M12 2v4M12 18v4M4.93 4.93l2.83 2.83M16.24 16.24l2.83 2.83M2 12h4M18 12h4M4.93 19.07l2.83-2.83M16.24 7.76l2.83-2.83"/>
                    </svg>
                  : 'Generate'}
              </button>
            </div>
            {ai.hint && (
              <p className="a-in" style={{
                fontSize:11.5, fontFamily:"'JetBrains Mono',monospace",
                color: ai.ok ? 'var(--green)' : 'var(--red)', paddingLeft:2,
              }}>
                {ai.ok?'✓ ':'✗ '}{ai.hint}
              </p>
            )}
          </div>

          <Field label="Cron Expression">
            <input className="inp mono" value={form.cron_expr}
              onChange={e=>set('cron_expr',e.target.value)} placeholder="0 9 * * 1-5" />
          </Field>

          <div style={{ display:'grid', gridTemplateColumns:'1fr 1fr', gap:10 }}>
            <Field label="Retry Count">
              <input className="inp" type="number" min="0"
                value={form.retry_count} onChange={e=>set('retry_count',+e.target.value)} />
            </Field>
            <Field label="Retry Delay (s)">
              <input className="inp" type="number" min="0"
                value={form.retry_delay} onChange={e=>set('retry_delay',+e.target.value)} />
            </Field>
          </div>

          <Field label="Depends On">
            <select className="inp" value={form.depends_on||''} onChange={e=>set('depends_on',e.target.value)}>
              <option value="">None</option>
              {jobs.filter(j=>j.id!==job?.id).map(j=>(
                <option key={j.id} value={j.id}>{j.name}</option>
              ))}
            </select>
          </Field>

          {/* Notifications */}
          <div>
            <label className="lbl">Notifications</label>
            <div style={{
              background:'var(--elevated)', borderRadius:'var(--r-md)', overflow:'hidden',
              border:'1px solid var(--border)',
            }}>
              {[
                { k:'notify_on_fail',    label:'Notify on failure',  sub:'Get alerted when this job fails' },
                { k:'notify_on_recover', label:'Notify on recovery', sub:'Get alerted when job recovers after failure' },
              ].map(({ k, label, sub }, i) => (
                <div key={k} style={{
                  display:'flex', alignItems:'center', justifyContent:'space-between',
                  padding:'10px 12px',
                  borderTop: i > 0 ? '1px solid var(--border)' : 'none',
                }}>
                  <div>
                    <p style={{ fontSize:13, fontWeight:500, color:'var(--t1)', marginBottom:1 }}>{label}</p>
                    <p style={{ fontSize:11.5, color:'var(--t3)' }}>{sub}</p>
                  </div>
                  <div className={`tog ${form[k]?'on':''}`}
                    onClick={() => set(k, form[k] ? 0 : 1)} />
                </div>
              ))}
            </div>
          </div>

          {/* Enabled */}
          <div style={{
            display:'flex', alignItems:'center', justifyContent:'space-between',
            background:'var(--elevated)', borderRadius:'var(--r-md)', padding:'10px 12px',
            border:'1px solid var(--border)',
          }}>
            <div>
              <p style={{ fontSize:13, fontWeight:500, color:'var(--t1)', marginBottom:1 }}>
                {form.enabled ? 'Enabled' : 'Disabled'}
              </p>
              <p style={{ fontSize:11.5, color:'var(--t3)' }}>
                {form.enabled ? 'Will run on schedule' : 'Paused — will not run'}
              </p>
            </div>
            <div className={`tog ${form.enabled?'on':''}`}
              onClick={() => set('enabled', form.enabled ? 0 : 1)} />
          </div>
        </div>

        {/* Footer */}
        <div style={{
          display:'flex', justifyContent:'flex-end', gap:8,
          padding:'11px 16px', borderTop:'1px solid var(--border)',
          background:'var(--bg2)',
        }}>
          <button className="btn btn-g" onClick={close}>Cancel</button>
          <button className="btn btn-p" onClick={save} disabled={saving} style={{ minWidth:92 }}>
            {saving ? 'Saving…' : job ? 'Save Changes' : 'Create Job'}
          </button>
        </div>
      </div>
    </div>
  )
}