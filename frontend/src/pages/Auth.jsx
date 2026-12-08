import { useEffect, useState } from 'react'
import { api } from '../api'
import { useAuth } from '../auth'
import { Err } from '../components/ui'

export default function Auth() {
  const { me, login } = useAuth()
  const [mode, setMode] = useState(me && !me.is_verified ? 'verify' : 'login')
  const [form, setForm] = useState({ email: me?.email || '', password: '', name: '', code: '' })
  const [error, setError] = useState('')
  const [info, setInfo] = useState('')
  const [unis, setUnis] = useState([])
  const [cooldown, setCooldown] = useState(0)
  useEffect(() => {
    if (cooldown <= 0) return
    const t = setTimeout(() => setCooldown(c => c - 1), 1000)
    return () => clearTimeout(t)
  }, [cooldown])
  useEffect(() => { api('/auth/universities').then(setUnis).catch(e => setError(`Couldn't reach the server: ${e.message}`)) }, [])
  const set = k => e => setForm({ ...form, [k]: e.target.value })

  const submit = async (e) => {
    e.preventDefault(); setError('')
    try {
      if (mode === 'register') {
        const r = await api('/auth/register', { method: 'POST', body: { email: form.email, password: form.password, name: form.name } })
        setInfo(r.message + (import.meta.env.DEV ? ' (Local dev: the code is printed in the API terminal.)' : ''))
        setForm({ ...form, code: '' }); setMode('verify'); setCooldown(60)
      } else if (mode === 'verify') {
        const r = await api('/auth/verify', { method: 'POST', body: { email: form.email, code: form.code } })
        await login(r.access_token)
      } else {
        const r = await api('/auth/login', { method: 'POST', body: { email: form.email, password: form.password } })
        await login(r.access_token)
      }
    } catch (err) {
      if (mode === 'login' && err.status === 403) { setMode('verify'); setInfo('Your email isn\'t verified yet. Enter your code or request a new one.') }
      else setError(err.message)
    }
  }

  const resend = async () => {
    setError('')
    try { const r = await api('/auth/resend', { method: 'POST', body: { email: form.email } }); setInfo(r.message); setCooldown(60) }
    catch (err) { setError(err.message) }
  }

  return (
    <div className="auth">
      <div className="hero">
        <h1>Find your hackathon team.</h1>
        <p>Post your idea, list the skills you need, and get ranked teammates from your own university.</p>
        {unis.length > 0 && <p className="muted">Sign up with your university email ({unis.map(u => '@' + u.email_domain).join(', ')}).</p>}
      </div>
      <form className="card" onSubmit={submit}>
        <h2>{mode === 'register' ? 'Create account' : mode === 'verify' ? 'Verify email' : 'Log in'}</h2>
        {info && <div className="info">{info}</div>}
        <label>University email<input type="email" value={form.email} onChange={set('email')} required /></label>
        {mode === 'register' && <label>Name<input value={form.name} onChange={set('name')} required /></label>}
        {mode !== 'verify' && <label>Password<input type="password" minLength={8} value={form.password} onChange={set('password')} required /></label>}
        {mode === 'verify' && <>
          <label>6-digit code<input inputMode="numeric" pattern="\d{6}" maxLength={6} value={form.code} onChange={set('code')} required /></label>
          <small className="muted">The code expires in 10 minutes. </small>
          <button type="button" className="link small" disabled={cooldown > 0 || !form.email} onClick={resend}>
            {cooldown > 0 ? `Resend code in ${cooldown}s` : 'Resend code'}</button>
        </>}
        <Err error={error} />
        <button className="primary">{mode === 'register' ? 'Sign up' : mode === 'verify' ? 'Verify' : 'Log in'}</button>
        <p className="muted">
          {mode === 'login'
            ? <>New here? <button type="button" className="link" onClick={() => setMode('register')}>Create an account</button></>
            : <>Have an account? <button type="button" className="link" onClick={() => setMode('login')}>Log in</button></>}
        </p>
      </form>
    </div>
  )
}
