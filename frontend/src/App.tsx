import { useEffect, useState } from 'react'
import './App.css'

type ApiStatus = 'checking' | 'online' | 'offline'

function App() {
  const [apiStatus, setApiStatus] = useState<ApiStatus>('checking')

  useEffect(() => {
    const controller = new AbortController()
    const baseUrl = import.meta.env.VITE_API_BASE_URL ?? ''

    fetch(`${baseUrl}/api/health`, { signal: controller.signal })
      .then((response) => {
        if (!response.ok) throw new Error('API unavailable')
        return response.json() as Promise<{ status: string }>
      })
      .then((result) => setApiStatus(result.status === 'ok' ? 'online' : 'offline'))
      .catch((error: unknown) => {
        if (error instanceof Error && error.name !== 'AbortError') {
          setApiStatus('offline')
        }
      })

    return () => controller.abort()
  }, [])

  return (
    <main className="page">
      <p className="eyebrow">Adaptive learning for ML fundamentals</p>
      <h1>Adaptive Learning</h1>
      <p className="intro">
        Assess what a learner knows, identify a gap, teach to that gap, and reassess.
      </p>
      <section className="card" aria-label="Project status">
        <h2>Project scaffold</h2>
        <p>The learner assessment flow is planned for the first milestone.</p>
        <p>API status: <strong>{apiStatus}</strong></p>
      </section>
    </main>
  )
}

export default App
