import { useEffect, useRef, useState } from 'react'
import { io } from 'socket.io-client'

// In dev, Vite proxies /socket.io → backend, so use '' (relative).
// In prod, VITE_API_URL points to the backend origin.
const WS_URL = import.meta.env.VITE_API_URL || ''

let socket = null

export function getSocket() {
  if (!socket) {
    const token = localStorage.getItem('cm_token') || ''
    socket = io(WS_URL, {
      transports: ['websocket'],
      query: { token },
    })
  }
  return socket
}

export default function LiveLog({ jobId, onClose }) {
  const [lines, setLines] = useState([])
  const [done, setDone]   = useState(false)
  const bottomRef = useRef(null)

  useEffect(() => {
    const sio = getSocket()

    const handler = (data) => {
      if (data.job_id !== jobId) return

      if (data.type === 'start') {
        setLines([{ type:'info', text:`▶ Job started (${data.triggered_by})` }])
        setDone(false)
      } else if (data.type === 'stdout') {
        setLines(l => [...l, { type:'out', text: data.data }])
      } else if (data.type === 'stderr') {
        setLines(l => [...l, { type:'err', text: data.data }])
      } else if (data.type === 'done') {
        setLines(l => [...l, {
          type: data.exit_code === 0 ? 'success' : 'error',
          text: `\n✓ Completed with exit code ${data.exit_code}`
        }])
        setDone(true)
      }
    }

    sio.on('job_log', handler)
    return () => sio.off('job_log', handler)
  }, [jobId])

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior:'smooth' })
  }, [lines])

  const colorMap = {
    info:    'var(--t2)',
    out:     'var(--t1)',
    err:     'var(--red)',
    success: 'var(--green)',
    error:   'var(--red)',
  }

  return (
    <div style={{
      position:'fixed', inset:0, zIndex:200,
      background:'rgba(0,0,0,.8)', backdropFilter:'blur(4px)',
      display:'flex', alignItems:'center', justifyContent:'center', padding:16
    }} onClick={done ? onClose : undefined}>
      <div onClick={e=>e.stopPropagation()} className="a-pop"
        style={{
          width:'100%', maxWidth:680,
          background:'var(--bg)',
          border:'1px solid var(--border-hi)',
          borderRadius:'var(--r-xl)',
          overflow:'hidden',
          boxShadow:'0 24px 60px rgba(0,0,0,.7)',
        }}>

        <div style={{
          display:'flex', alignItems:'center', justifyContent:'space-between',
          padding:'12px 16px', borderBottom:'1px solid var(--border)',
          background:'var(--surface)'
        }}>
          <div style={{ display:'flex', alignItems:'center', gap:8 }}>
            {!done
              ? <div style={{
                  width:8, height:8, borderRadius:'50%',
                  background:'var(--green)', animation:'blink 1s ease infinite'
                }}/>
              : <div style={{ width:8, height:8, borderRadius:'50%', background:'var(--t3)' }}/>
            }
            <span style={{ fontSize:13, fontWeight:500 }}>Live Output</span>
          </div>
          {done && (
            <button className="btn-ico" onClick={onClose}>
              <svg width={13} height={13} viewBox="0 0 24 24" fill="none"
                stroke="currentColor" strokeWidth="2">
                <path d="M18 6 6 18M6 6l12 12"/>
              </svg>
            </button>
          )}
        </div>

        <div style={{
          height:380, overflowY:'auto', padding:'12px 16px',
          fontFamily:"'JetBrains Mono',monospace", fontSize:12,
          lineHeight:1.6
        }}>
          {lines.length === 0 && (
            <span style={{ color:'var(--t3)' }}>Waiting for output…</span>
          )}
          {lines.map((l, i) => (
            <div key={i} style={{ color: colorMap[l.type] || 'var(--t1)', whiteSpace:'pre-wrap', wordBreak:'break-all' }}>
              {l.text}
            </div>
          ))}
          <div ref={bottomRef} />
        </div>

        {done && (
          <div style={{
            padding:'10px 16px', borderTop:'1px solid var(--border)',
            background:'var(--surface)', textAlign:'center',
            fontSize:12, color:'var(--t3)'
          }}>
            Click anywhere to close
          </div>
        )}
      </div>
    </div>
  )
}
