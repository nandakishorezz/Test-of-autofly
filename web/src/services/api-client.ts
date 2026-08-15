import { getApiBaseUrl } from '@/constants/api'

// Terminal guard for the current Demo session generation. Once any request confirms
// the active demo session is genuinely gone (not just this one request failing), this
// flips true and STAYS true — regardless of how many other requests were already
// in-flight at that moment — until the app explicitly starts a new demo session or
// disconnects (connection-store.ts calls resetDemoSessionGuard() in both places).
// This is what stops a slower, stale in-flight request from falling through to the
// real-session refresh/logout path after a faster request already established
// "Demo Session Expired" — see DEMO_MODE_SESSION_FIX/P10_1_R1_TEST_REPORT.md.
let demoSessionExpired = false

export function resetDemoSessionGuard() {
  demoSessionExpired = false
}

export class ApiError extends Error {
  status: number
  detail: unknown

  constructor(status: number, message: string, detail?: unknown) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.detail = detail
  }
}

interface RequestOptions {
  method?: 'GET' | 'POST' | 'DELETE' | 'PUT' | 'PATCH'
  body?: unknown
  signal?: AbortSignal
}

async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { method = 'GET', body, signal } = options

  const baseUrl = getApiBaseUrl()
  const isRemote = baseUrl.includes('100.') || baseUrl.includes('ts.net') || baseUrl.includes('tailscale')
  const defaultHeaders: Record<string, string> = {
    'X-DronAI-Transport': isRemote ? 'REMOTE' : 'LOCAL'
  }
  const demoToken = localStorage.getItem('demo_access_token')
  if (demoToken) {
    defaultHeaders['Authorization'] = `Bearer ${demoToken}`
  }
  if (body !== undefined) {
    defaultHeaders['Content-Type'] = 'application/json'
  }

  let response: Response
  try {
    response = await fetch(`${baseUrl}${path}`, {
      method,
      signal,
      headers: defaultHeaders,
      body: body !== undefined ? JSON.stringify(body) : undefined,
      credentials: 'include',
    })
  } catch (cause) {
    throw new ApiError(0, 'DronAI Agent Unreachable — check your network connection to the drone.', cause)
  }

  const text = await response.text()
  
  if (response.ok && response.headers.get('content-type')?.includes('text/html')) {
    throw new ApiError(500, 'Received HTML instead of JSON (likely dev server fallback)', text)
  }

  const data = text ? safeJsonParse(text) : null

  if (response.status === 401 && path !== '/auth/refresh' && path !== '/auth/pair') {
    if (demoSessionExpired) {
      // An earlier request (possibly one that started after this one) already
      // established the terminal "Demo Session Expired" state for the current demo
      // generation. This request's 401 is stale fallout from that same dead session —
      // it must not re-dispatch anything, and it must NOT fall through to the
      // real-session refresh/auth-expired branch below (that was the exact race that
      // caused the app to land back on "Device Pairing" — see
      // DEMO_MODE_SESSION_FIX/P10_1_R1_TEST_REPORT.md). Just let this one request fail.
    } else if (demoToken) {
      // Demo sessions are a distinct credential class (server/services/auth_service.py
      // Role.DEMO_OPERATOR): /demo/enable never issues the refresh_token/client_id
      // cookie pair that /auth/refresh requires, so calling it here is guaranteed to
      // fail for a demo session (see DEMO_MODE_FORENSIC_AUDIT/16_FAILURE_TRACE.md).
      // Never attempt the real-session refresh flow for one.
      if (path === '/auth/me') {
        // This 401 IS the authoritative identity check — the demo session is genuinely
        // gone. First request to observe this wins; the guard blocks every other one.
        demoSessionExpired = true
        localStorage.removeItem('demo_access_token')
        window.dispatchEvent(new CustomEvent('demo-session-expired'))
      } else {
        // Distinguish a transient failure on this one request from the demo session
        // actually being gone (e.g. a backend restart wiped the in-memory session
        // store) by asking the authoritative endpoint directly, once, without
        // recursing back through this interceptor.
        let sessionStillValid = false
        try {
          const meRes = await fetch(`${baseUrl}/auth/me`, {
            credentials: 'include',
            headers: { Authorization: `Bearer ${demoToken}` },
          })
          sessionStillValid = meRes.ok
        } catch {
          sessionStillValid = false
        }
        // Re-check the guard after the await — another concurrent request may have
        // already won this race while this one was waiting on the network.
        if (!demoSessionExpired && !sessionStillValid) {
          demoSessionExpired = true
          localStorage.removeItem('demo_access_token')
          window.dispatchEvent(new CustomEvent('demo-session-expired'))
        }
        // If still valid (or another request already handled it), this was a
        // transient failure on this one request only — leave Demo Mode intact.
      }
    } else {
      // Real paired-session behavior — unchanged.
      try {
        const refreshHeaders: Record<string, string> = {}
        const refreshRes = await fetch(`${baseUrl}/auth/refresh`, {
          method: 'POST',
          credentials: 'include',
          headers: refreshHeaders
        })
        if (refreshRes.ok) {
          // Retry original request
          const retryRes = await fetch(`${baseUrl}${path}`, {
            method,
            signal,
            headers: defaultHeaders,
            body: body !== undefined ? JSON.stringify(body) : undefined,
            credentials: 'include',
          })
          const retryText = await retryRes.text()
          const retryData = retryText ? safeJsonParse(retryText) : null
          if (!retryRes.ok) {
            const detail = (retryData as { detail?: string } | null)?.detail
            throw new ApiError(retryRes.status, detail ?? retryRes.statusText, retryData)
          }
          return retryData as T
        } else {
          // Refresh failed, trigger auth logout event
          window.dispatchEvent(new CustomEvent('auth-expired'))
        }
      } catch {
        window.dispatchEvent(new CustomEvent('auth-expired'))
      }
    }
  }

  if (!response.ok) {
    const detail = (data as { detail?: string } | null)?.detail
    throw new ApiError(response.status, detail ?? response.statusText, data)
  }

  return data as T
}

function safeJsonParse(text: string): unknown {
  try {
    return JSON.parse(text)
  } catch {
    return text
  }
}

export async function apiGet<T>(path: string, signal?: AbortSignal): Promise<T> {
  return request<T>(path, { method: 'GET', signal })
}

export async function apiPost<T>(path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  return request<T>(path, { method: 'POST', body, signal })
}

export async function apiDelete<T>(path: string, signal?: AbortSignal): Promise<T> {
  return request<T>(path, { method: 'DELETE', signal })
}

export async function apiPut<T>(path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  return request<T>(path, { method: 'PUT', body, signal })
}

export async function apiPatch<T>(path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  return request<T>(path, { method: 'PATCH', body, signal })
}

export async function apiUploadFile<T>(path: string, file: File): Promise<T> {
  const form = new FormData()
  form.append('file', file)
  const baseUrl = getApiBaseUrl()
  const isRemote = baseUrl.includes('100.') || baseUrl.includes('ts.net') || baseUrl.includes('tailscale')
  const headers: Record<string, string> = { 'X-DronAI-Transport': isRemote ? 'REMOTE' : 'LOCAL' }
  const demoToken = localStorage.getItem('demo_access_token')
  if (demoToken) {
    headers['Authorization'] = `Bearer ${demoToken}`
  }

  const response = await fetch(`${baseUrl}${path}`, { 
    method: 'POST', 
    body: form,
    headers
  })
  const text = await response.text()
  const data = text ? safeJsonParse(text) : null
  if (!response.ok) {
    const detail = (data as { detail?: string } | null)?.detail
    throw new ApiError(response.status, detail ?? response.statusText, data)
  }
  return data as T
}

export function fileUrl(path: string): string {
  return `${getApiBaseUrl()}${path}`
}
