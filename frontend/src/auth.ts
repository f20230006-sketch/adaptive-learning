export type Role = 'STUDENT' | 'TEACHER' | 'REVIEWER' | 'ADMIN'
export type Profile = { id: string; email: string; displayName: string; role: Role; createdAt: string }
export type LoginResult = { token: string; user: Profile }
export const apiBase = import.meta.env.VITE_API_BASE_URL ?? ''
const tokenKey = 'adaptive-learning-session'

export const getToken = () => sessionStorage.getItem(tokenKey)
export const saveToken = (token: string) => sessionStorage.setItem(tokenKey, token)
export const clearToken = () => sessionStorage.removeItem(tokenKey)

export async function apiFetch(path: string, token?: string | null, options: RequestInit = {}) {
  const headers = new Headers(options.headers)
  if (token) headers.set('Authorization', `Bearer ${token}`)
  if (options.body && !headers.has('Content-Type')) headers.set('Content-Type', 'application/json')
  const response = await fetch(`${apiBase}${path}`, { ...options, headers })
  if (!response.ok) {
    let message = `Request failed (HTTP ${response.status}).`
    if (response.status === 503) message = 'The grading model is not configured on the backend yet.'
    if (response.status === 401) message = 'Your session has expired. Please sign in again.'
    throw new Error(message)
  }
  return response
}
