import { useCallback, useEffect, useState } from 'react'
import { api } from '../api'
import { Err } from '../components/ui'

// Campus moderation: open reports first. Every action can be undone from here.
export default function Admin() {
  const [status, setStatus] = useState('open')
  const [reports, setReports] = useState(null)
  const [notes, setNotes] = useState({})
  const [error, setError] = useState('')

  const load = useCallback(async () => {
    try { setReports(await api(`/admin/reports?status=${status}`)); setError('') } catch (e) { setError(e.message) }
  }, [status])
  useEffect(() => { load() }, [load])

  const act = async (fn) => { setError(''); try { await fn(); await load() } catch (e) { setError(e.message) } }
  const resolve = (r, action) => act(() => api(`/admin/reports/${r.id}/resolve`, {
    method: 'POST', body: { action, note: notes[r.id] || '' } }))

  return (
    <div>
      <div className="row between">
        <h2>Moderation</h2>
        <select aria-label="Report status" value={status} onChange={e => setStatus(e.target.value)}>
          <option value="open">Open reports</option><option value="resolved">Resolved</option><option value="all">All</option>
        </select>
      </div>
      <Err error={error} />
      {reports === null ? <p className="muted">Loading…</p> : !reports.length ? <p className="muted">No {status === 'all' ? '' : status} reports.</p> : (
        <div className="list">
          {reports.map(r => (
            <div className="card item" key={r.id}>
              <div className="muted small">#{r.id} · {new Date(r.created_at + 'Z').toLocaleString()} · by {r.reporter?.name}</div>
              <p><b>{r.target_team ? `Team “${r.target_team.name}”` : `User ${r.target_user?.name}`}</b>: {r.reason}</p>
              {r.status === 'open' ? (
                <div className="row">
                  <input aria-label="Moderator note" placeholder="Note (optional)" value={notes[r.id] || ''}
                    onChange={e => setNotes({ ...notes, [r.id]: e.target.value })} />
                  <button className="small" onClick={() => resolve(r, 'dismiss')}>Dismiss</button>
                  {r.target_team && <button className="small danger" onClick={() => resolve(r, 'hide_team')}>Hide team</button>}
                  {r.target_user && <button className="small danger" onClick={() => resolve(r, 'suspend_user')}>Suspend user</button>}
                </div>
              ) : (
                <div className="row small">
                  <span className="status">{r.resolution}</span>{r.resolution_note && <span className="muted">“{r.resolution_note}”</span>}
                  {r.target_team?.is_hidden && <button className="link small" onClick={() => act(() => api(`/admin/teams/${r.target_team.id}/unhide`, { method: 'POST' }))}>Unhide team</button>}
                  {r.target_user?.is_suspended && <button className="link small" onClick={() => act(() => api(`/admin/users/${r.target_user.id}/unsuspend`, { method: 'POST' }))}>Unsuspend user</button>}
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
