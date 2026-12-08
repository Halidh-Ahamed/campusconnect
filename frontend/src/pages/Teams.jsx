import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { api } from '../api'
import { Chips, Err, ScoreBadge } from '../components/ui'
import { useAuth } from '../App'

export default function Teams() {
  const { me } = useAuth()
  const [params, setParams] = useSearchParams()
  const [teams, setTeams] = useState([])
  const [hacks, setHacks] = useState([])
  const [error, setError] = useState('')
  const [q, setQ] = useState(params.get('q') || '')
  useEffect(() => { api('/hackathons').then(setHacks).catch(() => {}) }, [])
  useEffect(() => {
    api('/teams?' + params.toString()).then(setTeams).catch(e => setError(e.message))
  }, [params])
  const upd = (k, v) => { const p = new URLSearchParams(params); v ? p.set(k, v) : p.delete(k); setParams(p) }

  return (
    <div>
      <div className="row between"><h2>Find a team</h2><Link className="btn primary" to="/teams/new">+ Post your team</Link></div>
      <div className="filters">
        <select value={params.get('hackathon_id') || ''} onChange={e => upd('hackathon_id', e.target.value)}>
          <option value="">All hackathons</option>
          {hacks.map(h => <option key={h.id} value={h.id}>{h.name}</option>)}
        </select>
        <select value={params.get('skill') || ''} onChange={e => upd('skill', e.target.value)}>
          <option value="">Any skill needed</option>
          {me.skills.map(s => <option key={s} value={s}>Needs {s}</option>)}
        </select>
        <select value={params.get('sort') || 'match'} onChange={e => upd('sort', e.target.value)}>
          <option value="match">Best fit for me</option><option value="new">Newest</option><option value="deadline">Deadline</option>
        </select>
        <form onSubmit={e => { e.preventDefault(); upd('q', q) }}><input placeholder="Search ideas…" value={q} onChange={e => setQ(e.target.value)} /></form>
      </div>
      <Err error={error} />
      <div className="list">
        {teams.map(t => (
          <Link to={`/teams/${t.id}`} className="card item clickable" key={t.id}>
            <div className="row between">
              <h3>{t.name}</h3>
              <ScoreBadge match={t.match} />
            </div>
            <div className="muted small">{t.hackathon_name} · {t.member_count} member{t.member_count > 1 ? 's' : ''} · {t.slots_open} open slot{t.slots_open > 1 ? 's' : ''}{t.deadline && ` · apply by ${t.deadline}`}</div>
            <p className="clamp">{t.description}</p>
            <Chips items={t.required_skills} highlight={t.match?.matched_skills || []} />
            <div className="tags">{t.domain && <span className="tag">{t.domain}</span>}{t.tech_category && <span className="tag">{t.tech_category}</span>}
              {t.my_status && <span className={`status ${t.my_status}`}>{t.my_status}</span>}</div>
          </Link>
        ))}
        {!teams.length && <p className="muted">No open teams match. Be the first to post one.</p>}
      </div>
    </div>
  )
}
