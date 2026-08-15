import { apiGet, apiPut } from '@/services/api-client'
import type { Asset } from '@/features/asset-manager/components/asset-manager-panel'

export function fetchAssets(signal?: AbortSignal): Promise<{ assets: Asset[] }> {
  return apiGet<{ assets: Asset[] }>('/assets/', signal)
}

export function updateMissionTarget(assetId: string, payload: any, signal?: AbortSignal): Promise<any> {
  return apiPut<any>(`/assets/${assetId}/mission-target`, payload, signal)
}

export function updateAssetStatus(assetId: string, status: string, signal?: AbortSignal): Promise<any> {
  return apiPut<any>(`/assets/${assetId}/status`, { status }, signal)
}
