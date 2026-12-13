import { useEffect, useState } from 'react'
import RadarSkillMap from './RadarSkillMap'
import AccountViews from './AccountViews'
import { apiBase, apiFetch, type Profile } from './auth'
import './App.css'

type SkillProgress = { mastery: number; uncertainty: number; attempts: number; misconceptions?: string[]; resolvedMisconceptions?: string[] }
type State = { skills: Record<string, SkillProgress>; answeredQuestionIds: string[] }
type Skill = { id: string; name: string; prerequisites: string[] }
type Catalog = { skills: Skill[]; questionCount: number }
type Question = { id: string; question: string; skill: string; difficulty: number; type: string; purpose?: "INSTRUCTION" | "REMEDIATION" | "DIAGNOSTIC" }
type Evaluation = { correctness: number; skills_demonstrated: string[]; skills_missing: string[]; misconceptions: string[]; evidence: string; confidence?: number | null }
type ScoreUpdate = { skill: string; previousMastery: number | null; updatedMastery: number | null;
  decision: 'ACCEPTED' | 'WITHHELD_LOW_CONFIDENCE'; nextQuestionReason: string; nextQuestionScore?: Record<string, number> | null }
type InterventionType = 'APPLICATION_EXAMPLE' | 'MISCONCEPTION_CORRECTION' | 'HINT' | 'PREREQUISITE_LESSON'
const teachingLabels: Record<InterventionType, string> = {
  APPLICATION_EXAMPLE: 'Application example', MISCONCEPTION_CORRECTION: 'Misconception correction',
  HINT: 'Hint', PREREQUISITE_LESSON: 'Prerequisite lesson',
}
const misconceptionLabel = (id: string) => id.replace(/^mc_/, '').replaceAll('_', ' ')
const percent = (value: number | null | undefined) => value == null ? 'not yet assessed' : `${Math.round(value * 100)}%`
const scoreTerms: [string, string][] = [['weakness', 'Weakness'], ['uncertainty', 'Uncertainty'], ['importance', 'Importance'], ['infoValue', 'Info value'], ['repetition', '− Repetition'], ['total', 'Score']]
type Step = { state: State; question: Question | null; evaluation: Evaluation | null; hint: string | null; interventionType?: InterventionType | null; scoreUpdate?: ScoreUpdate | null }
type Attempt = { questionId: string; skillId: string; correctness: number; createdAt: string }
type View = 'overview' | 'assessment' | 'skills' | 'insights' | 'account' | 'workspace' | 'users'
async function post(path: string, token: string, body?: object): Promise<Step> {
  const response = await apiFetch(`/api/assessment/${path}`, token, { method: 'POST', body: body ? JSON.stringify(body) : undefined })
  return response.json() as Promise<Step>
}
function Icon({ name }: { name: View }) {
  const paths: Record<View, React.ReactNode> = {
    overview: <><rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/></>,
    assessment: <><path d="M7 3h8l4 4v14H7a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2Z"/><path d="M14 3v5h5M9 13h6M9 17h6"/></>,
    skills: <><circle cx="12" cy="4" r="2"/><circle cx="5" cy="19" r="2"/><circle cx="19" cy="19" r="2"/><path d="m11 6-5 11m7-11 5 11M7 19h10"/></>,
    insights: <><path d="M4 20V11h4v9M10 20V4h4v16M16 20v-7h4v7M3 20h18"/></>,
    account: <><circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/></>,
    workspace: <><rect x="3" y="4" width="18" height="16" rx="2"/><path d="M7 15l3-3 2 2 5-5"/></>,
    users: <><circle cx="9" cy="8" r="3"/><path d="M3 20a6 6 0 0 1 12 0M16 5a3 3 0 0 1 0 6M17 14a5 5 0 0 1 4 5"/></>,
  }
  return <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">{paths[name]}</svg>
}

function App({ user, token, onUserChange, onLogout }: { user: Profile; token: string; onUserChange: (user: Profile) => void; onLogout: () => void }) {
  const [view, setView] = useState<View>(user.role === 'STUDENT' ? 'overview' : 'workspace')
  const [status, setStatus] = useState<'checking' | 'online' | 'offline'>('checking')
  const [catalog, setCatalog] = useState<Catalog | null>(null)
  const [step, setStep] = useState<Step | null>(null)
  const [answer, setAnswer] = useState('')
  const [attempts, setAttempts] = useState<Attempt[] | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  useEffect(() => {
    const controller = new AbortController()
    fetch(`${apiBase}/api/health`, { signal: controller.signal })
      .then((response) => setStatus(response.ok ? 'online' : 'offline'))
      .catch((reason: unknown) => { if (!(reason instanceof Error && reason.name === 'AbortError')) setStatus('offline') })
    fetch(`${apiBase}/api/catalog`, { signal: controller.signal })
      .then(async (response) => { if (response.ok) setCatalog(await response.json() as Catalog) })
      .catch(() => undefined)
    if (user.role === 'STUDENT') {
      apiFetch('/api/assessment/current', token, { signal: controller.signal })
        .then(async (response) => { if (response.status !== 204) setStep(await response.json() as Step) })
        .catch((reason: unknown) => {
          if (!(reason instanceof Error && reason.name === 'AbortError')) {
            setError(reason instanceof Error ? reason.message : 'Could not load your assessment.')
          }
        })
    }
    return () => controller.abort()
  }, [token, user.role])
  useEffect(() => {
    if (view !== 'insights' || user.role !== 'STUDENT') return
    const controller = new AbortController()
    apiFetch('/api/student/attempts', token, { signal: controller.signal })
      .then(response => response.json() as Promise<Attempt[]>)
      .then(setAttempts)
      .catch((reason: unknown) => {
        if (!(reason instanceof Error && reason.name === 'AbortError')) {
          setError(reason instanceof Error ? reason.message : 'Could not load practice history.')
        }
      })
    return () => controller.abort()
  }, [token, user.role, view])
  const skills = catalog?.skills ?? Object.keys(step?.state.skills ?? {}).map((id) => ({ id, name: id.replaceAll('_', ' '), prerequisites: [] }))
  const name = (id: string) => skills.find((skill) => skill.id === id)?.name ?? id.replaceAll('_', ' ')
  const assessed = skills.filter((skill) => (step?.state.skills[skill.id]?.attempts ?? 0) > 0)
  const answered = step?.state.answeredQuestionIds.length ?? 0
  const average = assessed.length ? Math.round(assessed.reduce((sum, skill) => sum + (step?.state.skills[skill.id]?.mastery ?? 0), 0) / assessed.length * 100) : null
  const focus = assessed.filter((skill) => (step?.state.skills[skill.id]?.mastery ?? 1) < .75).sort((a, b) => (step?.state.skills[a.id]?.mastery ?? 1) - (step?.state.skills[b.id]?.mastery ?? 1))[0]
  async function start() {
    setBusy(true); setError(null)
    try { setStep(await post(step ? 'practice' : 'start', token)); setAnswer(''); setView('assessment') }
    catch (reason) { setError(reason instanceof Error ? reason.message : 'Could not start assessment.') }
    finally { setBusy(false) }
  }
  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!step?.question || !answer.trim()) return
    setBusy(true); setError(null)
    try { setStep(await post('answer', token, { questionId: step.question.id, answer: answer.trim() })); setAnswer('') }
    catch (reason) { setError(reason instanceof Error ? reason.message : 'Could not grade answer.') }
    finally { setBusy(false) }
  }
  function skillList(limit?: number) {
    return <div className="skill-list">{skills.slice(0, limit).map((skill) => {
      const progress = step?.state.skills[skill.id]
      const observed = (progress?.attempts ?? 0) > 0
      const value = observed ? Math.round(progress!.mastery * 100) : 0
      return <div className="skill-row" key={skill.id}><span className={`skill-dot ${observed ? 'observed' : ''}`}/><div className="skill-name"><strong>{skill.name}</strong><small>{skill.prerequisites.length ? `After ${skill.prerequisites.map(name).join(', ')}` : 'Foundation skill'}</small>{(progress?.misconceptions?.length ?? 0) > 0 && <small className="misconception-note">Misconception: {progress!.misconceptions!.map(misconceptionLabel).join(', ')}</small>}{(progress?.resolvedMisconceptions?.length ?? 0) > 0 && <small className="resolved-note">Corrected: {progress!.resolvedMisconceptions!.map(misconceptionLabel).join(', ')}</small>}</div><div className="skill-meter" role="progressbar" aria-label={`${skill.name} estimated mastery`} aria-valuenow={value} aria-valuemin={0} aria-valuemax={100}><span style={{ width: `${value}%` }}/></div><span className="skill-value">{observed ? `${value}%` : '—'}</span></div>
    })}</div>
  }
  function assessmentPanel(compact = false) {
    return <section className="panel assessment-panel"><div className="panel-heading"><span className="panel-icon blue"><Icon name="assessment"/></span><div><h2>{step ? 'Continue assessment' : 'Start your assessment'}</h2><p>{step ? 'Pick up where you left off.' : 'Get a clear picture of your ML foundations.'}</p></div>{step && <span className="question-count">Question {answered + 1}</span>}</div>
      {step?.question ? <><div className="question-box"><div className="question-meta"><span>{name(step.question.skill)}{step.question.type === 'ai_generated' && <em className="ai-tag">AI-generated question</em>}</span><span>Difficulty {Math.round(step.question.difficulty * 100)}%</span></div>{step.question.purpose === 'DIAGNOSTIC' && <p className="small-note">Diagnostic check. This skill has a prerequisite that still needs evidence or practice.</p>}{step.question.purpose === 'REMEDIATION' && <p className="small-note">Foundation follow-up. This question checks the skill from a different angle.</p>}<h3>{step.question.question}</h3></div>{compact ? <button className="primary-button" type="button" onClick={() => setView('assessment')}>Continue assessment →</button> : <form onSubmit={submit}><label htmlFor="answer">Your answer</label><textarea id="answer" rows={6} maxLength={4000} required value={answer} onChange={(event) => setAnswer(event.target.value)} placeholder="Explain your reasoning in your own words…"/><div className="form-foot"><span>{answer.length} / 4000 characters</span><button className="primary-button" type="submit" disabled={busy || !answer.trim()}>{busy ? 'Evaluating…' : 'Submit answer →'}</button></div></form>}</> : <div className="empty-panel"><h3>{step ? 'Assessment paused' : 'Learn where you stand'}</h3><p>{step ? `${step.scoreUpdate?.nextQuestionReason ?? 'This session is complete.'} Start the next practice session to continue with your saved skill estimates.` : 'Answer short questions and get a targeted next step based on your response.'}</p>{step && skills.some((skill) => (step.state.skills[skill.id]?.misconceptions?.length ?? 0) > 0 || ((step.state.skills[skill.id]?.attempts ?? 0) > 0 && (step.state.skills[skill.id]?.mastery ?? 1) < .6)) && <ul className="session-summary">{skills.filter((skill) => (step.state.skills[skill.id]?.misconceptions?.length ?? 0) > 0 || ((step.state.skills[skill.id]?.attempts ?? 0) > 0 && (step.state.skills[skill.id]?.mastery ?? 1) < .6)).map((skill) => <li key={skill.id}><strong>{skill.name}</strong> {percent(step.state.skills[skill.id]?.mastery)}{(step.state.skills[skill.id]?.misconceptions?.length ?? 0) > 0 && ` · ${step.state.skills[skill.id]!.misconceptions!.map(misconceptionLabel).join(', ')}`}</li>)}</ul>}<button className="primary-button" type="button" disabled={busy || status === 'offline'} onClick={start}>{busy ? 'Starting…' : step ? 'Next practice session →' : 'Start assessment →'}</button></div>}</section>
  }
  const navItems: View[] = [...(user.role === 'STUDENT' ? ['overview', 'assessment', 'skills', 'insights'] as View[] : []), ...(user.role !== 'STUDENT' ? ['workspace'] as View[] : []), ...(user.role === 'ADMIN' ? ['users'] as View[] : []), 'account']
  return <div className="app-shell"><aside className="sidebar"><div className="brand"><span className="brand-mark">A<span>.</span></span><span>Adaptive<br/>Learning</span></div><nav aria-label="Main navigation">{navItems.map((item) => <button type="button" className={`nav-item ${view === item ? 'active' : ''}`} key={item} onClick={() => setView(item)}><Icon name={item}/><span>{item === 'skills' ? 'Skill map' : item === 'users' ? 'People & roles' : item[0].toUpperCase() + item.slice(1)}</span></button>)}</nav><div className="sidebar-bottom"><strong>{user.displayName}</strong><span>{user.role.toLowerCase()} account</span></div></aside>
    <div className="main-area"><header className="topbar"><button className="topbar-user" type="button" onClick={() => setView('account')}>{user.displayName} <small>{user.role.toLowerCase()}</small></button><div className="topbar-actions"><span className={`connection ${status}`}><i/>{status === 'online' ? 'API connected' : status === 'checking' ? 'Connecting…' : 'API offline'}</span><button className="topbar-signout" type="button" onClick={onLogout}>Sign out</button></div></header><main className="content">{error && <div className="error-banner" role="alert">{error}<button type="button" onClick={() => setError(null)} aria-label="Dismiss">×</button></div>}
      {view === 'overview' && <><div className="page-heading"><span className="section-label">YOUR WORKSPACE</span><h1>Build your ML foundations</h1><p>Adaptive assessments, personalized practice, and clear next steps — all in one place.</p></div><div className="metric-strip"><div><strong>{answered}</strong><span>Questions answered</span></div><div><strong>{assessed.length}<small> / {skills.length || '—'}</small></strong><span>Skills explored</span></div><div><strong>{average === null ? '—' : `${average}%`}</strong><span>Average observed mastery</span></div></div><div className="dashboard-grid">{assessmentPanel(true)}<section className="panel coverage-panel"><div className="panel-heading"><span className="panel-icon mint"><Icon name="skills"/></span><div><h2>Skill coverage</h2><p>{skills.length} skills in the current catalog</p></div></div>{skillList(5)}<button className="text-button full-row" type="button" onClick={() => setView('skills')}>Show all skills →</button></section><section className="panel focus-panel"><div className="panel-heading"><span className="panel-icon blue"><Icon name="insights"/></span><div><h2>Learning focus</h2><p>Where to spend your next effort</p></div></div><div className="focus-content"><span className="section-label">{focus ? 'RECOMMENDED REVIEW' : 'NEXT STEP'}</span><h3>{focus ? focus.name : step?.question ? name(step.question.skill) : 'Begin with an assessment'}</h3><p>{focus ? `Your current estimate is ${Math.round((step?.state.skills[focus.id]?.mastery ?? 0) * 100)}%. Review this concept and try another question.` : step?.question ? 'Continue the current question to build your profile.' : 'The first question establishes a starting point for personalized practice.'}</p><button className="text-button" type="button" onClick={() => setView(focus ? 'skills' : 'assessment')}>{focus ? 'Open skill map' : 'Go to assessment'} →</button></div></section><section className="panel feedback-panel"><div className="panel-heading"><span className="panel-icon mint"><Icon name="assessment"/></span><div><h2>Latest feedback</h2><p>From your most recent answer</p></div></div>{step?.evaluation ? <div className="feedback-content"><span className="score-badge"><strong>{Math.round(step.evaluation.correctness * 100)}%</strong><small>Rubric score</small></span><div><p>{step.evaluation.evidence}</p>{step.hint && <small><strong>{step.interventionType ? teachingLabels[step.interventionType] : 'Hint'}:</strong> {step.hint}</small>}</div></div> : <p className="empty-feedback">Your feedback will appear after your first answer.</p>}</section></div></>}
      {view === 'assessment' && <><div className="page-heading"><span className="section-label">ADAPTIVE ASSESSMENT</span><h1>Practice with purpose</h1><p>Explain your thinking. Each answer helps choose a useful follow-up.</p></div><div className="assessment-layout"><div>{step?.evaluation && <section className="panel feedback-detail" aria-live="polite"><div className="feedback-content"><span className="score-badge"><strong>{Math.round(step.evaluation.correctness * 100)}%</strong><small>Rubric score</small></span><div><h2>Feedback on your answer</h2><p>{step.evaluation.evidence}</p>{step.evaluation.confidence != null && <p className="small-note">Model-reported confidence: {Math.round(step.evaluation.confidence * 100)}% (uncalibrated)</p>}{step.scoreUpdate?.decision === 'WITHHELD_LOW_CONFIDENCE' && <p className="small-note">Mastery update withheld due to low confidence.</p>}{step.evaluation.skills_demonstrated.length > 0 && <p><strong>Demonstrated:</strong> {step.evaluation.skills_demonstrated.map(name).join(', ')}</p>}{step.evaluation.skills_missing.length > 0 && <p><strong>Needs practice:</strong> {step.evaluation.skills_missing.map(name).join(', ')}</p>}</div></div>{step.evaluation.misconceptions.length > 0 && <p><strong>Possible misconception:</strong> {step.evaluation.misconceptions.map(id => id.replace(/^mc_/, '').replaceAll('_', ' ')).join(', ')}</p>}{step.hint && <p className="hint"><strong>{step.interventionType ? teachingLabels[step.interventionType] : 'Try this'}:</strong> {step.hint}</p>}{step.scoreUpdate && <div className="why-panel"><p><strong>{name(step.scoreUpdate.skill)} estimate:</strong> {percent(step.scoreUpdate.previousMastery)} → {percent(step.scoreUpdate.updatedMastery)}{step.scoreUpdate.decision === 'WITHHELD_LOW_CONFIDENCE' ? ' (unchanged: low grader confidence)' : ''}</p><p><strong>{step.question ? 'Why this next question' : 'Session status'}:</strong> {step.scoreUpdate.nextQuestionReason.split(' Score: ')[0]}</p>{step.scoreUpdate.nextQuestionScore && <div className="score-terms">{scoreTerms.map(([key, label]) => <span key={key} className={key === 'total' ? 'total' : ''}>{label} <b>{(step.scoreUpdate!.nextQuestionScore![key] ?? 0).toFixed(2)}</b></span>)}</div>}</div>}</section>}{assessmentPanel()}</div><aside className="panel assessment-side"><h2>Your progress</h2><strong className="large-number">{answered}</strong><p>questions answered</p><div className="divider"/><h3>Current focus</h3><p>{step?.question ? name(step.question.skill) : 'Start to see your next focus'}</p><div className="divider"/><p className="small-note">Mastery estimates are based on observed answers. Unassessed skills have no score yet.</p></aside></div></>}
      {view === 'skills' && <><div className="page-heading"><span className="section-label">SKILL MAP</span><h1>Your learning path</h1><p>Explore the current skill graph, prerequisites, and your observed progress.</p></div><section className="panel skills-panel"><div className="section-heading"><div><h2>Machine learning fundamentals</h2><p>{assessed.length} of {skills.length} skills assessed</p></div><span>{catalog?.questionCount ?? '—'} questions in catalog</span></div>{skills.length > 0 ? <RadarSkillMap skills={skills} progress={step?.state.skills}/> : <p className="radar-note">Skill map will appear when the catalog loads.</p>}<div className="skill-details"><h3>Skill details</h3>{skillList()}</div></section></>}
      {view === 'insights' && <><div className="page-heading"><span className="section-label">INSIGHTS</span><h1>Understand your progress</h1><p>See what the assessment has observed and where to focus next.</p></div><div className="insight-grid"><section className="panel"><h2>Assessment summary</h2><strong className="large-number">{answered}</strong><p>questions answered</p><div className="divider"/><p>{assessed.length} of {skills.length} skills assessed</p><p>Average observed mastery: <strong>{average === null ? 'Not available yet' : `${average}%`}</strong></p></section><section className="panel"><h2>Recommended focus</h2><h3>{focus?.name ?? 'Keep assessing'}</h3><p>{focus ? 'This is your lowest observed skill estimate. Revisit this concept.' : 'Answer more questions to reveal specific learning gaps.'}</p><button className="text-button" type="button" onClick={() => setView(focus ? 'skills' : 'assessment')}>Open {focus ? 'skill map' : 'assessment'} →</button></section><section className="panel insight-wide"><h2>Recent practice history</h2>{attempts === null ? <p>Loading attempts…</p> : attempts.length === 0 ? <p>Submit an answer to begin your history.</p> : <ul className="practice-history">{attempts.map((attempt, index) => <li key={attempt.questionId + attempt.createdAt + index}><span>{name(attempt.skillId)}</span><time dateTime={attempt.createdAt}>{new Date(attempt.createdAt).toLocaleString()}</time><strong>{Math.round(attempt.correctness * 100)}%</strong></li>)}</ul>}<h2>What these numbers mean</h2><p>Skill percentages are simple estimates from graded answers, not certified scores. Unanswered skills stay unassessed. A rubric score is separate from your overall skill estimate.</p></section></div></>}
      {['account', 'workspace', 'users'].includes(view) && <AccountViews view={view} user={user} token={token} onUserChange={onUserChange} onLogout={onLogout}/>}
    </main></div></div>
}
export default App
