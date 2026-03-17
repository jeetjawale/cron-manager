import { useState } from 'react'
import { exportBackup, importBackup } from '../api'

export default function BackupPage() {
  const [importing, setImporting] = useState(false)
  const [exporting, setExporting] = useState(false)
  const [result, setResult]       = useState(null)

  const handleExport = async () => {
    setExporting(true)
    try {
      const r    = await exportBackup()
      const blob = new Blob([JSON.stringify(r.data, null, 2)], { type:'application/json' })
      const url  = URL.createObjectURL(blob)
      const a    = document.createElement('a')
      a.href     = url
      a.download = `cronmanager-backup-${new Date().toISOString().slice(0,10)}.json`
      a.click()
      URL.revokeObjectURL(url)
      setResult({ ok:true, msg:`Exported ${r.data.count} jobs successfully` })
    } catch (e) {
      setResult({ ok:false, msg:'Export failed: ' + e.message })
    }
    setExporting(false)
  }

  const handleImport = async (e) => {
    const file = e.target.files[0]
    if (!file) return
    setImporting(true)
    try {
      const text = await file.text()
      const data = JSON.parse(text)
      const r    = await importBackup(data)
      setResult({ ok:true, msg:`Imported ${r.data.imported} jobs${r.data.errors.length ? ` (${r.data.errors.length} errors)` : ''}` })
    } catch (e) {
      setResult({ ok:false, msg:'Import failed: ' + e.message })
    }
    setImporting(false)
    e.target.value = ''
  }

  const Card = ({ icon, title, desc, action }) => (
    <div className="card" style={{ padding:'24px', display:'flex', flexDirection:'column', gap:16 }}>
      <div style={{ fontSize:28 }}>{icon}</div>
      <div>
        <h3 style={{ fontSize:15, fontWeight:600, marginBottom:5 }}>{title}</h3>
        <p style={{ fontSize:12.5, color:'var(--t3)', lineHeight:1.6 }}>{desc}</p>
      </div>
      {action}
    </div>
  )

  return (
    <div>
      <div style={{ marginBottom:24 }}>
        <h1 style={{ fontSize:19, fontWeight:600, letterSpacing:'-.4px', marginBottom:2 }}>
          Backup & Restore
        </h1>
        <p style={{ fontSize:12.5, color:'var(--t3)' }}>
          Export your jobs as JSON or restore from a backup
        </p>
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

      <div style={{ display:'grid', gridTemplateColumns:'1fr 1fr', gap:14 }}>
        <Card
          icon="📤"
          title="Export Jobs"
          desc="Download all your jobs as a JSON file. Use this to back up your configuration or migrate to another server."
          action={
            <button className="btn btn-p" onClick={handleExport} disabled={exporting}
              style={{ alignSelf:'flex-start' }}>
              {exporting ? 'Exporting…' : 'Export JSON'}
            </button>
          }
        />
        <Card
          icon="📥"
          title="Import Jobs"
          desc="Restore jobs from a backup file. Imported jobs start disabled so you can review them before enabling."
          action={
            <label className="btn btn-p" style={{ alignSelf:'flex-start', cursor:'pointer' }}>
              {importing ? 'Importing…' : 'Choose File'}
              <input type="file" accept=".json" onChange={handleImport}
                style={{ display:'none' }} disabled={importing} />
            </label>
          }
        />
      </div>

      {/* Webhook info */}
      <div className="card" style={{ padding:'20px 24px', marginTop:14 }}>
        <h3 style={{ fontSize:14, fontWeight:600, marginBottom:8 }}>Webhook URLs</h3>
        <p style={{ fontSize:12.5, color:'var(--t3)', marginBottom:12, lineHeight:1.6 }}>
          Each job can have a unique webhook URL. Use the 🔗 button on any job to generate one.
          Then trigger it from anywhere:
        </p>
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