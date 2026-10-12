import { useEffect, useState } from 'react'
import { apiFetch, type Profile, type Role } from './auth'

type Summary = { activeLearners: number; skills: { skillId: string; attempts: number; meanScore: number }[] }
const roles: Role[] = ['STUDENT', 'TEACHER', 'REVIEWER', 'ADMIN']

export default function AccountViews({ view, user, token, onUserChange, onLogout }: { view: string; user: Profile; token: string; onUserChange: (user: Profile) => void; onLogout: () => void }) {
  const [users, setUsers] = useState<Profile[]>([])
  const [summary, setSummary] = useState<Summary | null>(null)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState(false)
  useEffect(() => {
    const controller = new AbortController()
    const path = view === 'users' ? '/api/admin/users' : view === 'workspace' ? `/api/${user.role === 'REVIEWER' ? 'reviewer' : 'teacher'}/summary` : null
    if (!path) return
    apiFetch(path, token, { signal: controller.signal })
      .then((response) => response.json())
      .then((data: Profile[] | Summary) => { if (view === 'users') setUsers(data as Profile[]); else setSummary(data as Summary) })
      .catch((reason: unknown) => { if (!(reason instanceof Error && reason.name === 'AbortError')) setError(reason instanceof Error ? reason.message : 'Could not load data.') })
    return () => controller.abort()
  }, [view, token, user.role])
  async function updateName(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setError(''); setNotice('')
    try {
      const name = String(new FormData(event.currentTarget).get('displayName'))
      const response = await apiFetch('/api/auth/me', token, { method: 'PATCH', body: JSON.stringify({ displayName: name }) })
      onUserChange(await response.json() as Profile); setNotice('Profile updated.')
    } catch (reason) { setError(reason instanceof Error ? reason.message : 'Could not update profile.') }
    finally { setBusy(false) }
  }
  async function changePassword(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setError('')
    const form = event.currentTarget
    const data = new FormData(form)
    try {
      await apiFetch('/api/auth/password', token, { method: 'POST', body: JSON.stringify({ currentPassword: data.get('currentPassword'), newPassword: data.get('newPassword') }) })
      form.reset(); onLogout()
    } catch (reason) { setError(reason instanceof Error ? reason.message : 'Could not change password.') }
    finally { setBusy(false) }
  }
  async function changeRole(id: string, role: Role) {
    setBusy(true); setError(''); setNotice('')
    try {
      const response = await apiFetch(`/api/admin/users/${id}/role`, token, { method: 'PATCH', body: JSON.stringify({ role }) })
      const changed = await response.json() as Profile
      setUsers((current) => current.map((item) => item.id === id ? changed : item))
      setNotice(`${changed.displayName} is now a ${role.toLowerCase()}. Their previous sessions were ended.`)
    } catch (reason) { setError(reason instanceof Error ? reason.message : 'Could not update role.') }
    finally { setBusy(false) }
  }
  return <><div className="page-heading"><span className="section-label">{view === 'account' ? 'YOUR ACCOUNT' : view === 'users' ? 'ADMINISTRATION' : 'TEAM WORKSPACE'}</span><h1>{view === 'account' ? 'Profile & security' : view === 'users' ? 'People & roles' : user.role === 'REVIEWER' ? 'Evaluation overview' : 'Teaching overview'}</h1><p>{view === 'account' ? 'Manage your personal details and sign in credentials.' : view === 'users' ? 'Assign access to registered team members.' : 'An aggregate view of learner activity across the current question bank.'}</p></div>{error && <div className="error-banner" role="alert">{error}</div>}{notice && <div className="success-banner" role="status">{notice}</div>}
    {view === 'account' && <div className="account-grid"><section className="panel account-panel"><h2>Personal details</h2><p className="muted">{user.email} · {user.role.toLowerCase()}</p><form onSubmit={updateName}><label htmlFor="displayName">Display name</label><input id="displayName" name="displayName" defaultValue={user.displayName} required minLength={2} maxLength={80}/><button className="primary-button" disabled={busy}>Save profile</button></form></section><section className="panel account-panel"><h2>Security</h2><p className="muted">Changing your password signs out your active sessions.</p><form onSubmit={changePassword}><label htmlFor="currentPassword">Current password</label><input id="currentPassword" type="password" name="currentPassword" required autoComplete="current-password"/><label htmlFor="newPassword">New password</label><input id="newPassword" type="password" name="newPassword" required minLength={12} autoComplete="new-password"/><button className="primary-button" disabled={busy}>Change password</button></form><button className="text-button signout" type="button" onClick={onLogout}>Sign out</button></section></div>}
    {view === 'users' && <section className="panel"><div className="section-heading"><div><h2>Registered accounts</h2><p>{users.length} people</p></div></div><div className="people-list">{users.map((person) => <div className="person-row" key={person.id}><span className="avatar">{person.displayName.slice(0, 1).toUpperCase()}</span><div className="person-info"><strong>{person.displayName}{person.id === user.id ? ' (you)' : ''}</strong><small>{person.email}</small></div><select aria-label={`Role for ${person.displayName}`} value={person.role} disabled={busy || person.id === user.id} onChange={(event) => void changeRole(person.id, event.target.value as Role)}>{roles.map((role) => <option key={role} value={role}>{role[0] + role.slice(1).toLowerCase()}</option>)}</select></div>)}{users.length === 0 && <p className="muted">No accounts loaded yet.</p>}</div></section>}
    {view === 'workspace' && <><div className="metric-strip"><div><strong>{summary?.activeLearners ?? '—'}</strong><span>Active learners</span></div><div><strong>{summary?.skills.reduce((sum, skill) => sum + skill.attempts, 0) ?? '—'}</strong><span>Answers evaluated</span></div><div><strong>{summary?.skills.length ?? '—'}</strong><span>Skills observed</span></div></div><section className="panel"><h2>Skill performance</h2><p className="muted">Aggregate rubric scores from submitted answers. Individual responses are kept private.</p>{summary?.skills.map((skill) => <div className="skill-row" key={skill.skillId}><span className="skill-dot observed"/><div className="skill-name"><strong>{skill.skillId.replaceAll('_', ' ')}</strong><small>{skill.attempts} answers</small></div><div className="skill-meter"><span style={{ width: `${Math.round(skill.meanScore * 100)}%` }}/></div><span className="skill-value">{Math.round(skill.meanScore * 100)}%</span></div>)}{summary?.skills.length === 0 && <p className="muted">Results will appear after students submit answers.</p>}</section></>}
  </>
}
