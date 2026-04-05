import { useEffect, useRef, useState } from 'react'
import { getJobExecutions, getJobLiveEvents } from '../api'
import { getLiveLogSocket } from './liveLogSocket'

function LiveLogSession({ jobId, requestedAt, queueId, onClose }) {
  const [lines, setLines] = useState([])
  const [done, setDone]   = useState(false)
  const [started, setStarted] = useState(false)
  const bottomRef = useRef(null)
  const lastEventIdRef = useRef(0)

  useEffect(() => {
    const sio = getLiveLogSocket()

    const handler = (data) => {
      if (data.job_id !== jobId) return
      if (queueId && data.queue_id && Number(data.queue_id) !== Number(queueId)) return

      if (data.type === 'start') {
        setLines([{ type:'info', text:`▶ Job started (${data.triggered_by})` }])
        setDone(false)
        setStarted(true)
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
  }, [jobId, queueId])

  useEffect(() => {
    if (!jobId || done) return

    let cancelled = false
    const minStartedAt = requestedAt ? new Date(requestedAt).getTime() - 5000 : 0

    const applyEvent = (event) => {
      let payload = event?.payload
      try {
        payload = typeof payload === 'string' ? JSON.parse(payload) : payload
      } catch {
        payload = { type: event?.event_type || 'info', data: event?.payload || '' }
      }

      if (payload.type === 'start') {
        setLines([{ type:'info', text:`▶ Job started (${payload.triggered_by})` }])
        setStarted(true)
        setDone(false)
      } else if (payload.type === 'stdout') {
        setLines((l) => [...l, { type:'out', text: payload.data }])
      } else if (payload.type === 'stderr') {
        setLines((l) => [...l, { type:'err', text: payload.data }])
      } else if (payload.type === 'done') {
        setLines((l) => [...l, {
          type: payload.exit_code === 0 ? 'success' : 'error',
          text: `\n✓ Completed with exit code ${payload.exit_code}`,
        }])
        setDone(true)
      }
    }

    const pollEvents = async () => {
      try {
        const response = await getJobLiveEvents(jobId, {
          since_id: lastEventIdRef.current,
          ...(queueId ? { queue_id: queueId } : {}),
        })
        if (cancelled) return
        for (const event of response.data || []) {
          lastEventIdRef.current = Math.max(lastEventIdRef.current, Number(event.id || 0))
          applyEvent(event)
        }
      } catch {
        // fall back to saved executions
      }
    }

    const poll = async () => {
      await pollEvents()
      try {
        const response = await getJobExecutions(jobId)
        if (cancelled) return

        const match = (response.data || []).find((entry) => {
          const startedAt = entry?.started_at ? new Date(entry.started_at).getTime() : 0
          return startedAt >= minStartedAt
        })

        if (!match) {
          if (!started && queueId) {
            setLines([{ type:'info', text:`⏳ Queued for worker (#${queueId})` }])
          }
          return
        }

        const nextLines = [
          { type:'info', text:`▶ Job started (${match.triggered_by || 'manual'})` },
        ]
        if (match.stdout) nextLines.push({ type:'out', text: match.stdout })
        if (match.stderr) nextLines.push({ type:'err', text: match.stderr })
        nextLines.push({
          type: match.exit_code === 0 ? 'success' : 'error',
          text: `\n✓ Completed with exit code ${match.exit_code}`,
        })
        setLines(nextLines)
        setStarted(true)
        setDone(true)
      } catch {
        // keep waiting; websocket may still produce logs
      }
    }

    poll()
    const timer = setInterval(poll, 700)
    return () => {
      cancelled = true
      clearInterval(timer)
    }
  }, [jobId, requestedAt, queueId, done, started])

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

export default function LiveLog(props) {
  const { jobId, queueId, requestedAt } = props
  return (
    <LiveLogSession
      key={`${jobId}:${queueId ?? 'none'}:${requestedAt ?? 'none'}`}
      {...props}
    />
  )
}
