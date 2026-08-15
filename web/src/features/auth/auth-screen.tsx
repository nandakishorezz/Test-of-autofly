import { useState } from 'react'
import { useAuth } from '@/hooks/use-auth'
import { Loader2, ShieldCheck, AlertTriangle, RefreshCw } from 'lucide-react'
import { useConnectionStore } from '@/store/connection-store'

export function AuthScreen() {
  const { pairDevice, isChecking, isAuthenticated, isDemoExpired, checkAuth } = useAuth()
  const { identity, verifyIdentity } = useConnectionStore()
  const [pin, setPin] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)
  const [demoError, setDemoError] = useState<string | null>(null)
  const [demoLoading, setDemoLoading] = useState(false)

  if (isChecking) {
    return (
      <div className="flex h-screen w-screen items-center justify-center bg-canvas">
        <Loader2 className="h-8 w-8 animate-spin text-accent-500" />
      </div>
    )
  }

  if (isAuthenticated) {
    return null
  }

  // A Demo session that was found to be genuinely invalid (see
  // DEMO_MODE_FORENSIC_AUDIT/16_FAILURE_TRACE.md) must never route the operator into
  // the real bootstrap-PIN pairing flow below — offer to re-enter Demo Mode instead.
  if (isDemoExpired) {
    const handleReenterDemo = async () => {
      setDemoLoading(true)
      setDemoError(null)
      try {
        await verifyIdentity('DEMO_MODE')
        const { lifecycle, error: connError } = useConnectionStore.getState()
        if (lifecycle !== 'IDENTITY_VERIFIED') {
          setDemoError(connError || 'Could not re-enter Demo Mode.')
          return
        }
        await checkAuth()
      } catch (err: any) {
        setDemoError(err?.message || 'Could not re-enter Demo Mode.')
      } finally {
        setDemoLoading(false)
      }
    }

    return (
      <div className="flex h-full w-full items-center justify-center bg-canvas p-4">
        <div className="w-full max-w-md rounded-xl border border-border-dim bg-surface p-8 shadow-xl">
          <div className="mb-8 text-center">
            <div className="mx-auto mb-4 flex h-16 w-16 items-center justify-center rounded-full bg-amber-500/10">
              <RefreshCw className="h-8 w-8 text-amber-500" />
            </div>
            <h1 className="text-2xl font-bold tracking-tight text-content">Demo Session Expired</h1>
            <p className="text-content-dim mt-2 text-sm">
              This simulation session is no longer recognized by the agent (for example,
              after a backend restart). No hardware or real agent is involved — you can
              start a fresh Demo session immediately.
            </p>
          </div>

          {demoError && (
            <div className="mb-6 flex items-start gap-2 rounded-md bg-red-500/10 p-3 text-sm text-red-400">
              <AlertTriangle className="h-5 w-5 shrink-0" />
              <p>{demoError}</p>
            </div>
          )}

          <button
            type="button"
            onClick={handleReenterDemo}
            disabled={demoLoading}
            className="flex w-full justify-center rounded-md bg-accent-500 px-3 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-accent-400 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent-500 disabled:opacity-50"
          >
            {demoLoading ? <Loader2 className="h-5 w-5 animate-spin" /> : 'Re-enter Demo Mode'}
          </button>
        </div>
      </div>
    )
  }

  const handlePair = async (e: React.FormEvent) => {
    e.preventDefault()
    setLoading(true)
    setError(null)
    try {
      await pairDevice(pin)
    } catch (err: any) {
      setError(err?.message || 'Authentication failed. Check PIN.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="flex h-full w-full items-center justify-center bg-canvas p-4">
      <div className="w-full max-w-md rounded-xl border border-border-dim bg-surface p-8 shadow-xl">
        <div className="mb-8 text-center">
          <div className="mx-auto mb-4 flex h-16 w-16 items-center justify-center rounded-full bg-accent-500/10">
            <ShieldCheck className="h-8 w-8 text-accent-500" />
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-content">Device Pairing</h1>
          {identity && (
            <p className="mt-2 text-sm font-semibold text-accent-500">
              Agent: {identity.agent_id}
            </p>
          )}
          <p className="mt-2 text-sm text-content-dim">
            Enter the bootstrap PIN to pair your device and establish a secure connection.
          </p>
        </div>

        <form onSubmit={handlePair} className="space-y-6">
          <div>
            <label htmlFor="pin" className="block text-sm font-medium text-content">
              Bootstrap PIN
            </label>
            <div className="mt-2">
              <input
                id="pin"
                name="pin"
                type="text"
                autoComplete="off"
                required
                value={pin}
                onChange={(e) => setPin(e.target.value)}
                className="block w-full rounded-md border-0 bg-canvas py-2.5 px-3 text-content shadow-sm ring-1 ring-inset ring-border-dim placeholder:text-content-dim focus:ring-2 focus:ring-inset focus:ring-accent-500 sm:text-sm"
                placeholder="Enter PIN from console"
              />
            </div>
          </div>

          {error && (
            <div className="flex items-start gap-2 rounded-md bg-red-500/10 p-3 text-sm text-red-400">
              <AlertTriangle className="h-5 w-5 shrink-0" />
              <p>{error}</p>
            </div>
          )}

          <button
            type="submit"
            disabled={loading || !pin}
            className="flex w-full justify-center rounded-md bg-accent-500 px-3 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-accent-400 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent-500 disabled:opacity-50"
          >
            {loading ? <Loader2 className="h-5 w-5 animate-spin" /> : 'Pair Device'}
          </button>
        </form>
      </div>
    </div>
  )
}
