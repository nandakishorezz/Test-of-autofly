import React, { useState } from 'react'
import { Server, Loader2, AlertTriangle } from 'lucide-react'
import { getApiBaseUrl } from '@/constants/api'

interface AgentConnectionScreenProps {
  onConnect: (url: string) => void
  error?: string | null
  isConnecting?: boolean
}

export function AgentConnectionScreen({ onConnect, error, isConnecting }: AgentConnectionScreenProps) {
  const [url, setUrl] = useState(getApiBaseUrl())

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    if (!url.trim()) return
    onConnect(url.trim())
  }

  return (
    <div className="flex h-full w-full items-center justify-center bg-canvas p-4">
      <div className="w-full max-w-md rounded-xl border border-border-dim bg-surface p-8 shadow-xl">
        <div className="mb-8 text-center">
          <div className="mx-auto mb-4 flex h-16 w-16 items-center justify-center rounded-full bg-accent-500/10">
            <Server className="h-8 w-8 text-accent-500" />
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-content">No Agent Connected</h1>
          <p className="text-content-dim mt-2 text-sm">
            Enter the URL of your DronAI Agent to verify identity and connect.
          </p>
        </div>
        
        <form onSubmit={handleSubmit} className="space-y-6">
          <div>
            <label htmlFor="agentUrl" className="block text-sm font-medium text-content">
              Agent Endpoint
            </label>
            <div className="mt-2">
              <input
                id="agentUrl"
                type="url"
                required
                value={url}
                onChange={(e) => setUrl(e.target.value)}
                className="block w-full rounded-md border-0 bg-surface py-2.5 px-3 text-content shadow-sm ring-1 ring-inset ring-border-dim placeholder:text-content-dim focus:ring-2 focus:ring-inset focus:ring-accent-500 sm:text-sm"
                placeholder="http://100.x.x.x:8000"
                disabled={isConnecting}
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
            disabled={isConnecting || !url}
            className="flex w-full justify-center rounded-md bg-accent-500 px-3 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-accent-400 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent-500 disabled:opacity-50"
          >
            {isConnecting ? <Loader2 className="h-5 w-5 animate-spin" /> : 'Verify & Connect'}
          </button>
        </form>

        <div className="mt-6 flex items-center justify-center">
          <div className="border-t border-border-dim w-full"></div>
          <span className="bg-surface px-3 text-sm text-content-dim">OR</span>
          <div className="border-t border-border-dim w-full"></div>
        </div>

        <div className="mt-6">
          <button
            type="button"
            onClick={() => onConnect("DEMO_MODE")}
            disabled={isConnecting}
            className="flex w-full justify-center rounded-md border border-border-dim bg-surface px-3 py-2.5 text-sm font-semibold text-content shadow-sm hover:bg-canvas focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent-500 disabled:opacity-50"
          >
            Enter Demo / Simulation Mode
          </button>
        </div>
      </div>
    </div>
  )
}
