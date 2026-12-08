import { useEffect, useState } from 'react'
import { api } from '../api'
import { useAuth } from '../App'
import { Err } from '../components/ui'

export default function Auth() {
  const { me, login } = useAuth()
  const [mode, setMode] = useState(me && !me.is_verified ? 'verify' : 'login')
  const [form, setForm] = useState({ email: me?.email || '', password: '', name: '', code: '' })
  const [error, setError] = useState('')
  const [info, setInfo] = useState('')
  const [unis, setUnis] = useState([])
  useEffect(() => { api('/auth/universities').then(setUnis).catch(() => {}) }, [])
  const set = k => e => setForm({ ...form, [k]: e.target.value })

  const submit = async (e) => {
    e.preventDefault(); setError('')
    try {
      if (mode === 'register') {
        const r = await api('/auth/register', { method: 'POST', body: { email: form.email, password: form.password, name: form.name } })
        setInfo(r.dev_code ? `Dev mode: your code is ${r.dev_code} (in production this is emailed).` : r.message)
        setForm({ ...form, code: r.dev_code || '' }); setMode('verify')
      } else if (mode === 'verify') {
        const r = await api('/auth/verify', { method: 'POST', body: { email: form.email, code: form.code } })
        await login(r.access_token)
      } else {
        const r = await api('/auth/login', { method: 'POST', body: { email: form.email, password: form.password } })
        await login(r.access_token)
      }
    } catch (err) { setError(err.message) }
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
        {mode === 'verify' && <label>6-digit code<input value={form.code} onChange={set('code')} required /></label>}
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
