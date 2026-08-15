import { apiPost } from '@/services/api-client'

export function planOperation(payload: { purpose: string, location: string, start_pos: number[] }, signal?: AbortSignal): Promise<any> {
  return apiPost<any>('/operations/plan', payload, signal)
}
