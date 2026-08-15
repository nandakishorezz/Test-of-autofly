import { apiGet } from '@/services/api-client'
import { getApiBaseUrl } from '@/constants/api'

export function uploadAnalysis(file: File, signal?: AbortSignal): Promise<{ job_id: string }> {
  const formData = new FormData()
  formData.append('file', file)
  
  // Note: We use raw fetch here wrapped with our API_BASE_URL because apiUploadFile is meant for
  // single 'file' parameter APIs without FormData manipulation.
  // We keep the central boundary by using API_BASE_URL and keeping it inside a service.
  const baseUrl = getApiBaseUrl()
  const isRemote = baseUrl.includes('100.') || baseUrl.includes('ts.net') || baseUrl.includes('tailscale')
  return fetch(`${baseUrl}/api/analysis/upload`, {
    method: 'POST',
    body: formData,
    signal,
    headers: { 'X-DronAI-Transport': isRemote ? 'REMOTE' : 'LOCAL' }
  }).then(async (res) => {
    if (!res.ok) throw new Error('Upload failed')
    return res.json()
  })
}

export function fetchAnalysisStatus(jobId: string, signal?: AbortSignal): Promise<any> {
  return apiGet<any>(`/api/analysis/status/${jobId}`, signal)
}

export function fetchAnalysisResult(jobId: string, signal?: AbortSignal): Promise<any> {
  return apiGet<any>(`/api/analysis/result/${jobId}`, signal)
}

// Download URL helper for the UI link
export function getAnalysisDownloadUrl(jobId: string): string {
  return `${getApiBaseUrl()}/api/analysis/download/${jobId}`
}
