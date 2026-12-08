import { useState } from 'react'
import { useApi } from '../hooks'
import { Link } from 'react-router-dom'
import { api } from '../api'
import { Err } from '../components/ui'

export default function Hackathons() {
  const { data: list, error: loadError, reload: load } = useApi('/hackathons?limit=100')
  const [show, setShow] = useState(false)
  const [f, setF] = useState({ name: '', description: '', url: '', start_date: '', end_date: '' })
  const [error, setError] = useState('')
  const set = k => e => setF({ ...f, [k]: e.target.value })
  const create = async (e) => {
    e.preventDefault(); setError('')
    try {
      await api('/hackathons', { method: 'POST', body: { ...f, url: f.url || null, start_date: f.start_date || null, end_date: f.end_date || null } })
      setShow(false); setF({ name: '', description: '', url: '', start_date: '', end_date: '' }); load()
    } catch (err) { setError(err.message) }
  }
  return (
    <div>
      <div className="row between"><h2>Hackathons</h2><button onClick={() => setShow(!show)}>{show ? 'Cancel' : '+ Add hackathon'}</button></div>
      {show && (
        <form className="card wide" onSubmit={create}>
          <label>Name<input value={f.name} onChange={set('name')} required /></label>
          <label>Description<textarea rows="2" value={f.description} onChange={set('description')} /></label>
          <div className="grid3">
            <label>Website<input value={f.url} onChange={set('url')} placeholder="https://" /></label>
            <label>Start<input type="date" value={f.start_date} onChange={set('start_date')} /></label>
            <label>End<input type="date" value={f.end_date} onChange={set('end_date')} /></label>
          </div>
          <button className="primary">Create</button>
        </form>
      )}
      <Err error={error || loadError} />
      <div className="list">
        {!list && !loadError && <p className="muted">Loading…</p>}
        {(list || []).map(h => (
          <div className="card item" key={h.id}>
            <div className="row between">
              <h3>{h.name}</h3>
              <span className="muted">{h.start_date || 'Date TBA'}{h.end_date && ` → ${h.end_date}`}</span>
            </div>
            <p>{h.description}</p>
            <div className="row">
              <Link to={`/teams?hackathon_id=${h.id}`}>{h.team_count} open team{h.team_count === 1 ? '' : 's'} →</Link>
              <Link to={`/teams/new?hackathon_id=${h.id}`}>Start a team</Link>
              {h.url && <a href={h.url} target="_blank" rel="noreferrer">Website ↗</a>}
            </div>
          </div>
        ))}
        {list?.length === 0 && <p className="muted">No hackathons yet. Add the next one at your university.</p>}
      </div>
    </div>
  )
}
