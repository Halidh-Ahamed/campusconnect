import { useEffect, useState } from 'react'
import { useApi } from '../hooks'
import { Link, useSearchParams } from 'react-router-dom'
import { api } from '../api'
import { Chips, Err, ScoreBadge } from '../components/ui'
import { useAuth } from '../auth'

export default function Teams() {
  const { me } = useAuth()
  const [params, setParams] = useSearchParams()
  const [teams, setTeams] = useState(null)
  const hacks = useApi('/hackathons?limit=100')
  const [error, setError] = useState('')
  const [q, setQ] = useState(params.get('q') || '')
  const [total, setTotal] = useState(0)
  const [more, setMore] = useState(false)
  const PAGE = 20
  // Abort the previous request when filters change, so a slow old response can't
  // overwrite a newer one (audit F4).
  useEffect(() => {
    const ctl = new AbortController()
    const p = new URLSearchParams(params); p.set('limit', PAGE)
    api('/teams?' + p.toString(), { signal: ctl.signal, withTotal: true })
      .then(({ data, total }) => { setTeams(data); setTotal(total); setError('') })
      .catch(e => { if (e.name !== 'AbortError') setError(e.message) })
    return () => ctl.abort()
  }, [params])
  const loadMore = async () => {
    setMore(true)
    try {
      const p = new URLSearchParams(params); p.set('limit', PAGE); p.set('offset', teams?.length || 0)
      const { data, total } = await api('/teams?' + p.toString(), { withTotal: true })
      setTeams(ts => [...(ts || []), ...data.filter(d => !ts.some(t => t.id === d.id))]); setTotal(total)
    } catch (e) { setError(e.message) } finally { setMore(false) }
  }
  const upd = (k, v) => {
    const p = new URLSearchParams(params)
    if (v) p.set(k, v)
    else p.delete(k)
    setParams(p)
  }

  return (
    <div>
      <div className="row between"><h2>Find a team</h2><Link className="btn primary" to="/teams/new">+ Post your team</Link></div>
      <div className="filters">
        <select value={params.get('hackathon_id') || ''} onChange={e => upd('hackathon_id', e.target.value)}>
          <option value="">All hackathons</option>
          {(hacks.data || []).map(h => <option key={h.id} value={h.id}>{h.name}</option>)}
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
      <Err error={error || hacks.error} />
      <div className="list" aria-busy={teams === null}>
        {teams === null && !error && <p className="muted">Loading teams…</p>}
        {(teams || []).map(t => (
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
        {teams?.length === 0 && <p className="muted">No open teams match. Be the first to post one.</p>}
        {teams && teams.length < total && (
          <button className="btn" onClick={loadMore} disabled={more}>
            {more ? 'Loading…' : `Show more (${total - teams.length} left)`}
          </button>
        )}
      </div>
    </div>
  )
}
