from fastapi import Depends, APIRouter, HTTPException
from api.dependencies.auth import require_role
from services.auth_service import Role
from typing import Dict, Any

from vegetation.operation.planner import OperationPlanner
from db.database import get_connection

router = APIRouter(prefix="/operations", tags=["Operation Planner"])

@router.post("/plan", dependencies=[Depends(require_role(Role.MISSION_OPERATOR))])
def generate_operation_plan(payload: dict):
    purpose = payload.get("purpose", "Automated Revisit")
    location = payload.get("location", "Farm")
    start_pos = payload.get("start_pos", (0.0, 0.0))
    
    result = OperationPlanner.plan_operation(purpose=purpose, location=location, start_pos=tuple(start_pos))
    if result.get("status") == "error":
        raise HTTPException(status_code=400, detail=result.get("message"))
        
    return result

@router.get("/{operation_id}", dependencies=[Depends(require_role(Role.READ_ONLY))])
def get_operation(operation_id: str):
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute("SELECT * FROM Operations WHERE operation_id = ?", (operation_id,))
    op_row = cursor.fetchone()
    if not op_row:
        conn.close()
        raise HTTPException(status_code=404, detail="Operation not found.")
        
    operation = dict(op_row)
    
    cursor.execute("SELECT * FROM Missions WHERE operation_id = ?", (operation_id,))
    m_rows = cursor.fetchall()
    
    missions = []
    for m in m_rows:
        m_dict = dict(m)
        cursor.execute("SELECT * FROM MissionTargets WHERE mission_id = ?", (m_dict['mission_id'],))
        targets = cursor.fetchall()
        m_dict['targets'] = [dict(t) for t in targets]
        missions.append(m_dict)
        
    operation['missions'] = missions
    conn.close()
    
    return operation

@router.post("/record-execution", dependencies=[Depends(require_role(Role.FLIGHT_OPERATOR))])
def record_execution(payload: dict):
    conn = get_connection()
    cursor = conn.cursor()
    import uuid
    import time
    
    cursor.execute("""
        INSERT INTO MissionExecutions (execution_id, mission_id, execution_time, pilot, battery_used, status, weather, wind_speed, notes)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        str(uuid.uuid4()),
        payload.get("mission_id"),
        time.time(),
        payload.get("pilot", "Auto"),
        payload.get("battery_used", 0.0),
        payload.get("status", "Completed"),
        payload.get("weather", "Clear"),
        payload.get("wind_speed", 0.0),
        payload.get("notes", "")
    ))
    conn.commit()
    conn.close()
    return {"status": "success"}
