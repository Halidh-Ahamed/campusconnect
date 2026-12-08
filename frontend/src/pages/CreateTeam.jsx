import { useState } from 'react'
import { useApi } from '../hooks'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { api } from '../api'
import { Chips, Err, SkillInput } from '../components/ui'

export default function CreateTeam() {
  const [params] = useSearchParams()
  const nav = useNavigate()
  const { data: hacks, error: hacksError } = useApi('/hackathons?limit=100')
  const [f, setF] = useState({ hackathon_id: params.get('hackathon_id') || '', name: '', description: '', required_skills: [], slots_open: 2, deadline: '', domain: '', tech_category: '' })
  const [ai, setAi] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  // Default to the first hackathon unless one was chosen (derived, not copied into state)
  const hackathonId = f.hackathon_id || (hacks?.[0] ? String(hacks[0].id) : '')
  const set = k => e => setF({ ...f, [k]: e.target.value })

  const analyze = async () => {
    setError(''); setBusy(true)
    try {
      const r = await api('/ai/classify', { method: 'POST', body: { text: `${f.name}. ${f.description}` } })
      setAi(r); setF(x => ({ ...x, domain: r.domain, tech_category: r.tech_category }))
    } catch (e) { setError(e.message) }
    setBusy(false)
  }
  const addSuggested = () => setF(x => ({ ...x, required_skills: [...new Set([...x.required_skills, ...ai.suggested_skills])] }))

  const submit = async (e) => {
    e.preventDefault(); setError('')
    try {
      const t = await api('/teams', { method: 'POST', body: { ...f, hackathon_id: Number(hackathonId), slots_open: Number(f.slots_open),
        deadline: f.deadline || null, domain: f.domain || null, tech_category: f.tech_category || null } })
      nav(`/teams/${t.id}`)
    } catch (err) { setError(err.message) }
  }

  if (hacksError) return <Err error={hacksError} />
  if (!hacks) return <div className="card wide muted">Loading…</div>
  if (!hacks.length) return <div className="card wide">Add a hackathon first on the <Link to="/hackathons">Hackathons</Link> page.</div>
  return (
    <form className="card wide" onSubmit={submit}>
      <h2>Post your team</h2>
      <label>Hackathon<select value={hackathonId} onChange={set('hackathon_id')} required>
        {hacks.map(h => <option key={h.id} value={h.id}>{h.name}</option>)}</select></label>
      <label>Team / project name<input value={f.name} onChange={set('name')} required /></label>
      <label>Idea description<textarea rows="4" value={f.description} onChange={set('description')} placeholder="What are you building and for whom?" /></label>
      <button type="button" onClick={analyze} disabled={busy || f.description.length < 10}>{busy ? 'Analyzing…' : '✨ Analyze idea'}</button>
      {ai && (
        <div className="ai-box">
          <div><strong>Domain:</strong> {ai.domains.map(d => `${d.label} (${d.score})`).join(', ')}</div>
          <div><strong>Tech:</strong> {ai.tech_categories.map(d => `${d.label} (${d.score})`).join(', ')}</div>
          <div className="row"><strong>Suggested skills:</strong> <Chips items={ai.suggested_skills} /> <button type="button" className="small" onClick={addSuggested}>Add all</button></div>
          {ai.confidence === 'low' && <small className="error">Low confidence: add more detail about who it's for and how it works.</small>}
          <small className="muted">{ai.note} Model: {ai.method}</small>
        </div>
      )}
      <label>Skills you need</label>
      <SkillInput value={f.required_skills} onChange={v => setF({ ...f, required_skills: v })} />
      <div className="grid3">
        <label>Open slots<input type="number" min="1" max="10" value={f.slots_open} onChange={set('slots_open')} /></label>
        <label>Apply by<input type="date" value={f.deadline} onChange={set('deadline')} /></label>
        <label>Domain<input value={f.domain} onChange={set('domain')} placeholder="auto" /></label>
      </div>
      <Err error={error} />
      <button className="primary">Post team</button>
    </form>
  )
}
