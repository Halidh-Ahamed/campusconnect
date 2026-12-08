import { useEffect, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { api } from '../api'
import { useAuth } from '../auth'
import { Chips, Err, ReportBlock, ScoreBadge, ScoreBreakdown } from '../components/ui'
import { GitHubCard } from './Profile'

function Candidate({ u, score, children }) {
  const [open, setOpen] = useState(false)
  return (
    <div className="candidate">
      <div className="row between">
        <div><strong>{u.name}</strong> <span className="muted small">{u.department} {u.year && `· Year ${u.year}`}</span></div>
        <div className="row"><ScoreBadge match={score} /><button className="link small" onClick={() => setOpen(!open)}>{open ? 'hide' : 'why?'}</button></div>
      </div>
      <Chips items={u.skills} highlight={score?.matched_skills || []} />
      {u.bio && <p className="small">{u.bio}</p>}
      {open && <><ScoreBreakdown score={score} /><GitHubCard username={u.github_username} /></>}
      {children}
    </div>
  )
}

export default function TeamDetail() {
  const { id } = useParams()
  const { me } = useAuth()
  const nav = useNavigate()
  const [t, setT] = useState(null)
  const [apps, setApps] = useState([])
  const [sugg, setSugg] = useState([])
  const [complete, setComplete] = useState(null)
  const [msg, setMsg] = useState('')
  const [error, setError] = useState('')

  const [version, setVersion] = useState(0)   // bump to reload after an action
  useEffect(() => {
    const ctl = new AbortController(), opt = { signal: ctl.signal }
    api(`/teams/${id}`, opt).then(async team => {
      setT(team)
      if (team.my_status === 'owner') {
        const [a, s, c] = await Promise.all([api(`/teams/${id}/applications`, opt),
          api(`/teams/${id}/suggestions?limit=5`, opt), api(`/teams/${id}/suggestions?mode=complete`, opt)])
        setApps(a); setSugg(s); setComplete(c)
      }
    }).catch(e => { if (e.name !== 'AbortError') setError(e.message) })
    return () => ctl.abort()
  }, [id, version])

  const act = async (fn) => { setError(''); try { await fn(); setVersion(v => v + 1) } catch (e) { setError(e.message) } }
  if (!t) return error ? <Err error={error} /> : <div>Loading…</div>
  const isOwner = t.my_status === 'owner', isMember = isOwner || t.my_status === 'member'

  return (
    <div className="detail">
      <div className="card wide">
        <div className="row between"><h2>{t.name}</h2><ScoreBadge match={t.match} /></div>
        <div className="muted small">{t.hackathon_name} · {t.slots_open} open slot(s) · status: {t.status}{t.deadline && ` · apply by ${t.deadline}`}</div>
        <p>{t.description}</p>
        <div className="tags">{t.domain && <span className="tag">{t.domain}</span>}{t.tech_category && <span className="tag">{t.tech_category}</span>}</div>
        <h4>Needs</h4>
        <Chips items={t.required_skills} highlight={t.skill_gap.covered} />
        {t.skill_gap.missing.length > 0 && <small className="muted">Still missing in the team: {t.skill_gap.missing.join(', ')}</small>}
        {t.match && <ScoreBreakdown score={t.match} />}

        <h4>Members</h4>
        <ul className="members">{t.members.map(m => (
          <li key={m.user.id}><strong>{m.user.name}</strong> <span className="muted small">({m.role})</span> <Chips items={m.user.skills} />
            {m.contact_handle && <span className="contact">📇 {m.contact_handle}</span>}
            {m.user.id !== me.id && !isMember && <ReportBlock userId={m.user.id} onBlocked={() => nav('/teams')} />}
          </li>))}
        </ul>
        {isMember && <div className="info">You're in this team. Contact handles above are only visible to members. Coordinate there.</div>}

        {!isMember && (
          t.my_status === 'pending' ? <div className="info">Application sent. Waiting for the owner.</div>
          : t.my_status === 'rejected' ? <div className="muted">Your application wasn't accepted this time.</div>
          : t.status === 'open' ? (
            <div className="apply">
              <textarea rows="2" placeholder="Short note: why you, what you'd build (optional)" value={msg} onChange={e => setMsg(e.target.value)} />
              <button className="primary" onClick={() => act(() => api(`/teams/${id}/apply`, { method: 'POST', body: { message: msg } }))}>Apply to join</button>
            </div>
          ) : <div className="muted">This team isn't accepting applications.</div>
        )}
        {isOwner && (
          <div className="row">
            {t.status !== 'closed' && <button className="small" onClick={() => act(() => api(`/teams/${id}`, { method: 'PATCH', body: { status: 'closed' } }))}>Close team</button>}
            {t.status !== 'open' && <button className="small" onClick={() => act(() => api(`/teams/${id}`, { method: 'PATCH', body: { status: 'open', slots_open: Math.max(1, t.slots_open) } }))}>Reopen</button>}
          </div>
        )}
        {!isOwner && <ReportBlock teamId={t.id} />}
        <Err error={error} />
      </div>

      {isOwner && (
        <div className="card wide">
          <h3>Applicants <span className="muted small">ranked by fit</span></h3>
          {!apps.length && <p className="muted">No applications yet.</p>}
          {apps.map(a => (
            <Candidate key={a.id} u={a.user} score={a.score}>
              {a.message && <blockquote>{a.message}</blockquote>}
              {a.status === 'pending' ? (
                <div className="row">
                  <button className="primary small" onClick={() => act(() => api(`/applications/${a.id}/accept`, { method: 'POST' }))}>Accept</button>
                  <button className="small" onClick={() => act(() => api(`/applications/${a.id}/reject`, { method: 'POST' }))}>Decline</button>
                  <ReportBlock userId={a.user.id} onBlocked={() => setVersion(v => v + 1)} />
                </div>
              ) : <span className={`status ${a.status}`}>{a.status}{a.contact_handle && ` · 📇 ${a.contact_handle}`}</span>}
            </Candidate>
          ))}
        </div>
      )}
      {isOwner && complete && complete.picks.length > 0 && (
        <div className="card wide">
          <h3>Complete your team <span className="muted small">people who together cover your skill gap</span></h3>
          {complete.picks.map(p => (
            <div key={p.user.id} className="row">
              <b>{p.user.name}</b>
              <span className="muted small">fills</span>
              <span className="chips">{p.covers.map(s => <span key={s} className="chip ok">{s}</span>)}</span>
              <span className="muted small">fit {p.score.total}</span>
            </div>
          ))}
          <p className="muted small">
            {complete.still_missing.length
              ? <>Still missing: {complete.still_missing.join(', ')}</>
              : 'Together they cover every skill your team still needs.'}
            {' '}Picked greedily: whoever covers the most of what's left, one at a time.
          </p>
        </div>
      )}
      {isOwner && sugg.length > 0 && (
        <div className="card wide">
          <h3>Students who might fit <span className="muted small">share your team link with them</span></h3>
          {sugg.map(s => <Candidate key={s.user.id} u={s.user} score={s.score} />)}
        </div>
      )}
    </div>
  )
}
