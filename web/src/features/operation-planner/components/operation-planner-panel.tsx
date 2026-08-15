import { useState } from 'react'
import { planOperation } from '@/services/operation-service'

export const OperationPlannerPanel = () => {
  const [operation, setOperation] = useState<any>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const handlePlanOperation = async () => {
    setLoading(true)
    setError('')
    try {
      const data = await planOperation({ purpose: 'Automated Revisit', location: 'Farm', start_pos: [0.0, 0.0] })
      setOperation(data)
    } catch (e: any) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="flex flex-col gap-4 p-4 glass-panel rounded-xl max-h-[800px] overflow-y-auto w-80">
      <h2 className="text-lg font-bold text-text-primary">Operation Planner</h2>
      <p className="text-xs text-text-secondary">Autonomously generate multi-flight operation plans</p>
      
      <button 
        onClick={handlePlanOperation}
        disabled={loading}
        className="bg-brand-primary text-white py-2 rounded font-bold hover:bg-brand-primary/80 disabled:opacity-50"
      >
        {loading ? 'Planning...' : 'Plan Operation'}
      </button>

      {error && <div className="text-red-500 text-xs mt-2">{error}</div>}

      {operation && (
        <div className="mt-4 flex flex-col gap-3">
          <div className="flex justify-between items-center bg-surface-2 p-2 rounded">
            <span className="text-xs text-text-secondary">Total Flights</span>
            <span className="font-bold text-brand-primary">{operation.total_flights}</span>
          </div>
          <div className="flex justify-between items-center bg-surface-2 p-2 rounded">
            <span className="text-xs text-text-secondary">Total Assets</span>
            <span className="font-bold text-brand-primary">{operation.total_assets}</span>
          </div>

          <div className="flex flex-col gap-2 mt-2">
            {operation.missions.map((m: any, idx: number) => (
              <div key={idx} className="bg-surface-1 p-3 rounded-lg border border-surface-3">
                <div className="font-bold text-sm mb-1 text-text-primary">Flight {idx + 1}</div>
                <div className="flex justify-between text-xs text-text-secondary mb-1">
                  <span>Waypoints: {m.waypoint_count}</span>
                  <span>{m.estimated_battery_percent}% Battery</span>
                </div>
                <div className="flex justify-between text-xs text-text-secondary">
                  <span>Dist: {m.total_distance_km} km</span>
                  <span>Time: {m.estimated_duration_minutes} min</span>
                </div>
              </div>
            ))}
          </div>

          <button className="bg-surface-3 text-text-primary py-2 rounded font-bold mt-2 hover:bg-surface-4">
            Simulate Operation
          </button>
        </div>
      )}
    </div>
  )
}
