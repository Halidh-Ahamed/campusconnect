import { useEffect, useState } from 'react'
import { api } from '../api'
import { useAuth } from '../App'
import { Err, SkillInput } from '../components/ui'

// Public GitHub API: free, no key, 60 requests/hour per IP. Called from the browser.
export function GitHubCard({ username }) {
  const [data, setData] = useState(null)
  const [err, setErr] = useState('')
  useEffect(() => {
    if (!username) return
    setData(null); setErr('')
    fetch(`https://api.github.com/users/${encodeURIComponent(username)}/repos?sort=updated&per_page=30`)
      .then(r => r.ok ? r.json() : Promise.reject(r.status === 404 ? 'GitHub user not found' : 'GitHub rate limit, try later'))
      .then(repos => {
        const langs = {}
        repos.forEach(r => { if (r.language) langs[r.language] = (langs[r.language] || 0) + 1 })
        setData({ langs: Object.entries(langs).sort((a, b) => b[1] - a[1]).slice(0, 6),
                  repos: repos.filter(r => !r.fork).slice(0, 4) })
      }).catch(e => setErr(String(e)))
  }, [username])
  if (!username) return null
  return (
    <div className="gh">
      <strong>GitHub: <a href={`https://github.com/${username}`} target="_blank" rel="noreferrer">@{username}</a></strong>
      {err && <small className="muted"> {err}</small>}
      {data && <>
        <div className="chips">{data.langs.map(([l, n]) => <span key={l} className="chip">{l} · {n}</span>)}</div>
        <ul className="repos">{data.repos.map(r => <li key={r.id}><a href={r.html_url} target="_blank" rel="noreferrer">{r.name}</a>{r.stargazers_count > 0 && ` ★${r.stargazers_count}`}{r.description && <small> {r.description}</small>}</li>)}</ul>
      </>}
    </div>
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
  return (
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
  )
}
