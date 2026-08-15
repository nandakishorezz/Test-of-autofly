import { apiGet, apiPost } from '@/services/api-client'
import { getApiBaseUrl } from '@/constants/api'

export function uploadDebugVideo(file: File, signal?: AbortSignal): Promise<{ session_id: string, total_frames: number }> {
  const formData = new FormData()
  formData.append('video', file)
  
  const baseUrl = getApiBaseUrl()
  const isRemote = baseUrl.includes('100.') || baseUrl.includes('ts.net') || baseUrl.includes('tailscale')
  return fetch(`${baseUrl}/debug/upload`, {
    method: 'POST',
    body: formData,
    signal,
    headers: { 'X-DronAI-Transport': isRemote ? 'REMOTE' : 'LOCAL' }
  }).then(async (res) => {
    if (!res.ok) throw new Error('Upload failed')
    return res.json()
  })
}

export function processDebugFrame(sessionId: string, frameNum: number, config: any, signal?: AbortSignal): Promise<any> {
  return apiPost<any>(`/debug/process-frame/${sessionId}/${frameNum}`, config, signal)
}

export function fetchDebugPixel(sessionId: string, frameNum: number, x: number, y: number, signal?: AbortSignal): Promise<any> {
  return apiGet<any>(`/debug/pixel/${sessionId}/${frameNum}?x=${x}&y=${y}`, signal)
}

export function runGpsValidation(sessionId: string, config: any, signal?: AbortSignal): Promise<any> {
  return apiPost<any>(`/debug/run-gps-validation/${sessionId}`, config, signal)
}

export function fetchInspectionTargets(sessionId: string, signal?: AbortSignal): Promise<any[]> {
  return apiGet<any[]>(`/uploads/debug_cache/${sessionId}/inspection_targets.json`, signal)
}

export function getDebugImageUrl(sessionId: string, frameNum: number, stage: string): string {
  return `${getApiBaseUrl()}/debug/image/${sessionId}/${frameNum}/${stage}`
}
