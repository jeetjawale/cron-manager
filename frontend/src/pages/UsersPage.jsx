import { useEffect, useState } from 'react'
import { getUsers, deleteUser } from '../api'
import { useAuth } from '../context/AuthContext'

export default function UsersPage() {
  const { user: currentUser, role } = useAuth()
  const [users, setUsers]   = useState([])
  const [loading, setLoading] = useState(true)

  const load = async () => {
    try { const r = await getUsers(); setUsers(r.data) }
    catch { }
    finally { setLoading(false) }
  }

  useEffect(() => { load() }, [])

  if (role !== 'admin') return (
    <div style={{ textAlign:'center', padding:'60px 20px', color:'var(--t3)' }}>
      Admin access required
    </div>
  )

  const del = async (id, username) => {
    if (username === currentUser) { alert("Can't delete yourself"); return }
    if (!confirm(`Delete user "${username}"?`)) return
    await deleteUser(id); load()
  }

  return (
    <div>
      <div style={{ marginBottom:24 }}>
        <h1 style={{ fontSize:19, fontWeight:600, letterSpacing:'-.4px', marginBottom:2 }}>
          Users
        </h1>
        <p style={{ fontSize:12.5, color:'var(--t3)' }}>
          Manage team members · First registered user is admin
        </p>
      </div>

      {loading && (
        <div style={{ display:'flex', flexDirection:'column', gap:6 }}>
          {[1,2,3].map(i => <div key={i} className="skel" style={{ height:52 }}/>)}
        </div>
      )}

      <div style={{ display:'flex', flexDirection:'column', gap:5 }}>
        {users.map((u, i) => (
          <div key={u.id} className={`card a-up d${Math.min(i+1,4)}`}
            style={{ display:'flex', alignItems:'center', gap:12, padding:'12px 14px' }}>

            {/* Avatar */}
            <div style={{
              width:34, height:34, borderRadius:'50%', flexShrink:0,
              background: u.role==='admin' ? 'var(--accent-dim)' : 'var(--elevated)',
              display:'flex', alignItems:'center', justifyContent:'center',
              fontSize:13, fontWeight:600,
              color: u.role==='admin' ? 'var(--accent-lt)' : 'var(--t2)'
            }}>
              {u.username[0].toUpperCase()}
            </div>

            <div style={{ flex:1 }}>
              <div style={{ display:'flex', alignItems:'center', gap:8 }}>
                <span style={{ fontWeight:500, fontSize:13.5 }}>{u.username}</span>
                {u.username === currentUser && (
                  <span className="badge b-gray">you</span>
                )}
                <span className={`badge ${u.role==='admin'?'b-accent':'b-gray'}`}>
                  {u.role}
                </span>
              </div>
              <div style={{ fontSize:11.5, color:'var(--t3)', marginTop:2 }}>
                Joined {new Date(u.created_at).toLocaleDateString()}
              </div>
            </div>

            {u.username !== currentUser && (
              <button className="btn-ico" onClick={() => del(u.id, u.username)}
                title="Delete user"
                onMouseOver={e => e.currentTarget.style.color='var(--red)'}
                onMouseOut={e => e.currentTarget.style.color='var(--t3)'}>
                <svg width={13} height={13} viewBox="0 0 24 24" fill="none"
                  stroke="currentColor" strokeWidth="1.8">
                  <polyline points="3 6 5 6 21 6"/>
                  <path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6M10 11v6M14 11v6M9 6V4h6v2"/>
                </svg>
              </button>
            )}
          </div>
        ))}
      </div>

      {/* Info box */}
      <div className="card" style={{ padding:'16px 18px', marginTop:16 }}>
        <h3 style={{ fontSize:13, fontWeight:600, marginBottom:8 }}>How teams work</h3>
        <div style={{ fontSize:12.5, color:'var(--t3)', lineHeight:1.7 }}>
          <p>· First registered user automatically becomes <strong style={{ color:'var(--t1)' }}>admin</strong></p>
          <p>· Admin can see and manage <strong style={{ color:'var(--t1)' }}>all jobs</strong> across all users</p>
          <p>· Regular users only see <strong style={{ color:'var(--t1)' }}>their own jobs</strong></p>
          <p>· Share the register URL with teammates to onboard them</p>
        </div>
      </div>
    </div>
  )
}
