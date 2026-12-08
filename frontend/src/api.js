const BASE = (import.meta.env.VITE_API_URL || '') + '/api'

export function getToken() { return localStorage.getItem('cc_token') }
export function setToken(t) {
  if (t) localStorage.setItem('cc_token', t)
  else localStorage.removeItem('cc_token')
}

// `signal` lets a page cancel a stale request (e.g. when filters change quickly).
// `withTotal` returns { data, total } using the X-Total-Count header of paginated lists.
export async function api(path, { method = 'GET', body, signal, withTotal = false } = {}) {
  const headers = { 'Content-Type': 'application/json' }
  const token = getToken()
  if (token) headers.Authorization = `Bearer ${token}`
  const res = await fetch(BASE + path, { method, headers, signal, body: body ? JSON.stringify(body) : undefined })
  const data = res.status === 204 ? null : await res.json().catch(() => null)
  if (!res.ok) {
    // Expired or revoked session: drop the token and tell the app to show the login page (audit F3)
    if (res.status === 401 && token) { setToken(null); window.dispatchEvent(new Event('cc:logout')) }
    const d = data?.detail
    const msg = Array.isArray(d) ? d.map(e => `${e.loc?.at(-1)}: ${e.msg}`).join(', ') : d || res.statusText
    const err = new Error(msg); err.status = res.status; throw err
  }
  return withTotal ? { data, total: Number(res.headers.get('X-Total-Count') ?? data?.length ?? 0) } : data
}
