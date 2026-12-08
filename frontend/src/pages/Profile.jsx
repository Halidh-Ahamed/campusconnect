import { useEffect, useState } from 'react'
import { api } from '../api'
import { useAuth } from '../auth'
import { Err, SkillInput } from '../components/ui'

// Server-side, cached GitHub summary (the public API allows only 60 requests/hour per IP,
// which a whole campus behind one network would use up in minutes).
export function GitHubCard({ username }) {
  const [state, setState] = useState({ for: null, data: null, err: '' })
  useEffect(() => {
    if (!username) return
    let live = true
    api(`/github?username=${encodeURIComponent(username)}`)
      .then(data => live && setState({ for: username, data, err: '' }))
      .catch(e => live && setState({ for: username, data: null, err: e.message }))
    return () => { live = false }
  }, [username])
  if (!username) return null
  const { data, err } = state.for === username ? state : { data: null, err: '' }
  return (
    <div className="gh">
      <strong>GitHub: <a href={`https://github.com/${username}`} target="_blank" rel="noreferrer">@{username}</a></strong>
      {err && <small className="muted"> {err}</small>}
      {!data && !err && <small className="muted"> loading…</small>}
      {data && <>
        <div className="chips">{data.languages.map(([l, n]) => <span key={l} className="chip">{l} · {n}</span>)}</div>
        <ul className="repos">{data.repos.map(r => <li key={r.name}><a href={r.url} target="_blank" rel="noreferrer">{r.name}</a>{r.stars > 0 && ` ★${r.stars}`}{r.description && <small> {r.description}</small>}</li>)}</ul>
      </>}
    </div>
  )
}

function DeleteAccount() {
  const { logout } = useAuth()
  const [open, setOpen] = useState(false)
  const [pw, setPw] = useState(''); const [sure, setSure] = useState(false)
  const [error, setError] = useState(''); const [busy, setBusy] = useState(false)
  const del = async (e) => {
    e.preventDefault(); setError(''); setBusy(true)
    try { await api('/me', { method: 'DELETE', body: { password: pw } }); logout() }
    catch (err) { setError(err.message) } finally { setBusy(false) }
  }
  if (!open) return <button type="button" className="link small" onClick={() => setOpen(true)}>Delete my account…</button>
  return (
    <form className="card wide danger-zone" onSubmit={del}>
      <h3>Delete my account</h3>
      <p className="small">Your name, email, bio, skills and contact handle are erased. Pending applications are withdrawn,
        you leave teams you joined, and teams you own are closed. This can't be undone.</p>
      <label>Password<input type="password" autoComplete="current-password" value={pw} onChange={e => setPw(e.target.value)} required /></label>
      <label className="row small"><input type="checkbox" style={{ width: 'auto' }} checked={sure} onChange={e => setSure(e.target.checked)} /> I understand this is permanent</label>
      <Err error={error} />
      <button className="danger" disabled={!sure || !pw || busy}>{busy ? 'Deleting…' : 'Delete my account'}</button>{' '}
      <button type="button" className="link small" onClick={() => setOpen(false)}>Cancel</button>
    </form>
  )
}

export default function Profile() {
  const { me, setMe } = useAuth()
  const [f, setF] = useState({ ...me, year: me.year || '', department: me.department || '', github_username: me.github_username || '', contact_handle: me.contact_handle || '' })
  const [error, setError] = useState(''); const [saved, setSaved] = useState(false)
  const set = k => e => { setF({ ...f, [k]: e.target.value }); setSaved(false) }
  const save = async (e) => {
    e.preventDefault(); setError('')
    try {
      const body = { name: f.name, bio: f.bio, skills: f.skills, interests: f.interests, department: f.department || null,
        year: f.year ? Number(f.year) : null, github_username: f.github_username || null, contact_handle: f.contact_handle || null }
      setMe(await api('/me', { method: 'PUT', body })); setSaved(true)
    } catch (err) { setError(err.message) }
  }
  return (<>
    <form className="card wide" onSubmit={save}>
      <h2>Your profile</h2>
      <div className="grid2">
        <label>Name<input value={f.name} onChange={set('name')} /></label>
        <label>Email<input value={me.email} disabled /></label>
        <label>Department<input value={f.department} onChange={set('department')} placeholder="AI & DS" /></label>
        <label>Year<input type="number" min="1" max="6" value={f.year} onChange={set('year')} /></label>
      </div>
      <label>Bio<textarea rows="3" value={f.bio} onChange={set('bio')} placeholder="What do you like building?" /></label>
      <label>Skills</label><SkillInput value={f.skills} onChange={v => { setF({ ...f, skills: v }); setSaved(false) }} />
      <label>Interests</label><SkillInput value={f.interests} onChange={v => { setF({ ...f, interests: v }); setSaved(false) }} placeholder="e.g. healthcare, fintech, nlp" />
      <div className="grid2">
        <label>GitHub username (optional)<input value={f.github_username} onChange={set('github_username')} /></label>
        <label>Contact handle<input value={f.contact_handle} onChange={set('contact_handle')} placeholder="@you on Telegram / Discord / phone" />
          <small className="muted">Only shown to teammates after an application is accepted.</small></label>
      </div>
      <GitHubCard username={me.github_username} />
      <Err error={error} />
      <button className="primary">Save</button> {saved && <span className="ok-text">Saved ✓</span>}
    </form>
    <DeleteAccount />
  </>)
}
