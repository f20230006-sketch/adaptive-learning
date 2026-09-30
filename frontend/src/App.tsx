import { useEffect, useState } from 'react'
import './App.css'

type SkillProgress = { mastery: number; uncertainty: number; attempts: number }
type AssessmentState = {
  skills: Record<string, SkillProgress>
  answeredQuestionIds: string[]
}
type Question = {
  id: string
  question: string
  skill: string
  difficulty: number
  type: string
}
type Evaluation = {
  correctness: number
  skills_demonstrated: string[]
  skills_missing: string[]
  misconceptions: string[]
  evidence: string
}
type StepResponse = {
  state: AssessmentState
  question: Question | null
  evaluation: Evaluation | null
  hint: string | null
}

const apiBaseUrl = import.meta.env.VITE_API_BASE_URL ?? ''

async function postAssessment(
  path: string,
  body?: Record<string, unknown>,
): Promise<StepResponse> {
  const response = await fetch(`${apiBaseUrl}/api/assessment/${path}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: body ? JSON.stringify(body) : undefined,
  })
  if (!response.ok) {
    if (response.status === 503) {
      throw new Error('The grading model is not configured or available yet.')
    }
    throw new Error(`Assessment request failed (HTTP ${response.status}).`)
  }
  return response.json() as Promise<StepResponse>
}

function App() {
  const [apiStatus, setApiStatus] = useState<'checking' | 'online' | 'offline'>('checking')
  const [step, setStep] = useState<StepResponse | null>(null)
  const [answer, setAnswer] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    const controller = new AbortController()
    fetch(`${apiBaseUrl}/api/health`, { signal: controller.signal })
      .then((response) => setApiStatus(response.ok ? 'online' : 'offline'))
      .catch((reason: unknown) => {
        if (!(reason instanceof Error && reason.name === 'AbortError')) {
          setApiStatus('offline')
        }
      })
    return () => controller.abort()
  }, [])

  async function startAssessment() {
    setBusy(true)
    setError(null)
    try {
      setStep(await postAssessment('start'))
      setAnswer('')
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Could not start the assessment.')
    } finally {
      setBusy(false)
    }
  }

  async function submitAnswer(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!step?.question || !answer.trim()) return
    setBusy(true)
    setError(null)
    try {
      const next = await postAssessment('answer', {
        questionId: step.question.id,
        answer: answer.trim(),
        state: step.state,
      })
      setStep(next)
      setAnswer('')
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Could not grade this answer.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <main className="page">
      <header>
        <p className="eyebrow">Machine Learning fundamentals</p>
        <h1>Adaptive Learning</h1>
        <p className="intro">
          Answer a question, see what the system learned, and get a targeted follow-up.
        </p>
        <p className="status">API: <strong>{apiStatus}</strong></p>
      </header>

      {!step && (
        <section className="card">
          <h2>Ready to begin?</h2>
          <p>This pilot covers supervised learning, classification, unsupervised learning, and clustering.</p>
          <button type="button" disabled={busy || apiStatus === 'offline'} onClick={startAssessment}>
            {busy ? 'Starting…' : 'Start assessment'}
          </button>
        </section>
      )}

      {step?.evaluation && (
        <section className="card feedback" aria-live="polite">
          <h2>Feedback on your previous answer</h2>
          <p><strong>Rubric score:</strong> {Math.round(step.evaluation.correctness * 100)}%</p>
          <p>{step.evaluation.evidence}</p>
          {step.evaluation.misconceptions.length > 0 && (
            <p><strong>Possible misconception:</strong> {step.evaluation.misconceptions.join(', ')}</p>
          )}
          {step.hint && <p><strong>Hint:</strong> {step.hint}</p>}
        </section>
      )}

      {step?.question && (
        <section className="card">
          <p className="eyebrow">Question {step.state.answeredQuestionIds.length + 1} · {step.question.skill.replaceAll('_', ' ')}</p>
          <h2>{step.question.question}</h2>
          <form onSubmit={submitAnswer}>
            <label htmlFor="learner-answer">Your answer</label>
            <textarea
              id="learner-answer"
              value={answer}
              onChange={(event) => setAnswer(event.target.value)}
              rows={6}
              maxLength={4000}
              required
            />
            <button type="submit" disabled={busy || !answer.trim()}>
              {busy ? 'Evaluating…' : 'Submit answer'}
            </button>
          </form>
        </section>
      )}

      {step && !step.question && (
        <section className="card">
          <h2>Assessment paused</h2>
          <p>No further question is currently eligible. Review the skill profile below or start again.</p>
          <button type="button" disabled={busy} onClick={startAssessment}>Start again</button>
        </section>
      )}

      {step && (
        <section className="card">
          <h2>Estimated skill profile</h2>
          <p className="note">These estimates reflect observed answers, not a certified test score.</p>
          <ul className="skills">
            {Object.entries(step.state.skills).sort(([a], [b]) => a.localeCompare(b)).map(([id, progress]) => (
              <li key={id}>
                <span>{id.replaceAll('_', ' ')}</span>
                <strong>{progress.attempts === 0 ? 'Not assessed' : `${Math.round(progress.mastery * 100)}% estimate`}</strong>
              </li>
            ))}
          </ul>
        </section>
      )}

      {error && <p className="error" role="alert">{error}</p>}
    </main>
  )
}

export default App
