import { useMemo, useEffect, useRef, useState } from 'react'
import { useHealth } from '@/hooks/use-health'
import { useTelemetry } from '@/hooks/use-telemetry'

export type LinkLevel = 'ok' | 'degraded' | 'down'
export type DroneConnectionState = 'DISCONNECTED' | 'CONNECTING' | 'CONNECTED' | 'CONNECTION_LOST' | 'ERROR'

export interface ConnectionStatus {
  state: DroneConnectionState
  backendOnline: boolean
  droneConnected: boolean
  gpsOk: boolean
  cameraHealthy: boolean
  linkLevel: LinkLevel
}

/** Aggregates health + telemetry polls into the status the whole app reacts to. */
export function useConnectionStatus(): ConnectionStatus {
  const health = useHealth()
  const telemetry = useTelemetry()

  // Track if we have ever successfully connected to the backend during this session
  const everConnected = useRef(false)
  const [internalState, setInternalState] = useState<DroneConnectionState>('CONNECTING')

  useEffect(() => {
    if (health.isLoading || health.isFetching) {
      if (internalState === 'DISCONNECTED') {
        setInternalState('CONNECTING')
      }
    }
    
    if (health.isSuccess && !health.isError) {
      everConnected.current = true
      setInternalState('CONNECTED')
    } else if (health.isError) {
      setInternalState(everConnected.current ? 'CONNECTION_LOST' : 'DISCONNECTED')
    }
  }, [health.isSuccess, health.isError, health.isLoading, health.isFetching])

  return useMemo(() => {
    const backendOnline = health.isSuccess && !health.isError
    const droneConnected = Boolean(telemetry.data?.connected)
    const gpsOk = Boolean(telemetry.data?.health?.gps_ok)
    const cameraHealthy = Boolean(health.data?.camera_healthy)

    let linkLevel: LinkLevel = 'down'
    if (backendOnline && droneConnected) {
      const ago = telemetry.data?.last_heartbeat_ago_s ?? 99
      linkLevel = ago < 3 ? 'ok' : 'degraded'
    } else if (backendOnline) {
      linkLevel = 'degraded'
    }

    return {
      state: internalState,
      backendOnline,
      droneConnected,
      gpsOk,
      cameraHealthy,
      linkLevel,
    }
  }, [internalState, health.isSuccess, health.isError, health.data, telemetry.data])
}
