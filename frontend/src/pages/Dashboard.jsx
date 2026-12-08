import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import { Err } from '../components/ui'

export default function Dashboard() {
  const [teams, setTeams] = useState([])
  const [apps, setApps] = useState([])
  const [error, setError] = useState('')
  const load = () => Promise.all([api('/me/teams'), api('/me/applications')])
    .then(([t, a]) => { setTeams(t); setApps(a) }).catch(e => setError(e.message))
  useEffect(() => { load() }, [])
  const withdraw = async (id) => { try { await api(`/applications/${id}/withdraw`, { method: 'POST' }); load() } catch (e) { setError(e.message) } }
  return (
    <div className="grid2 top">
      <div>
        <h2>My teams</h2>
        {teams.map(t => (
          <Link className="card item clickable" to={`/teams/${t.id}`} key={t.id}>
            <div className="row between"><h3>{t.name}</h3><span className={`status ${t.my_status}`}>{t.my_status}</span></div>
            <div className="muted small">{t.hackathon_name} · {t.member_count} members · {t.status}</div>
          </Link>
        ))}
        {!teams.length && <p className="muted">You're not in a team yet. <Link to="/teams">Browse teams</Link> or <Link to="/teams/new">post one</Link>.</p>}
      </div>
      <div>
        <h2>My applications</h2>
        <Err error={error} />
        {apps.map(a => (
          <div className="card item" key={a.id}>
            <div className="row between"><Link to={`/teams/${a.team_id}`}><h3>{a.team_name}</h3></Link><span className={`status ${a.status}`}>{a.status}</span></div>
            {a.contact_handle && <div className="contact">📇 Team owner: {a.contact_handle}</div>}
            {a.status === 'pending' && <button className="small" onClick={() => withdraw(a.id)}>Withdraw</button>}
          </div>
        ))}
        {!apps.length && <p className="muted">No applications yet.</p>}
      </div>
    </div>
  )
}
