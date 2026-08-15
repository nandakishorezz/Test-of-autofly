import { useEffect, useState } from 'react'
import { fetchAssets, updateMissionTarget, updateAssetStatus } from '@/services/asset-service'

export interface Asset {
  asset_id: string
  lat: number
  lon: number
  created_at: number
  status: string
  observations: any[]
  mission_target: any
}

export const AssetManagerPanel = () => {
  const [assets, setAssets] = useState<Asset[]>([])

  useEffect(() => {
    fetchAssets()
      .then(d => setAssets(d.assets || []))
      .catch(e => console.error(e))
  }, [])

  const handleUpdateMissionTarget = async (assetId: string, payload: any) => {
    await updateMissionTarget(assetId, payload)
    // Refresh
    const d = await fetchAssets()
    setAssets(d.assets || [])
  }

  const handleUpdateStatus = async (assetId: string, status: string) => {
    await updateAssetStatus(assetId, status)
    const d = await fetchAssets()
    setAssets(d.assets || [])
  }

  return (
    <div className="flex flex-col gap-4 p-4 glass-panel rounded-xl max-h-[800px] overflow-y-auto">
      <h2 className="text-lg font-bold text-text-primary">Asset Manager</h2>
      <p className="text-xs text-text-secondary">Manage physical crop locations and mission generation</p>
      
      <div className="flex flex-col gap-3">
        {assets.map(asset => {
          const mt = asset.mission_target
          return (
            <div key={asset.asset_id} className="bg-surface-2 p-3 rounded-lg border border-surface-3">
              <div className="flex justify-between items-center mb-2">
                <span className="text-sm font-bold font-mono text-text-primary">
                  {asset.asset_id.split('-')[0]}
                </span>
                <select 
                  value={asset.status} 
                  onChange={(e) => handleUpdateStatus(asset.asset_id, e.target.value)}
                  className="bg-surface-3 text-xs p-1 rounded border-none text-text-primary outline-none"
                >
                  {['NEW', 'ACTIVE', 'UNDER_MONITORING', 'RECOVERING', 'RESOLVED', 'ARCHIVED'].map(s => (
                    <option key={s} value={s}>{s}</option>
                  ))}
                </select>
              </div>

              <div className="text-xs text-text-secondary mb-3">
                Observations: {asset.observations.length} | Lat: {asset.lat.toFixed(6)}
              </div>

              {mt ? (
                <div className="flex flex-col gap-2 p-2 bg-surface-1 rounded">
                  <div className="flex justify-between items-center">
                    <span className="text-xs text-text-secondary">Priority</span>
                    <span className="text-xs text-brand-primary font-bold">{mt.priority.toFixed(1)}</span>
                  </div>
                  
                  <div className="flex justify-between items-center">
                    <span className="text-xs text-text-secondary">Hover (s)</span>
                    <input 
                      type="number" 
                      value={mt.hover_time} 
                      onChange={(e) => handleUpdateMissionTarget(asset.asset_id, { hover_time: parseInt(e.target.value) })}
                      className="bg-surface-3 text-xs p-1 rounded w-16 text-right"
                    />
                  </div>
                  
                  <div className="flex justify-between items-center">
                    <span className="text-xs text-text-secondary">Mode</span>
                    <select 
                      value={mt.inspection_mode}
                      onChange={(e) => handleUpdateMissionTarget(asset.asset_id, { inspection_mode: e.target.value })}
                      className="bg-surface-3 text-xs p-1 rounded"
                    >
                      {['RGB_ONLY', 'MULTISPECTRAL', 'HOVER_ONLY', 'PHOTO_BURST', 'VIDEO', 'THERMAL'].map(m => (
                        <option key={m} value={m}>{m}</option>
                      ))}
                    </select>
                  </div>
                </div>
              ) : (
                <div className="text-xs text-text-secondary italic">No mission target generated.</div>
              )}
            </div>
          )
        })}
      </div>
    </div>
  )
}
