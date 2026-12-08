import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { Navigate, NavLink, Route, Routes, useNavigate } from 'react-router-dom'
import { api, getToken, setToken } from './api'
import Auth from './pages/Auth'
import Profile from './pages/Profile'
import Hackathons from './pages/Hackathons'
import Teams from './pages/Teams'
import CreateTeam from './pages/CreateTeam'
import TeamDetail from './pages/TeamDetail'
import Dashboard from './pages/Dashboard'
import Admin from './pages/Admin'

const AuthCtx = createContext(null)
export const useAuth = () => useContext(AuthCtx)

export default function App() {
  const [me, setMe] = useState(null)
  const [loading, setLoading] = useState(!!getToken())
  const nav = useNavigate()

  const refresh = useCallback(async () => {
    if (!getToken()) { setMe(null); setLoading(false); return }
    try { setMe(await api('/me')) } catch { setToken(null); setMe(null) }
    setLoading(false)
  }, [])
  useEffect(() => { refresh() }, [refresh])

  const login = async (token) => { setToken(token); await refresh() }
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
