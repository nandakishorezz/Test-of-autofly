import { create } from 'zustand'
import { apiGet, apiPost } from '@/services/api-client'
import { getApiBaseUrl } from '@/constants/api'

export const Role = {
  PUBLIC: "PUBLIC",
  READ_ONLY: "READ_ONLY",
  MISSION_OPERATOR: "MISSION_OPERATOR",
  FLIGHT_OPERATOR: "FLIGHT_OPERATOR",
  ADMIN: "ADMIN",
  DEMO_OPERATOR: "DEMO_OPERATOR"
} as const;

export type Role = typeof Role[keyof typeof Role];

interface MeResponse {
  client_id: string
  role: Role
}

interface AuthState {
  isAuthenticated: boolean
  role: Role
  isChecking: boolean
  // True when a previously-active Demo session was found to be genuinely invalid
  // (e.g. a backend restart wiped the in-memory session store). Distinct from a
  // plain "never paired" logout so the UI can offer "re-enter Demo Mode" instead
  // of the real bootstrap-PIN pairing flow. See DEMO_MODE_FORENSIC_AUDIT/16_FAILURE_TRACE.md.
  isDemoExpired: boolean
  checkAuth: () => Promise<void>
  pairDevice: (pin: string) => Promise<void>
  logout: () => Promise<void>
}

// A shared store (not per-component useState) so every consumer — App.tsx's render
// gate and TopStatusBar's Demo-Mode indicator alike — observes the exact same session
// state instead of each independently polling /auth/me and drifting out of sync (this
// mirrors the existing connection-store.ts pattern in this same directory).
export const useAuthStore = create<AuthState>((set, get) => ({
  isAuthenticated: false,
  role: Role.PUBLIC,
  isChecking: true,
  isDemoExpired: false,

  checkAuth: async () => {
    try {
      const me = await apiGet<MeResponse>('/auth/me')
      set({ isAuthenticated: true, role: me.role, isChecking: false, isDemoExpired: false })
    } catch {
      // Preserve isDemoExpired here: api-client.ts's 'demo-session-expired' listener
      // (below) may have just set it for this very failure, and it must survive this
      // catch's isAuthenticated/isChecking update rather than being clobbered back to false.
      set((prev) => ({ ...prev, isAuthenticated: false, role: Role.PUBLIC, isChecking: false }))
    }
  },

  pairDevice: async (pin: string) => {
    await apiPost('/auth/pair', { pin })
    await get().checkAuth()
  },

  logout: async () => {
    const baseUrl = getApiBaseUrl()
    const isRemote = baseUrl.includes('100.') || baseUrl.includes('ts.net') || baseUrl.includes('tailscale')
    await fetch(`${baseUrl}/auth/logout`, {
      method: 'POST',
      credentials: 'include',
      headers: { 'X-DronAI-Transport': isRemote ? 'REMOTE' : 'LOCAL' }
    })
    set({ isAuthenticated: false, role: Role.PUBLIC, isChecking: false, isDemoExpired: false })
  },
}))

// One-time wiring at module load (this module is a singleton, so this runs exactly
// once per page load — no React effect/StrictMode double-invocation concerns).
useAuthStore.getState().checkAuth()

window.addEventListener('auth-expired', () => {
  useAuthStore.setState({ isAuthenticated: false, role: Role.PUBLIC, isChecking: false, isDemoExpired: false })
})

window.addEventListener('demo-session-expired', () => {
  useAuthStore.setState({ isAuthenticated: false, role: Role.PUBLIC, isChecking: false, isDemoExpired: true })
})

export function useAuth() {
  return useAuthStore()
}
