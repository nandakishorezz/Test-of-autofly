from typing import List, Dict, Any
from db.database import get_connection

class MissionIntelligence:
    """Evaluates Assets and decides which should be visited, returning prioritized candidates."""

    @staticmethod
    def evaluate_assets() -> List[Dict[str, Any]]:
        conn = get_connection()
        cursor = conn.cursor()
        
        # We only visit assets that have a target generated and priority > 0
        cursor.execute('''
            SELECT 
                a.asset_id, a.lat, a.lon, a.status as asset_status,
                mt.priority, mt.hover_time, mt.altitude, mt.action
            FROM Assets a
            JOIN MissionTargets mt ON a.asset_id = mt.asset_id
            WHERE a.status IN ('NEW', 'ACTIVE', 'UNDER_MONITORING', 'RECOVERING')
              AND mt.priority >= 25
        ''')
        
        rows = cursor.fetchall()
        candidates = []
        
        for r in rows:
            asset = dict(r)
            # Determine reason for visit
            reason = "Routine inspection."
            if asset['asset_status'] == 'ACTIVE':
                reason = "Active stress detected, requires close monitoring."
            elif asset['asset_status'] == 'NEW':
                reason = "Newly identified anomaly."
            elif asset['asset_status'] == 'RECOVERING':
                reason = "Monitoring recovery progress."
                
            asset['reason_for_visit'] = reason
            
            # Ensure action exists
            if not asset.get('action'):
                asset['action'] = 'hover_capture' if asset.get('hover_time', 0) > 0 else 'pass_through'
                
            candidates.append(asset)
            
        conn.close()
        return candidates
