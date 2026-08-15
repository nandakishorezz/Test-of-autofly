import type { ReactNode } from 'react'
import { Battery, BatteryWarning, Satellite, Signal, SignalHigh, SignalLow, ServerOff, Loader2 } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { CommandBar } from '@/features/mission-execution/components/command-bar'
import { useTelemetry } from '@/hooks/use-telemetry'
import { useConnectionStatus, type DroneConnectionState } from '@/hooks/use-connection-status'
import { useAuth, Role } from '@/hooks/use-auth'
import { FLIGHT_MODE_LABELS } from '@/constants/mavlink'
import { useConnectionStore } from '@/store/connection-store'
import { cn } from '@/utils/cn'

export function TopStatusBar() {
  const { data: t } = useTelemetry()
  const status = useConnectionStatus()
  const { identity, disconnectAgent } = useConnectionStore()
  // Demo-indicator source of truth: THIS browser tab's own session (role/expiry),
  // not the backend's process-global settings.DEMO_MODE flag (GET /health), which
  // stays true for the whole server process regardless of whether this tab's own
  // session is still valid. See DEMO_MODE_FORENSIC_AUDIT/11_STATUS_BAR_MISMATCH.md.
  const { role, isAuthenticated, isDemoExpired } = useAuth()
  const isDemoSession = isAuthenticated && role === Role.DEMO_OPERATOR

  const battery = t?.battery.remaining_percent ?? -1
  const batteryLow = battery >= 0 && battery < 20

  return (
    <header className="flex h-14 shrink-0 items-center justify-between gap-4 border-b border-border bg-surface px-4">
      <div className="flex items-center gap-3">
        <div className="flex flex-col gap-0.5 justify-center">
          {identity ? (
            <div className="flex items-center gap-2">
              <div className="text-[10px] font-semibold text-muted-foreground tracking-wider uppercase">
                Agent: {identity.agent_id}
              </div>
              <button 
                onClick={disconnectAgent}
                className="text-[10px] bg-red-500/10 text-red-500 px-1.5 py-0.5 rounded hover:bg-red-500/20 transition-colors"
              >
                Disconnect
              </button>
            </div>
          ) : (
            <div className="text-[10px] font-semibold text-muted-foreground tracking-wider uppercase">
              Agent: NOT CONNECTED
            </div>
          )}
          <div className="flex items-center gap-2">
            {isDemoExpired && (
              <Badge variant="danger">
                DEMO SESSION EXPIRED
              </Badge>
            )}
            {isDemoSession && (
              <Badge variant="warning" className="animate-pulse">
                DEMO MODE — NO HARDWARE CONNECTED
              </Badge>
            )}
            <DroneStateBadge state={status.state} level={status.linkLevel} />
          </div>
        </div>
        {status.backendOnline && (
          <>
            <Badge variant={t?.armed ? 'danger' : 'neutral'} dot>
              {t?.armed ? 'ARMED' : 'DISARMED'}
            </Badge>
            <Badge variant="accent">{FLIGHT_MODE_LABELS[t?.flight_mode ?? 'UNKNOWN'] ?? t?.flight_mode}</Badge>
          </>
        )}
      </div>

      <div className="flex items-center gap-4">
        {status.backendOnline && (
          <>
            <Stat
              icon={<Satellite className="h-3.5 w-3.5" />}
              label={`${t?.gps.satellites_visible ?? 0} sats`}
              warn={!status.gpsOk}
            />
            <Stat
              icon={
                batteryLow ? (
                  <BatteryWarning className="h-3.5 w-3.5" />
                ) : (
                  <Battery className="h-3.5 w-3.5" />
                )
              }
              label={battery >= 0 ? `${battery}%` : '—'}
              warn={batteryLow}
            />
          </>
        )}
      </div>

      <CommandBar />
    </header>
  )
}

function DroneStateBadge({ state, level }: { state: DroneConnectionState, level: 'ok' | 'degraded' | 'down' }) {
  if (state === 'CONNECTING') {
    return (
      <Badge variant="warning" dot>
        <Loader2 className="h-3 w-3 animate-spin" /> Connecting...
      </Badge>
    )
  }
  
  if (state === 'DISCONNECTED') {
    return (
      <Badge variant="neutral" dot>
        <ServerOff className="h-3 w-3" /> Disconnected
      </Badge>
    )
  }

  if (state === 'CONNECTION_LOST') {
    return (
      <Badge variant="danger" dot>
        <ServerOff className="h-3 w-3" /> Connection Lost
      </Badge>
    )
  }

  // CONNECTED state
  if (level === 'ok')
    return (
      <Badge variant="success" dot>
        <SignalHigh className="h-3 w-3" /> Link OK
      </Badge>
    )
  if (level === 'degraded')
    return (
      <Badge variant="warning" dot>
        <Signal className="h-3 w-3" /> Degraded
      </Badge>
    )
  return (
    <Badge variant="danger" dot>
      <SignalLow className="h-3 w-3" /> No Link
    </Badge>
  )
}

function Stat({
  icon,
  label,
  warn,
}: {
  icon: ReactNode
  label: string
  warn?: boolean
}) {
  return (
    <div
      className={cn(
        'flex items-center gap-1.5 text-xs font-medium',
        warn ? 'text-warning-500' : 'text-text-secondary',
      )}
    >
      {icon}
      <span className="font-mono">{label}</span>
    </div>
  )
}
