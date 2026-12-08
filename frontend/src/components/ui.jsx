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
  // Suggestions are optional: if they fail to load, typing any skill still works.
  useEffect(() => {
    if (!vocabCache) api('/skills').then(v => { vocabCache = v; setVocab(v) }).catch(e => console.warn('skill suggestions unavailable:', e.message))
  }, [])
  const add = (s) => {
    s = s.trim()
    if (s && !value.some(v => v.toLowerCase() === s.toLowerCase())) onChange([...value, s])
    setText('')
  }
  return (
    <div className="skill-input">
      <div className="chips">
        {value.map(s => (
          <button type="button" key={s} className="chip removable" aria-label={`Remove ${s}`}
            onClick={() => onChange(value.filter(v => v !== s))}>{s} ✕</button>
        ))}
      </div>
      <input list="skill-vocab" value={text} placeholder={placeholder} aria-label={placeholder}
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
  return <span className={`score ${cls}`} title="Your fit for this team" aria-label={`${t} percent fit`}>{t}% fit</span>
}

export function ScoreBreakdown({ score }) {
  if (!score) return null
  const c = score.components, w = score.weights
  const row = (label, k, hint) => k in c && (
    <div className="bar-row" key={k} title={hint}>
      <span>{label} <small>(×{w[k]})</small></span>
      <div className="bar" role="meter" aria-label={label} aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(c[k] * 100)}><div style={{ width: `${Math.round(c[k] * 100)}%` }} /></div>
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

// Report / block with an inline form instead of window.prompt/confirm (audit F7).
export function ReportBlock({ userId, teamId, onBlocked }) {
  const [mode, setMode] = useState(null)       // null | 'report' | 'block'
  const [reason, setReason] = useState('')
  const [msg, setMsg] = useState('')
  const report = async (e) => {
    e.preventDefault()
    try {
      await api('/reports', { method: 'POST', body: { target_user_id: userId, target_team_id: teamId, reason } })
      setMsg('Reported. A campus moderator will look at it.'); setMode(null); setReason('')
    } catch (err) { setMsg(err.message) }
  }
  const block = async () => {
    try { await api(`/blocks/${userId}`, { method: 'POST' }); setMsg('Blocked.'); setMode(null); onBlocked?.() }
    catch (e) { setMsg(e.message) }
  }
  return (
    <span className="mod">
      {mode === null && <>
        <button className="link small" onClick={() => { setMode('report'); setMsg('') }}>Report</button>
        {userId && <button className="link small" onClick={() => { setMode('block'); setMsg('') }}>Block</button>}
      </>}
      {mode === 'report' && (
        <form className="inline-form" onSubmit={report}>
          <input aria-label="Reason for the report" autoFocus required minLength={3} maxLength={1000}
            placeholder="What's wrong? (spam, harassment, fake profile…)" value={reason} onChange={e => setReason(e.target.value)} />
          <button className="small danger">Send report</button>
          <button type="button" className="link small" onClick={() => setMode(null)}>Cancel</button>
        </form>
      )}
      {mode === 'block' && (
        <span className="inline-form" role="group" aria-label="Confirm block">
          <small>Block this person? You will no longer see each other's teams.</small>
          <button className="small danger" onClick={block}>Block</button>
          <button className="link small" onClick={() => setMode(null)}>Cancel</button>
        </span>
      )}
      {msg && <small role="status"> {msg}</small>}
    </span>
  )
}
