import { useEffect, useState } from 'react'
import { api } from '../api'

export function Chips({ items, tone = '' , highlight = [] }) {
  const hl = new Set(highlight.map(s => s.toLowerCase()))
  return <div className="chips">{items?.map(s => <span key={s} className={`chip ${tone} ${hl.has(s.toLowerCase()) ? 'ok' : ''}`}>{s}</span>)}</div>
}

export function Err({ error }) { return error ? <div className="error">{error}</div> : null }

let vocabCache = null
export function SkillInput({ value, onChange, placeholder = 'Add a skill and press Enter' }) {
  const [text, setText] = useState('')
  const [vocab, setVocab] = useState(vocabCache || [])
  useEffect(() => { if (!vocabCache) api('/skills').then(v => { vocabCache = v; setVocab(v) }).catch(() => {}) }, [])
  const add = (s) => {
    s = s.trim()
    if (s && !value.some(v => v.toLowerCase() === s.toLowerCase())) onChange([...value, s])
    setText('')
  }
  return (
    <div className="skill-input">
      <div className="chips">
        {value.map(s => <span key={s} className="chip removable" onClick={() => onChange(value.filter(v => v !== s))}>{s} ✕</span>)}
      </div>
      <input list="skill-vocab" value={text} placeholder={placeholder}
        onChange={e => setText(e.target.value)}
        onKeyDown={e => { if (e.key === 'Enter' || e.key === ',') { e.preventDefault(); add(text) } }}
        onBlur={() => text && add(text)} />
      <datalist id="skill-vocab">{vocab.map(v => <option key={v} value={v} />)}</datalist>
    </div>
  )
}

export function ScoreBadge({ match }) {
  if (!match) return null
  const t = match.total
  const cls = t >= 70 ? 'high' : t >= 40 ? 'mid' : 'low'
  return <span className={`score ${cls}`} title="Your fit for this team">{t}% fit</span>
}

export function ScoreBreakdown({ score }) {
  if (!score) return null
  const c = score.components, w = score.weights
  const row = (label, k, hint) => k in c && (
    <div className="bar-row" key={k} title={hint}>
      <span>{label} <small>(×{w[k]})</small></span>
      <div className="bar"><div style={{ width: `${Math.round(c[k] * 100)}%` }} /></div>
      <span>{Math.round(c[k] * 100)}%</span>
    </div>
  )
  return (
    <div className="breakdown">
      {row('Covers the team\'s missing skills', 'skill_coverage', 'Share of the skills the team still lacks that this profile lists')}
      {row('Idea similarity (vs typical pairs)', 'semantic_similarity', 'More similar than this % of typical profile/team pairs')}
      {row('Shared interests', 'interest_overlap', 'Interests that match the team\'s domain or text')}
      {score.missing_skills?.length > 0 && <small>Missing: {score.missing_skills.join(', ')}</small>}
      {score.matched_interests?.length > 0 && <small>Shared interests: {score.matched_interests.join(', ')}</small>}
      {score.notes?.map(n => <small key={n} className="muted">{n}</small>)}
    </div>
  )
}

export function ReportBlock({ userId, teamId, onBlocked }) {
  const [msg, setMsg] = useState('')
  const report = async () => {
    const reason = prompt('Why are you reporting this?')
    if (!reason) return
    try { await api('/reports', { method: 'POST', body: { target_user_id: userId, target_team_id: teamId, reason } }); setMsg('Reported. Thanks.') }
    catch (e) { setMsg(e.message) }
  }
  const block = async () => {
    if (!userId || !confirm('Block this person? You will no longer see each other\'s teams.')) return
    try { await api(`/blocks/${userId}`, { method: 'POST' }); setMsg('Blocked.'); onBlocked?.() } catch (e) { setMsg(e.message) }
  }
  return (
    <span className="mod">
      <button className="link small" onClick={report}>Report</button>
      {userId && <button className="link small" onClick={block}>Block</button>}
      {msg && <small> {msg}</small>}
    </span>
  )
}
