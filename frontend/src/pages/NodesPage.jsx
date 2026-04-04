import { useEffect, useState } from 'react'
import { getNodes, createNode, updateNode, deleteNode, testNode } from '../api'

export default function NodesPage() {
  const [nodes, setNodes]       = useState([])
  const [loading, setLoading]   = useState(true)
  const [error, setError]       = useState('')
  const [modal, setModal]       = useState(false)
  const [editing, setEditing]   = useState(null)
  const [testing, setTesting]   = useState({})

  const load = async () => {
    try {
      const res = await getNodes()
      setNodes(res.data)
      setError('')
    } catch (e) {
      setError('Failed to load: ' + (e.response?.data?.error || e.message))
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { load() }, [])

  const del = async (id) => {
    if (!confirm('Delete node? Any jobs using this node will revert to local connection options.')) return
    try { await deleteNode(id); load() }
    catch (e) { alert('Delete failed: ' + (e.response?.data?.error || e.message)) }
  }

  const ping = async (id) => {
    setTesting(r => ({ ...r, [id]: true }))
    try {
      const res = await testNode(id)
      if (res.data.status === "success") {
        alert("✅ " + res.data.message)
      } else {
        alert("❌ " + res.data.message)
      }
    } catch (e) { alert('Connection test failed: ' + (e.response?.data?.error || e.message)) }
    setTesting(r => ({ ...r, [id]: false }))
  }

  return (
    <div>
      <div style={{ display:'flex', alignItems:'center', justifyContent:'space-between', marginBottom:22 }}>
        <div>
          <h1 style={{ fontSize:19, fontWeight:600, letterSpacing:'-.4px', marginBottom:2 }}>Remote Nodes</h1>
          <p style={{ fontSize:12.5, color:'var(--t3)' }}>
            Manage remote servers to easily run target SSH jobs
          </p>
        </div>
        <button className="btn btn-p" onClick={() => { setEditing(null); setModal(true) }}>
          <svg width={12} height={12} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5">
            <rect x="2" y="2" width="20" height="8" rx="2" ry="2"/>
            <rect x="2" y="14" width="20" height="8" rx="2" ry="2"/>
            <line x1="6" y1="6" x2="6.01" y2="6"/>
            <line x1="6" y1="18" x2="6.01" y2="18"/>
          </svg>
          <span style={{ marginLeft: 6 }}>New Node</span>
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

      {!loading && !error && !nodes.length && (
        <div style={{ textAlign:'center', padding:'52px 20px',
          border:'1px dashed var(--border)', borderRadius:'var(--r-lg)' }}>
          <p style={{ fontWeight:500, marginBottom:4 }}>No remote nodes configured</p>
          <p style={{ fontSize:12.5, color:'var(--t3)', marginBottom:18 }}>
            Add servers to securely execute remote Cron jobs via SSH
          </p>
          <button className="btn btn-p" onClick={() => { setEditing(null); setModal(true) }}>
            + Add Server Node
          </button>
        </div>
      )}

      <div style={{ display:'flex', flexDirection:'column', gap:8 }}>
        {nodes.map((n, i) => (
          <div key={n.id} className={`card a-up d${Math.min(i+1,4)}`} style={{ overflow:'hidden' }}>
            <div style={{ display:'flex', alignItems:'center', gap:12, padding:'12px 14px' }}>
              <div style={{ flex:1, minWidth:0 }}>
                <div style={{ fontWeight:600, fontSize:14, marginBottom:4 }}>{n.name}</div>
                <div style={{ display:'flex', alignItems:'center', gap:8 }}>
                  <span style={{
                    fontSize:11, padding:'2px 8px', borderRadius:4,
                    background:'var(--elevated)', color:'var(--t2)',
                    fontFamily:"'JetBrains Mono',monospace", whiteSpace:'nowrap'
                  }}>
                    {n.username}@{n.host}:{n.port}
                  </span>
                  {n.ssh_key_path ? (
                    <span style={{ fontSize:11, color:'var(--t3)', display:'flex', alignItems:'center', gap:4 }}>
                      <svg width={10} height={10} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                        <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8zM14 2v6h6M16 13H8M16 17H8M10 9H8"/>
                      </svg>
                      Using Key File
                    </span>
                  ) : n.password ? (
                    <span style={{ fontSize:11, color:'var(--t3)', display:'flex', alignItems:'center', gap:4 }}>
                      <svg width={10} height={10} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                        <rect x="3" y="11" width="18" height="11" rx="2" ry="2"/>
                        <path d="M7 11V7a5 5 0 0 1 10 0v4"/>
                      </svg>
                      Using Password
                    </span>
                  ) : (
                    <span style={{ fontSize:11, color:'var(--red)' }}>No Auth provided</span>
                  )}
                </div>
              </div>

              <div style={{ display:'flex', gap:6, flexShrink:0 }}>
                <button className="btn-ico" onClick={() => ping(n.id)}
                  disabled={testing[n.id]} title="Test Connection"
                  style={{ color: testing[n.id] ? 'var(--accent)' : 'var(--t3)' }}>
                  {testing[n.id]
                    ? <svg width={13} height={13} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" style={{ animation:'spin .7s linear infinite' }}>
                        <path d="M12 2v4M12 18v4M4.93 4.93l2.83 2.83M16.24 16.24l2.83 2.83M2 12h4M18 12h4M4.93 19.07l2.83-2.83M16.24 7.76l2.83-2.83"/>
                      </svg>
                    : <svg width={13} height={13} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8">
                        <path d="M22 12h-4l-3 9L9 3l-3 9H2"/>
                      </svg>
                  }
                </button>

                <button className="btn-ico" onClick={() => { setEditing(n); setModal(true) }} title="Edit">
                  <svg width={13} height={13} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8">
                    <path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"/>
                    <path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4z"/>
                  </svg>
                </button>

                <button className="btn-ico" onClick={() => del(n.id)} title="Delete"
                  onMouseOver={e => e.currentTarget.style.color = 'var(--red)'}
                  onMouseOut={e => e.currentTarget.style.color = 'var(--t3)'}>
                  <svg width={13} height={13} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8">
                    <polyline points="3 6 5 6 21 6"/>
                    <path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6M10 11v6M14 11v6M9 6V4h6v2"/>
                  </svg>
                </button>
              </div>
            </div>
          </div>
        ))}
      </div>

      {modal && (
        <NodeModal
          node={editing}
          onClose={() => setModal(false)}
          onSaved={() => { setModal(false); load() }}
        />
      )}
    </div>
  )
}

function NodeModal({ node, onClose, onSaved }) {
  const [name, setName]               = useState(node?.name || '')
  const [host, setHost]               = useState(node?.host || '')
  const [port, setPort]               = useState(node?.port || 22)
  const [username, setUsername]       = useState(node?.username || 'root')
  const [password, setPassword]       = useState(node?.password ? '********' : '') // Dummy text if it exists
  const [sshKeyPath, setSshKeyPath]   = useState(node?.ssh_key_path || '')
  
  const [authMode, setAuthMode]       = useState(node?.ssh_key_path ? 'key' : 'password')

  const [saving, setSaving] = useState(false)
  const [ready,  setReady]  = useState(false)

  useEffect(() => { requestAnimationFrame(() => setReady(true)) }, [])
  const close = () => { setReady(false); setTimeout(onClose, 180) }

  const save = async () => {
    if (!name.trim() || !host.trim() || !username.trim()) { alert('Name, Host and Username are required'); return }
    setSaving(true)
    try {
      const payloadPassword = password.trim() === '********' ? undefined : password.trim()
      const data = {
        name, host, port: Number(port), username,
        password: authMode === 'password' ? payloadPassword : '',
        ssh_key_path: authMode === 'key' ? sshKeyPath : ''
      }
      node ? await updateNode(node.id, data) : await createNode(data)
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
            <p style={{ fontWeight:600, fontSize:14 }}>{node ? 'Edit Remote Node' : 'New Remote Node'}</p>
            <p style={{ fontSize:11, color:'var(--t3)' }}>Secure credentials for remote SSH execution</p>
          </div>
          <button className="btn-ico" onClick={close}>
            <svg width={13} height={13} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M18 6 6 18M6 6l12 12"/>
            </svg>
          </button>
        </div>

        <div style={{ padding:'14px 16px', display:'flex', flexDirection:'column', gap:14 }}>
          <div>
            <label className="lbl">Friendly Name</label>
            <input className="inp" value={name} onChange={e => setName(e.target.value)} placeholder="Production Web Server" />
          </div>

          <div style={{ display:'flex', gap:12 }}>
            <div style={{ flex:2 }}>
              <label className="lbl">Host / IP</label>
              <input className="inp" value={host} onChange={e => setHost(e.target.value)} placeholder="192.168.1.50" />
            </div>
            <div style={{ flex:1 }}>
              <label className="lbl">Port</label>
              <input type="number" className="inp" value={port} onChange={e => setPort(e.target.value)} placeholder="22" />
            </div>
          </div>
          
          <div>
            <label className="lbl">SSH Username</label>
            <input className="inp" value={username} onChange={e => setUsername(e.target.value)} placeholder="root" />
          </div>

          <div style={{ background:'var(--bg2)', padding:'10px 12px', borderRadius:'var(--r-md)', border:'1px solid var(--border)' }}>
            <div style={{ display:'flex', gap:16, marginBottom:10 }}>
               <label style={{ fontSize:12, fontWeight:500, display:'flex', alignItems:'center', gap:6, cursor:'pointer' }}>
                 <input type="radio" value="password" checked={authMode==='password'} onChange={()=>setAuthMode('password')}/> Password
               </label>
               <label style={{ fontSize:12, fontWeight:500, display:'flex', alignItems:'center', gap:6, cursor:'pointer' }}>
                 <input type="radio" value="key" checked={authMode==='key'} onChange={()=>setAuthMode('key')}/> Identity Key
               </label>
            </div>

            {authMode === 'password' ? (
              <div>
                <label className="lbl">SSH Password</label>
                <input type="password" className="inp" value={password} onChange={e => setPassword(e.target.value)} placeholder="Sup3rSecr3t" />
                {node?.password && <p style={{ fontSize:11, color:'var(--t3)', marginTop:4 }}>Enter a new password to overwrite the stored one, or leave as ******** to keep it.</p>}
              </div>
            ) : (
              <div>
                <label className="lbl">SSH Private Key Absolute Path</label>
                <input className="inp" value={sshKeyPath} onChange={e => setSshKeyPath(e.target.value)} placeholder="/home/user/.ssh/id_rsa" />
              </div>
            )}
          </div>
        </div>

        <div style={{ display:'flex', justifyContent:'flex-end', gap:8,
          padding:'11px 16px', borderTop:'1px solid var(--border)', background:'var(--bg2)' }}>
          <button className="btn btn-g" onClick={close}>Cancel</button>
          <button className="btn btn-p" onClick={save} disabled={saving} style={{ minWidth:100 }}>
            {saving ? 'Saving…' : node ? 'Save Changes' : 'Create Node'}
          </button>
        </div>
      </div>
    </div>
  )
}
