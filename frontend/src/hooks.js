import { useCallback, useEffect, useState } from 'react'
import { api } from './api'

// GET `path` on mount / when it changes; cancels the previous request so a slow old
// response can't overwrite a newer one. `reload()` fetches again. `path = null` skips.
export function useApi(path) {
  const [state, setState] = useState({ data: null, error: '', loading: true })
  const [version, setVersion] = useState(0)
  useEffect(() => {
    if (!path) return
    const ctl = new AbortController()
    api(path, { signal: ctl.signal })
      .then(data => setState({ data, error: '', loading: false }))
      .catch(e => { if (e.name !== 'AbortError') setState({ data: null, error: e.message, loading: false }) })
    return () => ctl.abort()
  }, [path, version])
  const reload = useCallback(() => setVersion(v => v + 1), [])
  return { ...state, reload }
}
