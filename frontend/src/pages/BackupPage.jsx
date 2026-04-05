import { useState, useRef } from 'react'
import { exportBackup, importBackup } from '../api'

function BackupCard({ icon, title, desc, action }) {
  return (
    <div className="card section-card a-up" style={{ display:'flex', flexDirection:'column', gap:16 }}>
      <div style={{ fontSize:28, filter:'drop-shadow(0 10px 24px rgba(63,140,255,.14))' }}>{icon}</div>
      <div>
        <h3 style={{ fontSize:15, fontWeight:600, marginBottom:5 }}>{title}</h3>
        <p style={{ fontSize:12.5, color:'var(--t3)', lineHeight:1.6 }}>{desc}</p>
      </div>
      {action}
    </div>
  )
}

export default function BackupPage() {
  const [importing, setImporting] = useState(false)
  const [exporting, setExporting] = useState(false)
  const [result, setResult]       = useState(null)
  const fileRef = useRef(null)

  const handleExport = async () => {
    setExporting(true); setResult(null)
    try {
      const r    = await exportBackup()
      const blob = new Blob([JSON.stringify(r.data, null, 2)], { type:'application/json' })
      const url  = URL.createObjectURL(blob)
      const a    = document.createElement('a')
      a.href     = url
      a.download = `cronmanager-backup-${new Date().toISOString().slice(0,10)}.json`
      a.click()
      URL.revokeObjectURL(url)
      setResult({ ok:true, msg:`Exported ${r.data.count} jobs` })
    } catch (e) {
      setResult({ ok:false, msg:'Export failed: ' + (e.response?.data?.error || e.message) })
    }
    setExporting(false)
  }

  const handleFileChange = async (e) => {
    const file = e.target.files[0]
    if (!file) return
    setImporting(true); setResult(null)
    try {
      const text = await file.text()
      const data = JSON.parse(text)
      if (!data.jobs || !Array.isArray(data.jobs)) {
        setResult({ ok:false, msg:'Invalid format — missing jobs array' })
        setImporting(false)
        if (fileRef.current) fileRef.current.value = ''
        return
      }
      const r = await importBackup(data)
      setResult({
        ok: r.data.imported > 0,
        msg: `Imported ${r.data.imported} jobs`
          + (r.data.errors?.length ? ` (${r.data.errors.length} errors)` : '')
      })
    } catch (err) {
      setResult({ ok:false, msg:'Import failed: ' + (err.response?.data?.error || err.message) })
    }
    setImporting(false)
    if (fileRef.current) fileRef.current.value = ''
  }

  return (
    <div className="page-stack">
      <div className="hero-panel a-up">
        <div className="page-header" style={{ marginBottom: 0 }}>
          <div>
            <h1 className="page-title">Backup & Restore</h1>
            <p className="page-subtitle">
              Export jobs to portable JSON, or restore them into a safe disabled state
              before reviewing and enabling them again.
            </p>
          </div>
        </div>
      </div>

      {result && (
        <div className="a-up" style={{
          padding:'10px 14px', borderRadius:'var(--r-md)', marginBottom:20,
          background: result.ok ? 'var(--green-dim)' : 'var(--red-dim)',
          color: result.ok ? 'var(--green)' : 'var(--red)',
          borderLeft: `3px solid ${result.ok ? 'var(--green)' : 'var(--red)'}`,
          fontSize:13
        }}>
          {result.ok ? '✓ ' : '✗ '}{result.msg}
        </div>
      )}

      {/* Single hidden input at top level with ref */}
      <input
        ref={fileRef}
        type="file"
        accept=".json"
        style={{ display:'none' }}
        onChange={handleFileChange}
      />

      <div style={{ display:'grid', gridTemplateColumns:'1fr 1fr', gap:14 }}>
        <BackupCard
          icon="📤"
          title="Export Jobs"
          desc="Download all your jobs as a JSON file. Use this to back up your config or migrate to another server."
          action={
            <button className="btn btn-p" onClick={handleExport}
              disabled={exporting} style={{ alignSelf:'flex-start' }}>
              {exporting ? 'Exporting…' : 'Export JSON'}
            </button>
          }
        />
        <BackupCard
          icon="📥"
          title="Import Jobs"
          desc="Restore jobs from a backup file. Imported jobs start disabled so you can review before enabling."
          action={
            <button className="btn btn-p"
              onClick={() => fileRef.current?.click()}
              disabled={importing}
              style={{ alignSelf:'flex-start' }}>
              {importing ? 'Importing…' : 'Choose File'}
            </button>
          }
        />
      </div>

      <div className="card section-card a-up d2">
        <div className="section-header">
          <h3 className="section-title">Expected Backup Format</h3>
        </div>
        <pre style={{
          fontFamily:"'JetBrains Mono',monospace", fontSize:12,
          background:'var(--bg)', borderRadius:'var(--r-md)',
          padding:'10px 14px', color:'var(--accent-lt)',
          overflowX:'auto', marginBottom:16
        }}>{`{
  "version": "1.0",
  "count": 2,
  "jobs": [
    {
      "name": "My Job",
      "command": "echo hello",
      "job_type": "shell",
      "cron_expr": "* * * * *"
    }
  ]
}`}</pre>
        <div className="section-header" style={{ marginTop: 8 }}>
          <h3 className="section-title">Webhook URLs</h3>
        </div>
        <pre style={{
          fontFamily:"'JetBrains Mono',monospace", fontSize:12,
          background:'var(--bg)', borderRadius:'var(--r-md)',
          padding:'10px 14px', color:'var(--accent-lt)', overflowX:'auto'
        }}>
{`curl -X POST http://localhost:5000/api/webhooks/trigger/<secret>

# From GitHub Actions:
- run: curl -X POST \${{ secrets.CRONMANAGER_WEBHOOK_URL }}`}
        </pre>
      </div>
    </div>
  )
}
