import { create } from 'zustand'
import { getApiBaseUrl, setApiBaseUrl } from '@/constants/api'
import { resetDemoSessionGuard } from '@/services/api-client'

export type ConnectionLifecycle = 'NO_AGENT_SELECTED' | 'CONNECTING' | 'IDENTITY_VERIFIED' | 'AGENT_UNREACHABLE'

export interface AgentIdentity {
  agent_id: string
  display_name: string
  identity_version: number
  pixhawk_system_id: number | null
  agent_version: string
}

interface ConnectionState {
  lifecycle: ConnectionLifecycle
  identity: AgentIdentity | null
  error: string | null
  verifyIdentity: (url?: string) => Promise<void>
  disconnectAgent: () => void
}

export const useConnectionStore = create<ConnectionState>((set) => ({
  lifecycle: getApiBaseUrl() ? 'CONNECTING' : 'NO_AGENT_SELECTED',
  identity: null,
  error: null,

  verifyIdentity: async (url?: string) => {
    if (url === "DEMO_MODE") {
      set({ lifecycle: 'CONNECTING', error: null })
      try {
        let localApi = import.meta.env.VITE_API_BASE_URL ?? (import.meta.env.DEV ? 'http://localhost:8000' : '')
        if (!localApi && window.location.hostname === 'localhost' && window.location.port !== '8000') {
          localApi = 'http://localhost:8000'
        }
        const res = await fetch(`${localApi}/demo/enable`, { method: 'POST', credentials: 'include' })
        if (!res.ok) {
           const text = await res.text()
           throw new Error(`Demo Mode unavailable: ${res.status} ${text}`)
        }
        const data = await res.json()
        if (data.access_token) {
          localStorage.setItem('demo_access_token', data.access_token)
        }
        // Fresh demo session generation — clear any stale "Demo Session Expired"
        // guard left over from a previous dead session so this new one can be
        // correctly detected if it later dies too.
        resetDemoSessionGuard()
        setApiBaseUrl(localApi)
        // Now that it's enabled, we just verify identity as normal against localApi
        url = localApi
      } catch (err: any) {
        console.error("Demo mode activation failed:", err)
        set({ 
          error: err.message || 'Demo Mode Unavailable',
          lifecycle: 'AGENT_UNREACHABLE',
          identity: null
        })
        return
      }
    }

    if (url !== undefined && url !== "DEMO_MODE") {
      setApiBaseUrl(url)
    }
    
    const currentUrl = url !== undefined && url !== "DEMO_MODE" ? url : getApiBaseUrl()
    if (currentUrl === null || currentUrl === undefined) {
      set({ lifecycle: 'NO_AGENT_SELECTED' })
      return
    }

    set({ lifecycle: 'CONNECTING', error: null })

    try {
      const res = await fetch(`${currentUrl}/agent/identity`)
      if (!res.ok) {
        throw new Error(`Failed to fetch identity: HTTP ${res.status}`)
      }
      const text = await res.text()
      if (res.headers.get('content-type')?.includes('text/html') || text.trim().startsWith('<')) {
         throw new Error('Received HTML from agent/identity (likely Vite SPA fallback)')
      }
      
      const data = JSON.parse(text) as AgentIdentity
      if (!data.agent_id) {
        throw new Error('Endpoint did not return a valid DronAI Agent Identity')
      }
      
      set({ identity: data, lifecycle: 'IDENTITY_VERIFIED' })
    } catch (err: any) {
      console.error("Identity verification failed:", err)
      set({ 
        error: err.message || 'Agent Unreachable',
        lifecycle: 'AGENT_UNREACHABLE',
        identity: null
      })
    }
  },

  disconnectAgent: async () => {
    const baseUrl = getApiBaseUrl()
    if (baseUrl) {
      try {
        const isRemote = baseUrl.includes('100.') || baseUrl.includes('ts.net') || baseUrl.includes('tailscale')
        await fetch(`${baseUrl}/auth/logout`, { 
          method: 'POST', 
          credentials: 'include',
          headers: { 'X-DronAI-Transport': isRemote ? 'REMOTE' : 'LOCAL' }
        })
      } catch (err) {
        console.error("Failed to cleanly logout during disconnect", err)
      }
    }
    
    setApiBaseUrl(null)
    localStorage.removeItem('demo_access_token')
    resetDemoSessionGuard()
    window.dispatchEvent(new CustomEvent('auth-expired'))
    
    set({
      identity: null,
      error: null,
      lifecycle: 'NO_AGENT_SELECTED'
    })
  }
}))
