import { useEffect, useState } from 'react'
import Dashboard from './App'
import { apiFetch, clearToken, getToken, saveToken, type LoginResult, type Profile } from './auth'
import './auth.css'

export default function AuthApp() {
  const [token, setToken] = useState<string | null>(getToken)
  const [user, setUser] = useState<Profile | null>(null)
  const [checking, setChecking] = useState(Boolean(token))
  const [register, setRegister] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  useEffect(() => {
    if (!token) return
    const controller = new AbortController()
    apiFetch('/api/auth/me', token, { signal: controller.signal })
      .then((response) => response.json() as Promise<Profile>)
      .then(setUser)
      .catch((reason: unknown) => {
        if (reason instanceof Error && reason.name === 'AbortError') return
        clearToken(); setToken(null); setError('Please sign in to continue.')
      })
      .finally(() => setChecking(false))
    return () => controller.abort()
  }, [token])
  function signOut() {
    if (token) void apiFetch('/api/auth/session', token, { method: 'DELETE' }).catch(() => undefined)
    clearToken(); setToken(null); setUser(null); setChecking(false); setRegister(false)
  }
  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setError('')
    const data = new FormData(event.currentTarget)
    const body = register
      ? { email: data.get('email'), displayName: data.get('displayName'), password: data.get('password') }
      : { email: data.get('email'), password: data.get('password') }
    try {
      const response = await apiFetch(`/api/auth/${register ? 'register' : 'login'}`, null, { method: 'POST', body: JSON.stringify(body) })
      const result = await response.json() as LoginResult
      saveToken(result.token); setUser(result.user); setToken(result.token)
    } catch (reason) { setError(reason instanceof Error ? reason.message : 'Could not sign in.') }
    finally { setBusy(false) }
  }
  if (checking) return <div className="auth-loading">Loading your workspace…</div>
  if (user && token) return <Dashboard key={user.id} user={user} token={token} onUserChange={setUser} onLogout={signOut}/>
  return <div className="auth-page"><div className="auth-intro"><div className="auth-brand"><span className="brand-mark">A<span>.</span></span><strong>Adaptive Learning</strong></div><span className="auth-eyebrow">MACHINE LEARNING FUNDAMENTALS</span><h1>Learn with a clearer picture of your progress.</h1><p>Take a short adaptive assessment, see your skill map, and find the next concept to practice.</p><div className="auth-benefits"><span>01 <strong>Assess your understanding</strong></span><span>02 <strong>Find your learning gaps</strong></span><span>03 <strong>Practice with feedback</strong></span></div></div><div className="auth-form-wrap"><form className="auth-card" onSubmit={submit}><span className="section-label">YOUR WORKSPACE</span><h2>{register ? 'Create your student account' : 'Welcome back'}</h2><p>{register ? 'Start your learning profile in a few seconds.' : 'Sign in to continue your assessment.'}</p>{error && <div className="error-banner" role="alert">{error}</div>}{register && <label>Full name<input name="displayName" required minLength={2} maxLength={80} autoComplete="name"/></label>}<label>Email address<input name="email" type="email" required autoComplete="email"/></label><label>Password<input name="password" type="password" required minLength={register ? 12 : 1} autoComplete={register ? 'new-password' : 'current-password'}/></label>{register && <small className="auth-help">Use at least 12 characters. Teacher and reviewer access is assigned by an administrator.</small>}<button className="primary-button" disabled={busy}>{busy ? 'Please wait…' : register ? 'Create account' : 'Sign in'}</button><div className="auth-switch">{register ? 'Already have an account?' : 'New to Adaptive Learning?'} <button type="button" onClick={() => { setRegister(!register); setError('') }}>{register ? 'Sign in' : 'Create account'}</button></div></form></div></div>
}
