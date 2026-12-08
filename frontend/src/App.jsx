import { useCallback, useEffect, useState } from 'react'
import { Navigate, NavLink, Route, Routes, useNavigate } from 'react-router-dom'
import { api, getToken, setToken } from './api'
import { AuthCtx } from './auth'
import Auth from './pages/Auth'
import Profile from './pages/Profile'
import Hackathons from './pages/Hackathons'
import Teams from './pages/Teams'
import CreateTeam from './pages/CreateTeam'
import TeamDetail from './pages/TeamDetail'
import Dashboard from './pages/Dashboard'
import Admin from './pages/Admin'

export default function App() {
  const [me, setMe] = useState(null)
  const [loading, setLoading] = useState(!!getToken())
  const [version, setVersion] = useState(0)   // bump to re-read /me
  const [notice, setNotice] = useState('')
  const nav = useNavigate()

  useEffect(() => {
    if (!getToken()) return
    let live = true
    api('/me')
      .then(u => { if (live) setMe(u) })
      .catch(() => { if (live) { setToken(null); setMe(null) } })
      .finally(() => { if (live) setLoading(false) })
    return () => { live = false }
  }, [version])
  const refresh = useCallback(() => setVersion(v => v + 1), [])

  // api.js fires this when a request comes back 401 (token expired or account deleted)
  useEffect(() => {
    const onLogout = () => { setMe(null); setNotice('Your session ended. Please log in again.'); nav('/') }
    window.addEventListener('cc:logout', onLogout)
    return () => window.removeEventListener('cc:logout', onLogout)
  }, [nav])

  const login = async (token) => { setToken(token); setNotice(''); setMe(await api('/me')) }
  const logout = () => { setToken(null); setMe(null); nav('/') }

  if (loading) return <div className="center">Loading…</div>
  const ok = me?.is_verified
  const profileEmpty = ok && (!me.skills?.length || !me.contact_handle)

  return (
    <AuthCtx.Provider value={{ me, setMe, login, logout, refresh }}>
      <header className="topbar">
        <NavLink to="/" className="brand">🤝 CampusConnect</NavLink>
        {ok && (
          <nav>
            <NavLink to="/teams">Find teams</NavLink>
            <NavLink to="/hackathons">Hackathons</NavLink>
            <NavLink to="/dashboard">My stuff</NavLink>
            <NavLink to="/profile">Profile</NavLink>
            {me.is_admin && <NavLink to="/admin">Moderation</NavLink>}
            {import.meta.env.VITE_FEEDBACK_URL && <a href={import.meta.env.VITE_FEEDBACK_URL} target="_blank" rel="noreferrer">Feedback</a>}
            <button className="link" onClick={logout}>Log out</button>
          </nav>
        )}
      </header>
      <main className="container">
        {notice && !ok && <div className="banner" role="status">{notice}</div>}
        {profileEmpty && <div className="banner">Add your skills and a contact handle in your <NavLink to="/profile">profile</NavLink> so teams can find you.</div>}
        <Routes>
          {!ok ? (
            <Route path="*" element={<Auth />} />
          ) : (<>
            <Route path="/" element={<Navigate to="/teams" />} />
            <Route path="/teams" element={<Teams />} />
            <Route path="/teams/new" element={<CreateTeam />} />
            <Route path="/teams/:id" element={<TeamDetail />} />
            <Route path="/hackathons" element={<Hackathons />} />
            <Route path="/dashboard" element={<Dashboard />} />
            <Route path="/profile" element={<Profile />} />
            {me.is_admin && <Route path="/admin" element={<Admin />} />}
            <Route path="*" element={<Navigate to="/teams" />} />
          </>)}
        </Routes>
      </main>
    </AuthCtx.Provider>
  )
}
