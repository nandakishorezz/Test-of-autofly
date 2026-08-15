from fastapi import Depends, APIRouter, HTTPException
from api.dependencies.auth import require_role
from services.auth_service import Role
from typing import List, Dict, Any
from db.database import get_connection

router = APIRouter(prefix="/assets", tags=["Asset Manager"])

@router.get("/", dependencies=[Depends(require_role(Role.READ_ONLY))])
def get_assets():
    """Retrieves all assets including their historical observations and mission targets."""
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute("SELECT * FROM Assets WHERE status != 'ARCHIVED'")
    assets = [dict(row) for row in cursor.fetchall()]
    
    # Attach observations and mission targets
    for asset in assets:
        cursor.execute("SELECT * FROM Observations WHERE asset_id = ? ORDER BY rowid DESC LIMIT 5", (asset["asset_id"],))
        asset["observations"] = [dict(row) for row in cursor.fetchall()]
        
        cursor.execute("SELECT * FROM MissionTargets WHERE asset_id = ? ORDER BY rowid DESC LIMIT 1", (asset["asset_id"],))
        target_row = cursor.fetchone()
        if target_row:
            asset["mission_target"] = dict(target_row)
        else:
            asset["mission_target"] = None
            
    conn.close()
    return {"assets": assets}

@router.put("/{asset_id}/mission-target", dependencies=[Depends(require_role(Role.MISSION_OPERATOR))])
def update_mission_target(asset_id: str, payload: dict):
    """Updates the mission target parameters (hover time, altitude, inspection mode, or force priority)."""
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute("SELECT * FROM MissionTargets WHERE asset_id = ? ORDER BY rowid DESC LIMIT 1", (asset_id,))
    target = cursor.fetchone()
    
    if not target:
        conn.close()
        raise HTTPException(status_code=404, detail="No active mission target found for this asset.")
        
    mt_id = target["mission_target_id"]
    
    updates = []
    values = []
    
    if "hover_time" in payload:
        updates.append("hover_time = ?")
        values.append(payload["hover_time"])
        
    if "altitude" in payload:
        updates.append("altitude = ?")
        values.append(payload["altitude"])
        
    if "inspection_mode" in payload:
        updates.append("inspection_mode = ?")
        values.append(payload["inspection_mode"])
        
    if "priority" in payload:
        updates.append("priority = ?")
        values.append(payload["priority"])
        
    if not updates:
        conn.close()
        return {"status": "no updates"}
        
    values.append(mt_id)
    query = f"UPDATE MissionTargets SET {', '.join(updates)} WHERE mission_target_id = ?"
    
    cursor.execute(query, tuple(values))
    conn.commit()
    conn.close()
    
    return {"status": "success"}

@router.put("/{asset_id}/status", dependencies=[Depends(require_role(Role.MISSION_OPERATOR))])
def update_asset_status(asset_id: str, payload: dict):
    """Allows manual override of Asset Lifecycle Status."""
    status = payload.get("status")
    if not status:
        raise HTTPException(status_code=400, detail="Missing status")
        
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE Assets SET status = ? WHERE asset_id = ?", (status, asset_id))
    conn.commit()
    conn.close()
    return {"status": "success"}
