import { useEffect, useRef } from 'react'
import { useMutation } from '@tanstack/react-query'
import { generateManualMission } from '@/services/mission-service'
import { useMissionDraftStore } from '@/store/mission-draft-store'
import { toManualItemInput } from '@/types/mission-items'
import { SURVEY_REGENERATE_DEBOUNCE_MS } from '@/constants/api'
import type { ManualMissionRequest } from '@/types/mission'

/**
 * Manual Mission Mode's counterpart to features/survey/hooks/use-auto-generate-survey.ts
 * — regenerates a preview (upload:false) whenever the item list/Home/speed
 * change, debounced so a drag gesture doesn't fire a request per pixel.
 * Requires Home placed plus a Launch (takeoff item) and at least one
 * waypoint; until then it just clears any stale preview.
 */
export function useGenerateManualMission() {
  const manualHome = useMissionDraftStore((s) => s.manualHome)
  const manualItems = useMissionDraftStore((s) => s.manualItems)
  const speedMs = useMissionDraftStore((s) => s.flightParams.speedMs)
  const acceptanceRadiusM = useMissionDraftStore((s) => s.flightParams.acceptanceRadiusM)
  const missionName = useMissionDraftStore((s) => s.flightParams.missionName)
  const setGenerated = useMissionDraftStore((s) => s.setGenerated)
  const setGenerating = useMissionDraftStore((s) => s.setGenerating)
  const setGenerateError = useMissionDraftStore((s) => s.setGenerateError)
  const intentId = useMissionDraftStore((s) => s.intentId)
  const intentParameters = useMissionDraftStore((s) => s.intentParameters)

  const mutation = useMutation({
    mutationFn: (body: ManualMissionRequest) => generateManualMission(body),
  })
  const timerRef = useRef<number | null>(null)

  const hasTakeoff = manualItems.some((it) => it.type === 'takeoff')
  const hasWaypoint = manualItems.some((it) => it.type === 'waypoint')

  useEffect(() => {
    if (!manualHome || !hasTakeoff || !hasWaypoint) {
      setGenerated(null)
      setGenerateError(null)
      setGenerating(false)
      return
    }

    if (timerRef.current !== null) window.clearTimeout(timerRef.current)
    setGenerating(true)

    timerRef.current = window.setTimeout(() => {
      const body: ManualMissionRequest = {
        home: manualHome,
        items: manualItems.map(toManualItemInput),
        speed_ms: speedMs,
        acceptance_radius_m: acceptanceRadiusM,
        upload: false,
        mission_name: missionName || undefined,
        intent_id: intentId || undefined,
        intent_parameters: intentParameters || undefined,
      }
      mutation.mutate(body, {
        onSuccess: (res) => {
          setGenerated(res)
          setGenerateError(res.success ? null : res.message)
        },
        onError: (err: Error) => {
          setGenerated(null)
          setGenerateError(err.message)
        },
        onSettled: () => setGenerating(false),
      })
    }, SURVEY_REGENERATE_DEBOUNCE_MS)

    return () => {
      if (timerRef.current !== null) window.clearTimeout(timerRef.current)
    }
  }, [manualHome, manualItems, hasTakeoff, hasWaypoint, speedMs, acceptanceRadiusM, missionName, setGenerated, setGenerating, setGenerateError])
  // Note: intentId and intentParameters are excluded from dependencies so setIntent alone doesn't trigger auto-gen.

  const triggerGenerate = () => {
    if (!manualHome || !hasTakeoff || !hasWaypoint) return
    setGenerating(true)
    const body: ManualMissionRequest = {
      home: manualHome,
      items: manualItems.map(toManualItemInput),
      speed_ms: speedMs,
      acceptance_radius_m: acceptanceRadiusM,
      upload: false,
      mission_name: missionName || undefined,
      intent_id: intentId || undefined,
      intent_parameters: intentParameters || undefined,
    }
    mutation.mutate(body, {
      onSuccess: (res) => {
        setGenerated(res)
        setGenerateError(res.success ? null : res.message)
      },
      onError: (err: Error) => {
        setGenerated(null)
        setGenerateError(err.message)
      },
      onSettled: () => setGenerating(false),
    })
  }

  return { mutation, triggerGenerate }
}
