import { describe, expect, it, vi } from 'vitest'
import { api, getToken, setToken } from './api'

const reply = (status, body, headers = {}) =>
  vi.spyOn(globalThis, 'fetch').mockResolvedValue(new Response(JSON.stringify(body), { status, headers }))

describe('api()', () => {
  it('sends the bearer token and returns JSON', async () => {
    setToken('abc')
    const f = reply(200, [{ id: 1 }])
    expect(await api('/teams')).toEqual([{ id: 1 }])
    expect(f.mock.calls[0][1].headers.Authorization).toBe('Bearer abc')
  })

  it('returns the total from X-Total-Count when asked', async () => {
    reply(200, [{ id: 1 }], { 'X-Total-Count': '42' })
    expect(await api('/teams', { withTotal: true })).toEqual({ data: [{ id: 1 }], total: 42 })
  })

  it('turns FastAPI validation errors into one readable message', async () => {
    reply(422, { detail: [{ loc: ['body', 'name'], msg: 'Field required' }] })
    await expect(api('/teams', { method: 'POST', body: {} })).rejects.toThrow('name: Field required')
  })

  it('logs out on 401 when a token was set (expired session)', async () => {
    setToken('old')
    const onLogout = vi.fn()
    window.addEventListener('cc:logout', onLogout)
    reply(401, { detail: 'Invalid or expired token' })
    await expect(api('/me')).rejects.toMatchObject({ status: 401 })
    expect(getToken()).toBeNull()
    expect(onLogout).toHaveBeenCalledOnce()
    window.removeEventListener('cc:logout', onLogout)
  })

  it('does not fire a logout for a wrong password (no token yet)', async () => {
    const onLogout = vi.fn()
    window.addEventListener('cc:logout', onLogout)
    reply(401, { detail: 'Wrong email or password' })
    await expect(api('/auth/login', { method: 'POST', body: {} })).rejects.toThrow('Wrong email or password')
    expect(onLogout).not.toHaveBeenCalled()
    window.removeEventListener('cc:logout', onLogout)
  })
})
